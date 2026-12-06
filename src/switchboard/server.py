"""Asyncio dual-transport HTTP + RFC-6455 WebSocket server for Switchboard 1947.

Endpoints:
  GET  /health                     -> JSON health & telemetry
  POST /twiml/voice                -> TwiML (<ConversationRelay> or <Stream> via ?mode=stream)
  POST /twiml/status               -> Twilio call lifecycle callback
  WS   /ws/relay                   -> Live Twilio ConversationRelay WebSocket
  WS   /ws/media                   -> Live Twilio Media Streams (8 kHz mu-law) WebSocket
  GET  /api/cases                  -> Mystery case catalog
  POST /api/session/start          -> Start/resume REST interactive session
  POST /api/session/<id>/prompt    -> Send caller utterance
  POST /api/session/<id>/dtmf      -> Send rotary/keypad digit
  POST /api/session/<id>/interrupt -> Trigger barge-in psychological interrupt
  POST /api/call/outbound          -> Initiate live Twilio PSTN call (or sandbox receipt)
  GET  /*                          -> Hardened static file server for web/dist/
"""

from __future__ import annotations

import asyncio
import base64
import json
import mimetypes
import os
import sys
import urllib.parse
import uuid
from typing import Any

from .cases import CASES, DEFAULT_CASE_ID
from .engine import SwitchboardSession, TurnResult
from .llm import chunk_for_voice, detect_provider, enhance_in_character
from .memory import DossierStore
from .mulaw import (
    analyze_mulaw_frame,
    chunk_media_frames,
    synthesize_dtmf_tone,
    synthesize_patch_chime,
    synthesize_ringback_440_480,
    synthesize_rotary_click,
)
from .twilio_sig import (
    build_conversation_relay_twiml,
    build_media_stream_twiml,
    initiate_outbound_call,
    verify_twilio_signature,
)
from .ws import (
    OP_TEXT,
    WebSocketError,
    compute_accept_key,
    encode_close,
    encode_frame,
    read_message,
)

MAX_HTTP_BODY_BYTES = 64 * 1024  # 64 KB
HTTP_STATUS_TEXT = {
    200: "OK",
    201: "Created",
    400: "Bad Request",
    403: "Forbidden",
    404: "Not Found",
    405: "Method Not Allowed",
    413: "Payload Too Large",
    500: "Internal Server Error",
}


