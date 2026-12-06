#!/usr/bin/env python3
"""End-to-end live loopback simulation of Switchboard 1947 over BOTH
Twilio ConversationRelay (/ws/relay) and Twilio Media Streams (/ws/media).

Demonstrates:
  1. Ringback 440+480 Hz mu-law frames + VAD barge-in `clear` on /ws/media
  2. Multi-extension DTMF patching (0 -> 4 -> 6 -> 8 -> *9 -> 9) on /ws/relay
  3. Barge-in psychological slip-up clue on Victor Crane (Ext. 4)
  4. Cross-character alibi contradiction on Clara Sterling (Ext. 6)
  5. Secret night-shift rotary knock (*9) on Arthur Bell (Ext. 8)
  6. Rank S warrant arrest on Captain Holloway (Ext. 9)
  7. Returning-caller salted-SHA-256 SQLite persistence check
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from switchboard.mulaw import analyze_mulaw_frame, chunk_media_frames, synthesize_dual_tone
from switchboard.server import SwitchboardApp
from switchboard.ws import OP_TEXT, compute_accept_key, encode_close, encode_frame, read_message


async def ws_connect(host: str, port: int, path: str):
    reader, writer = await asyncio.open_connection(host, port)
    key = base64.b64encode(os.urandom(16)).decode("ascii")
    req = (
        f"GET {path} HTTP/1.1\r\n"
        f"Host: {host}:{port}\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {key}\r\n"
        "Sec-WebSocket-Version: 13\r\n\r\n"
    ).encode("ascii")
    writer.write(req)
    await writer.drain()
    head = (await reader.readuntil(b"\r\n\r\n")).decode("iso-8859-1")
    expected = compute_accept_key(key)
    assert f"Sec-WebSocket-Accept: {expected}" in head, "WebSocket handshake failed"
    return reader, writer


async def collect_relay_reply(reader, writer) -> str:
    tokens: list[str] = []
    while True:
        msg = await read_message(reader, writer, expect_masked=False)
        assert msg is not None
        ev = json.loads(msg[1].decode("utf-8"))
        tokens.append(ev.get("token", ""))
        if ev.get("last"):
            return "".join(tokens)


async def send_ws_json(writer, obj: dict) -> None:
    raw = json.dumps(obj).encode("utf-8")
    writer.write(encode_frame(OP_TEXT, raw, mask=True))
    await writer.drain()


async def main() -> None:
    app = SwitchboardApp(db_path=":memory:")
    server = await asyncio.start_server(app.handle_connection, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]

    try:
        # --- Part A: Twilio ConversationRelay full S-rank mystery call ---
        print("=== [A] Twilio ConversationRelay (/ws/relay) — Case 408 ===")
        r, w = await ws_connect("127.0.0.1", port, "/ws/relay?case=case-408")
        await send_ws_json(w, {"type": "setup", "callSid": "CA-DEMO-001", "from": "+15550199999"})
        print(f"[Ext 0 Mabel]   {await collect_relay_reply(r, w)}")

        # Ask Mabel about elevator log & Room 406 toll slip (split streaming prompt!)
        await send_ws_json(w, {"type": "prompt", "voicePrompt": "Mabel check the", "last": False})
        await send_ws_json(w, {"type": "prompt", "voicePrompt": "elevator log please", "last": True})
        print(f"[Ext 0 Clue]    {await collect_relay_reply(r, w)}")

        # Dial 4 -> Victor Crane, interrupt him mid-alibi to rattle a slip-up clue!
        await send_ws_json(w, {"type": "dtmf", "digit": "4"})
        print(f"[Ext 4 Patch]   {await collect_relay_reply(r, w)}")
        await send_ws_json(
            w,
            {
                "type": "interrupt",
                "utteranceUntilInterrupt": "I stayed right at these keys",
                "durationUntilInterruptMs": 420,
            },
        )
        print(f"[Ext 4 BargeIn] {await collect_relay_reply(r, w)}")

        # Dial 6 -> Clara Sterling, confront with 23:18 elevator jam!
        await send_ws_json(w, {"type": "dtmf", "digit": "6"})
        _ = await collect_relay_reply(r, w)
        await send_ws_json(w, {"type": "prompt", "voicePrompt": "The elevator jammed at 23:18!", "last": True})
        print(f"[Ext 6 Cracked] {await collect_relay_reply(r, w)}")

        # Dial 8 -> Arthur Bell, send secret night-shift rotary knock (*9)
        await send_ws_json(w, {"type": "dtmf", "digit": "8"})
        _ = await collect_relay_reply(r, w)
        await send_ws_json(w, {"type": "dtmf", "digit": "*"})
        _ = await collect_relay_reply(r, w)
        await send_ws_json(w, {"type": "dtmf", "digit": "9"})
        print(f"[Ext 8 *9]      {await collect_relay_reply(r, w)}")

        # Dial 9 -> Captain Holloway, deliver S-rank accusation
        await send_ws_json(w, {"type": "dtmf", "digit": "9"})
        _ = await collect_relay_reply(r, w)
        await send_ws_json(
            w,
            {"type": "prompt", "voicePrompt": "Arrest Clara Sterling for stealing the inheritance codicil!", "last": True},
        )
        verdict_line = await collect_relay_reply(r, w)
        print(f"[Ext 9 Verdict] {verdict_line}")
        assert "Rank S" in verdict_line

        w.write(encode_close(1000, mask=True))
        await w.drain()
        w.close()

        # Verify returning-caller persistence
        r2, w2 = await ws_connect("127.0.0.1", port, "/ws/relay?case=case-408")
        await send_ws_json(w2, {"type": "setup", "callSid": "CA-DEMO-002", "from": "+15550199999"})
        ret = await collect_relay_reply(r2, w2)
        print(f"[Callback #2]   {ret}")
        assert "Back on my line" in ret
        w2.close()

        # --- Part B: Twilio Media Streams 8 kHz mu-law loopback ---
        print("\n=== [B] Twilio Media Streams (/ws/media) — G.711 mu-law + VAD ===")
        rm, wm = await ws_connect("127.0.0.1", port, "/ws/media?case=case-408")
        await send_ws_json(wm, {"event": "connected", "protocol": "Call", "version": "1.0.0"})
        await send_ws_json(wm, {"event": "start", "start": {"streamSid": "MZ-DEMO", "callSid": "CA-MS-1"}})

        ring_frames = 0
        while True:
            m = await read_message(rm, wm, expect_masked=False)
            ev = json.loads(m[1].decode("utf-8"))
            if ev.get("event") == "media":
                ring_frames += 1
            elif ev.get("event") == "mark" and ev["mark"]["name"] == "ringback_done":
                break
        print(f"[Media Start]   Received {ring_frames} x 20ms ringback PCMU frames + mark=ringback_done")

        # Send 2 speech-like 40ms frames -> triggers VAD barge-in `clear`
        speech = synthesize_dual_tone(320.0, 610.0, duration_ms=40, amplitude=0.65)
        st = analyze_mulaw_frame(speech)
        for chunk in chunk_media_frames(speech):
            await send_ws_json(wm, {"event": "media", "streamSid": "MZ-DEMO", "media": {"payload": chunk}})
        clear_ev = json.loads((await read_message(rm, wm, expect_masked=False))[1].decode("utf-8"))
        mark_ev = json.loads((await read_message(rm, wm, expect_masked=False))[1].decode("utf-8"))
        print(f"[Media VAD]     Speech frame dBFS={st.dbfs} zcr={st.zero_crossing_rate} -> event={clear_ev['event']} mark={mark_ev['mark']['name']}")
        assert clear_ev["event"] == "clear"

        await send_ws_json(wm, {"event": "stop", "streamSid": "MZ-DEMO"})
        wm.close()
        print("\nSimulation PASSED (ConversationRelay Rank S + Media Streams PCMU VAD + Callback Memory).")
    finally:
        server.close()
        await server.wait_closed()
        app.close()


if __name__ == "__main__":
    asyncio.run(main())