class SwitchboardApp:
    """Encapsulates active call sessions, persistent SQLite memory, and server routing."""

    def __init__(
        self,
        *,
        db_path: str = ":memory:",
        static_dir: str | None = None,
        public_base_url: str | None = None,
        twilio_auth_token: str | None = None,
        twilio_account_sid: str | None = None,
        twilio_phone_number: str | None = None,
        stream_chunk_delay_sec: float = 0.0,
    ) -> None:
        self.store = DossierStore(db_path=db_path)
        self.static_dir = os.path.abspath(static_dir) if static_dir else None
        self.public_base_url = (public_base_url or os.environ.get("PUBLIC_BASE_URL", "")).rstrip("/")
        self.twilio_auth_token = (
            twilio_auth_token
            if twilio_auth_token is not None
            else os.environ.get("TWILIO_AUTH_TOKEN", "")
        )
        self.twilio_account_sid = (
            twilio_account_sid
            if twilio_account_sid is not None
            else os.environ.get("TWILIO_ACCOUNT_SID", "")
        )
        self.twilio_phone_number = (
            twilio_phone_number
            if twilio_phone_number is not None
            else os.environ.get("TWILIO_PHONE_NUMBER", "")
        )
        self.stream_chunk_delay_sec = stream_chunk_delay_sec
        self.sessions: dict[str, SwitchboardSession] = {}
        self.active_ws_count = 0

    def close(self) -> None:
        self.store.close()

    def _public_ws_url(self, host_header: str, path: str, query: str = "") -> str:
        if self.public_base_url:
            ws_base = self.public_base_url.replace("https://", "wss://").replace("http://", "ws://")
        else:
            ws_base = f"wss://{host_header}"
        return f"{ws_base}{path}" + (f"?{query}" if query else "")

    def _public_http_url(self, host_header: str, raw_target: str) -> str:
        if self.public_base_url:
            return f"{self.public_base_url}{raw_target}"
        return f"https://{host_header}{raw_target}"

    async def handle_connection(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        try:
            raw_head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=15.0)
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, asyncio.TimeoutError, OSError):
            writer.close()
            return

        try:
            head_text = raw_head.decode("iso-8859-1")
            lines = head_text.split("\r\n")
            req_parts = lines[0].split(" ")
            if len(req_parts) < 3:
                await _send_http(writer, 400, "text/plain; charset=utf-8", b"Malformed request line")
                return
            method, raw_target, _ = req_parts[0].upper(), req_parts[1], req_parts[2]

            headers: dict[str, str] = {}
            for line in lines[1:]:
                if ":" in line:
                    k, v = line.split(":", 1)
                    headers[k.strip().lower()] = v.strip()

            # WebSocket upgrade check
            if method == "GET" and headers.get("upgrade", "").lower() == "websocket":
                parsed = urllib.parse.urlsplit(raw_target)
                key = headers.get("sec-websocket-key", "")
                if not key or parsed.path not in ("/ws/relay", "/ws/media"):
                    await _send_http(writer, 404, "text/plain; charset=utf-8", b"Unknown WebSocket route")
                    return
                accept = compute_accept_key(key)
                resp = (
                    "HTTP/1.1 101 Switching Protocols\r\n"
                    "Upgrade: websocket\r\n"
                    "Connection: Upgrade\r\n"
                    f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
                ).encode("ascii")
                writer.write(resp)
                await writer.drain()

                params = dict(urllib.parse.parse_qsl(parsed.query))
                self.active_ws_count += 1
                try:
                    if parsed.path == "/ws/relay":
                        await self._handle_relay_ws(reader, writer, params)
                    else:
                        await self._handle_media_ws(reader, writer, params)
                finally:
                    self.active_ws_count = max(0, self.active_ws_count - 1)
                return

            # Standard HTTP request body
            content_len = 0
            if "content-length" in headers:
                try:
                    content_len = int(headers["content-length"])
                except ValueError:
                    await _send_http(writer, 400, "text/plain; charset=utf-8", b"Invalid Content-Length")
                    return
                if content_len < 0 or content_len > MAX_HTTP_BODY_BYTES:
                    await _send_http(
                        writer,
                        413,
                        "application/json",
                        json.dumps({"error": "Payload exceeds 64 KB limit"}).encode("utf-8"),
                    )
                    return

            body = await reader.readexactly(content_len) if content_len > 0 else b""
            await self._dispatch_http(method, raw_target, headers, body, writer)
        except Exception:
            try:
                await _send_http(
                    writer,
                    500,
                    "application/json",
                    json.dumps({"error": "Internal server error"}).encode("utf-8"),
                )
            except OSError:
                pass
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except OSError:
                pass

    async def _dispatch_http(
        self,
        method: str,
        raw_target: str,
        headers: dict[str, str],
        body: bytes,
        writer: asyncio.StreamWriter,
    ) -> None:
        parsed = urllib.parse.urlsplit(raw_target)
        path = parsed.path
        query = dict(urllib.parse.parse_qsl(parsed.query))
        host = headers.get("host", "localhost:8047")

        if method == "OPTIONS":
            await _send_http(writer, 200, "text/plain", b"")
            return

        if path == "/health" and method == "GET":
            await _send_json(
                writer,
                200,
                {
                    "status": "ok",
                    "service": "switchboard-1947",
                    "python": sys.version.split()[0],
                    "llm_provider": detect_provider(),
                    "transports": ["conversation-relay", "media-streams-pcmu-8khz"],
                    "cases": list(CASES.keys()),
                    "active_sessions": len(self.sessions),
                    "active_websockets": self.active_ws_count,
                    "persisted_dossiers": self.store.count_rows(),
                    "twilio_sig_enforced": bool(self.twilio_auth_token),
                },
            )
            return

        if path == "/twiml/voice" and method in ("POST", "GET"):
            form = (
                dict(urllib.parse.parse_qsl(body.decode("utf-8", errors="replace")))
                if method == "POST"
                else {}
            )
            if self.twilio_auth_token:
                sig = headers.get("x-twilio-signature")
                full_url = self._public_http_url(host, raw_target)
                if not verify_twilio_signature(self.twilio_auth_token, full_url, sig, form):
                    await _send_http(writer, 403, "text/plain; charset=utf-8", b"Invalid Twilio signature")
                    return

            case_id = query.get("case") or DEFAULT_CASE_ID
            if case_id not in CASES:
                case_id = DEFAULT_CASE_ID
            mode = (query.get("mode") or "relay").lower()
            case = CASES[case_id]
            qs = urllib.parse.urlencode({"case": case_id})
            if mode == "stream":
                ws_url = self._public_ws_url(host, "/ws/media", qs)
                twiml = build_media_stream_twiml(
                    ws_url,
                    custom_params={"caseId": case_id, "exchange": case.exchange},
                )
            else:
                ws_url = self._public_ws_url(host, "/ws/relay", qs)
                action_url = self._public_http_url(host, "/twiml/status")
                twiml = build_conversation_relay_twiml(
                    ws_url,
                    welcome_greeting=case.characters["0"].greeting,
                    voice=case.characters["0"].voice_id,
                    action_url=action_url,
                    custom_params={"caseId": case_id, "exchange": case.exchange},
                )
            await _send_http(writer, 200, "application/xml; charset=utf-8", twiml.encode("utf-8"))
            return

        if path == "/twiml/status" and method == "POST":
            form = dict(urllib.parse.parse_qsl(body.decode("utf-8", errors="replace")))
            if self.twilio_auth_token:
                sig = headers.get("x-twilio-signature")
                full_url = self._public_http_url(host, raw_target)
                if not verify_twilio_signature(self.twilio_auth_token, full_url, sig, form):
                    await _send_http(writer, 403, "text/plain; charset=utf-8", b"Invalid Twilio signature")
                    return
            sid = form.get("CallSid", "")
            if sid in self.sessions:
                self.sessions[sid].persist()
            await _send_json(writer, 200, {"received": True, "call_sid": sid})
            return

        if path == "/api/cases" and method == "GET":
            items = [
                {
                    "id": c.id,
                    "title": c.title,
                    "subtitle": c.subtitle,
                    "exchange": c.exchange,
                    "briefing": c.briefing,
                    "victim_or_target": c.victim_or_target,
                    "clue_count": len(c.clues),
                }
                for c in CASES.values()
            ]
            await _send_json(writer, 200, {"cases": items})
            return

        if path == "/api/session/start" and method == "POST":
            data = _parse_json(body)
            if data is None:
                await _send_json(writer, 400, {"error": "Invalid JSON body"})
                return
            case_id = str(data.get("case_id", DEFAULT_CASE_ID))
            caller_id = str(data.get("caller_id", "+15550191947"))
            if case_id not in CASES:
                await _send_json(writer, 400, {"error": f"Unknown case_id: {case_id}"})
                return
            sid = f"SB-{uuid.uuid4().hex[:12]}"
            sess = SwitchboardSession(call_sid=sid, caller_id=caller_id, case_id=case_id, store=self.store)
            turn = sess.start_call()
            self.sessions[sid] = sess
            await _send_json(writer, 201, {"turn": _turn_to_dict(turn), "snapshot": sess.snapshot()})
            return

        if path.startswith("/api/session/") and method == "POST":
            parts = path.strip("/").split("/")
            if len(parts) == 4:
                _, _, sid, action = parts
                sess = self.sessions.get(sid)
                if not sess:
                    await _send_json(writer, 404, {"error": "Session not found"})
                    return
                data = _parse_json(body)
                if data is None:
                    await _send_json(writer, 400, {"error": "Invalid JSON body"})
                    return
                try:
                    if action == "prompt":
                        turn = sess.handle_prompt(str(data.get("text", "")))
                    elif action == "dtmf":
                        turn = sess.dial_dtmf(str(data.get("digit", "")))
                    elif action == "interrupt":
                        turn = sess.handle_barge_in(
                            str(data.get("utterance_until_interrupt", "")),
                            int(data.get("duration_ms", 0)),
                        )
                    else:
                        await _send_json(writer, 404, {"error": "Unknown session action"})
                        return
                except ValueError as exc:
                    await _send_json(writer, 400, {"error": str(exc)})
                    return
                await _send_json(writer, 200, {"turn": _turn_to_dict(turn), "snapshot": sess.snapshot()})
                return

        if path == "/api/call/outbound" and method == "POST":
            data = _parse_json(body)
            if data is None:
                await _send_json(writer, 400, {"error": "Invalid JSON body"})
                return
            to_number = str(data.get("to", ""))
            case_id = str(data.get("case_id", DEFAULT_CASE_ID))
            mode = str(data.get("mode", "relay"))
            qs = urllib.parse.urlencode({"case": case_id, "mode": mode})
            twiml_url = self._public_http_url(host, f"/twiml/voice?{qs}")
            try:
                receipt = initiate_outbound_call(
                    to_number=to_number,
                    from_number=self.twilio_phone_number,
                    twiml_url=twiml_url,
                    account_sid=self.twilio_account_sid or None,
                    auth_token=self.twilio_auth_token or None,
                )
            except (ValueError, RuntimeError) as exc:
                await _send_json(writer, 400, {"error": str(exc)})
                return
            await _send_json(writer, 200, receipt)
            return

        # Hardened static file server for web/dist/
        if method == "GET" and self.static_dir and os.path.isdir(self.static_dir):
            if ".." in raw_target or "%2e%2e" in raw_target.lower() or "\\" in raw_target:
                await _send_http(writer, 403, "text/plain; charset=utf-8", b"Forbidden")
                return
            decoded = urllib.parse.unquote(path).lstrip("/")
            if not decoded:
                decoded = "index.html"
            candidate = os.path.abspath(os.path.join(self.static_dir, decoded))
            try:
                common = os.path.commonpath([self.static_dir, candidate])
            except ValueError:
                await _send_http(writer, 403, "text/plain; charset=utf-8", b"Forbidden")
                return
            if common != self.static_dir:
                await _send_http(writer, 403, "text/plain; charset=utf-8", b"Forbidden")
                return
            if os.path.isfile(candidate):
                ctype = mimetypes.guess_type(candidate)[0] or "application/octet-stream"
                with open(candidate, "rb") as fh:
                    await _send_http(writer, 200, ctype, fh.read())
                return

        await _send_json(writer, 404, {"error": "Not found"})

    async def _handle_relay_ws(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        query_params: dict[str, str],
    ) -> None:
        """Handle live Twilio ConversationRelay WebSocket JSON messages."""
        case_id = query_params.get("case", DEFAULT_CASE_ID)
        if case_id not in CASES:
            case_id = DEFAULT_CASE_ID
        session: SwitchboardSession | None = None
        stream_task: asyncio.Task[None] | None = None

        async def send_json_frame(payload: dict[str, Any]) -> None:
            raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            writer.write(encode_frame(OP_TEXT, raw))
            await writer.drain()

        async def stream_turn(turn: TurnResult, *, user_prompt: str = "") -> None:
            spoken = turn.text
            if session and user_prompt and turn.event_kind in ("dialogue", "clue_unlocked"):
                spoken, _ = enhance_in_character(
                    system_prompt=session.build_system_prompt(),
                    caller_utterance=user_prompt,
                    canonical_reply=turn.text,
                )
            for piece, is_last in chunk_for_voice(spoken):
                await send_json_frame({"type": "text", "token": piece, "last": is_last})
                if self.stream_chunk_delay_sec > 0 and not is_last:
                    await asyncio.sleep(self.stream_chunk_delay_sec)

        try:
            while True:
                msg = await read_message(reader, writer, expect_masked=True)
                if msg is None:
                    break
                opcode, payload = msg
                if opcode != OP_TEXT:
                    continue
                try:
                    event = json.loads(payload.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    await send_json_frame({"type": "text", "token": "Static on the wire.", "last": True})
                    continue

                etype = event.get("type")
                if etype == "setup":
                    custom = event.get("customParameters") or {}
                    req_case = custom.get("caseId") or case_id
                    if req_case not in CASES:
                        req_case = DEFAULT_CASE_ID
                    sid = str(event.get("callSid") or f"WS-{uuid.uuid4().hex[:10]}")
                    caller = str(event.get("from") or "anonymous")
                    session = SwitchboardSession(
                        call_sid=sid, caller_id=caller, case_id=req_case, store=self.store
                    )
                    self.sessions[sid] = session
                    turn = session.start_call()
                    await stream_turn(turn)
                    continue

                if session is None:
                    session = SwitchboardSession(
                        call_sid=f"WS-{uuid.uuid4().hex[:10]}",
                        caller_id="anonymous",
                        case_id=case_id,
                        store=self.store,
                    )
                    session.start_call()

                if etype == "prompt":
                    is_last = bool(event.get("last", True))
                    utterance = str(event.get("voicePrompt", ""))
                    turn = session.buffer_prompt_fragment(utterance, is_last=is_last)
                    if turn is not None:
                        if stream_task and not stream_task.done():
                            stream_task.cancel()
                        stream_task = asyncio.create_task(stream_turn(turn, user_prompt=utterance))
                        await stream_task

                elif etype == "interrupt":
                    if stream_task and not stream_task.done():
                        stream_task.cancel()
                    turn = session.handle_barge_in(
                        str(event.get("utteranceUntilInterrupt", "")),
                        int(event.get("durationUntilInterruptMs", 0) or 0),
                    )
                    await stream_turn(turn)

                elif etype == "dtmf":
                    digit = str(event.get("digit", ""))
                    if len(digit) == 1 and digit in "0123456789*#":
                        if stream_task and not stream_task.done():
                            stream_task.cancel()
                        turn = session.dial_dtmf(digit)
                        await stream_turn(turn)

                elif etype == "error":
                    await send_json_frame(
                        {
                            "type": "text",
                            "token": "Line crackled for a second — repeat that, detective.",
                            "last": True,
                        }
                    )
        except WebSocketError as exc:
            try:
                writer.write(encode_close(exc.code, str(exc)))
                await writer.drain()
            except OSError:
                pass
        finally:
            if session is not None:
                session.persist()

    async def _handle_media_ws(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        query_params: dict[str, str],
    ) -> None:
        """Handle bidirectional Twilio Media Streams 8 kHz mu-law WebSocket events."""
        case_id = query_params.get("case", DEFAULT_CASE_ID)
        if case_id not in CASES:
            case_id = DEFAULT_CASE_ID
        stream_sid = ""
        session: SwitchboardSession | None = None
        speech_streak = 0

        async def send_json_frame(payload: dict[str, Any]) -> None:
            raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            writer.write(encode_frame(OP_TEXT, raw))
            await writer.drain()

        async def send_mulaw_audio(audio: bytes, mark_name: str) -> None:
            for b64_chunk in chunk_media_frames(audio):
                await send_json_frame(
                    {
                        "event": "media",
                        "streamSid": stream_sid,
                        "media": {"payload": b64_chunk},
                    }
                )
            await send_json_frame(
                {
                    "event": "mark",
                    "streamSid": stream_sid,
                    "mark": {"name": mark_name},
                }
            )

        try:
            while True:
                msg = await read_message(reader, writer, expect_masked=True)
                if msg is None:
                    break
                opcode, payload = msg
                if opcode != OP_TEXT:
                    continue
                try:
                    ev = json.loads(payload.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    continue

                kind = ev.get("event")
                if kind == "connected":
                    continue
                if kind == "start":
                    start = ev.get("start") or {}
                    stream_sid = str(start.get("streamSid") or ev.get("streamSid") or "MZ-local")
                    call_sid = str(start.get("callSid") or f"MS-{uuid.uuid4().hex[:10]}")
                    custom = start.get("customParameters") or {}
                    req_case = custom.get("caseId") or case_id
                    if req_case not in CASES:
                        req_case = DEFAULT_CASE_ID
                    session = SwitchboardSession(
                        call_sid=call_sid,
                        caller_id=str(custom.get("from") or "stream-caller"),
                        case_id=req_case,
                        store=self.store,
                    )
                    session.start_call()
                    # Emit brief vintage 440+480 Hz ringback confirmation tone + mark
                    await send_mulaw_audio(synthesize_ringback_440_480(duration_ms=80), "ringback_done")

                elif kind == "media":
                    media = ev.get("media") or {}
                    b64 = str(media.get("payload") or "")
                    if not b64:
                        continue
                    try:
                        raw_audio = base64.b64decode(b64, validate=True)
                    except ValueError:
                        continue
                    stats = analyze_mulaw_frame(raw_audio)
                    if stats.is_speech:
                        speech_streak += 1
                        if speech_streak == 2:
                            # Caller started speaking mid-playback -> send Twilio Media Streams `clear`!
                            await send_json_frame({"event": "clear", "streamSid": stream_sid})
                            await send_json_frame(
                                {
                                    "event": "mark",
                                    "streamSid": stream_sid,
                                    "mark": {"name": f"vad_barge_in_dbfs_{int(round(stats.dbfs))}"},
                                }
                            )
                    else:
                        speech_streak = 0

                elif kind == "dtmf" and session is not None:
                    digit = str((ev.get("dtmf") or {}).get("digit") or "")
                    if len(digit) == 1 and digit in "0123456789*#":
                        turn = session.dial_dtmf(digit)
                        if turn.patch_tone == "knock":
                            audio = synthesize_rotary_click(pulses=2)
                        elif turn.patch_tone == "patch":
                            audio = synthesize_patch_chime()
                        else:
                            audio = synthesize_dtmf_tone(digit, duration_ms=60)
                        await send_mulaw_audio(audio, f"dtmf_{digit}_ext_{turn.speaker_ext}")

                elif kind == "stop":
                    break
        except WebSocketError as exc:
            try:
                writer.write(encode_close(exc.code, str(exc)))
                await writer.drain()
            except OSError:
                pass
        finally:
            if session is not None:
                session.persist()


def _turn_to_dict(turn: TurnResult) -> dict[str, Any]:
    return {
        "speaker_ext": turn.speaker_ext,
        "speaker_name": turn.speaker_name,
        "voice_id": turn.voice_id,
        "text": turn.text,
        "event_kind": turn.event_kind,
        "unlocked_clues": turn.unlocked_clues,
        "contradiction_caught": turn.contradiction_caught,
        "barge_in_effect": turn.barge_in_effect,
        "verdict": turn.verdict,
        "patch_tone": turn.patch_tone,
        "should_end_call": turn.should_end_call,
    }


def _parse_json(body: bytes) -> dict[str, Any] | None:
    if not body:
        return {}
    try:
        parsed = json.loads(body.decode("utf-8"))
        return parsed if isinstance(parsed, dict) else None
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None


async def _send_http(
    writer: asyncio.StreamWriter, status: int, content_type: str, body: bytes
) -> None:
    reason = HTTP_STATUS_TEXT.get(status, "OK")
    head = (
        f"HTTP/1.1 {status} {reason}\r\n"
        f"Content-Type: {content_type}\r\n"
        f"Content-Length: {len(body)}\r\n"
        "X-Content-Type-Options: nosniff\r\n"
        "Access-Control-Allow-Origin: *\r\n"
        "Access-Control-Allow-Methods: GET, POST, OPTIONS\r\n"
        "Access-Control-Allow-Headers: Content-Type, X-Twilio-Signature\r\n"
        "Connection: close\r\n\r\n"
    ).encode("ascii")
    writer.write(head + body)
    await writer.drain()


async def _send_json(writer: asyncio.StreamWriter, status: int, data: Any) -> None:
    raw = json.dumps(data, separators=(",", ":")).encode("utf-8")
    await _send_http(writer, status, "application/json; charset=utf-8", raw)


async def run_server() -> None:
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8047"))
    db_path = os.environ.get("DOSSIER_DB_PATH", "./data/dossiers.sqlite")
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    static_dir = os.environ.get("STATIC_DIR") or os.path.join(repo_root, "web", "dist")

    app = SwitchboardApp(db_path=db_path, static_dir=static_dir)
    server = await asyncio.start_server(app.handle_connection, host, port)
    print(f"Switchboard 1947 listening on http://{host}:{port} (LLM={detect_provider()})")
    print(f"  TwiML ConversationRelay : POST /twiml/voice")
    print(f"  TwiML Media Streams     : POST /twiml/voice?mode=stream")
    print(f"  WS Relay / Media        : /ws/relay | /ws/media")
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    try:
        asyncio.run(run_server())
    except KeyboardInterrupt:
        pass
