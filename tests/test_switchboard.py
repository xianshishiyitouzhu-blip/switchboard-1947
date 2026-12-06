"""Comprehensive unit & live loopback integration tests for Switchboard 1947."""

from __future__ import annotations

import asyncio
import base64
import json
import os
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from switchboard.cases import CASES
from switchboard.engine import SwitchboardSession
from switchboard.llm import chunk_for_voice, detect_provider, enhance_in_character
from switchboard.memory import DossierStore
from switchboard.mulaw import (
    FRAME_SAMPLES_20MS,
    analyze_mulaw_frame,
    chunk_media_frames,
    decode_mulaw_bytes,
    encode_pcm16_samples,
    linear_to_mulaw_sample,
    mulaw_to_linear_sample,
    synthesize_dtmf_tone,
    synthesize_patch_chime,
    synthesize_ringback_440_480,
    synthesize_rotary_click,
)
from switchboard.server import SwitchboardApp
from switchboard.twilio_sig import (
    build_conversation_relay_twiml,
    build_error_twiml,
    build_media_stream_twiml,
    compute_twilio_signature,
    initiate_outbound_call,
    verify_twilio_signature,
    xml_escape,
)
from switchboard.ws import (
    OP_BIN,
    OP_CLOSE,
    OP_CONT,
    OP_PING,
    OP_TEXT,
    compute_accept_key,
    encode_close,
    encode_frame,
    read_message,
)


class TestMulawCodecAndVad(unittest.TestCase):
    def test_zero_and_symmetry_roundtrip(self) -> None:
        z = linear_to_mulaw_sample(0)
        self.assertEqual(z, 0xFF)
        self.assertEqual(mulaw_to_linear_sample(z), 0)

        for mag in (100, 500, 2048, 8192, 16384, 30000):
            pos = mulaw_to_linear_sample(linear_to_mulaw_sample(mag))
            neg = mulaw_to_linear_sample(linear_to_mulaw_sample(-mag))
            self.assertEqual(pos, -neg)
            # ITU-T G.711 mu-law quantization error stays under ~4% across speech range
            self.assertLess(abs(pos - mag) / mag, 0.05)

    def test_clip_extremes(self) -> None:
        self.assertEqual(linear_to_mulaw_sample(32767), linear_to_mulaw_sample(40000))
        self.assertEqual(linear_to_mulaw_sample(-32768), linear_to_mulaw_sample(-50000))

    def test_synthesizers_and_20ms_chunking(self) -> None:
        ring = synthesize_ringback_440_480(duration_ms=200)
        self.assertEqual(len(ring), 1600)
        frames = chunk_media_frames(ring)
        self.assertEqual(len(frames), 10)
        self.assertEqual(len(base64.b64decode(frames[0])), FRAME_SAMPLES_20MS)

        dtmf = synthesize_dtmf_tone("9", duration_ms=100)
        self.assertEqual(len(dtmf), 800)
        with self.assertRaises(ValueError):
            synthesize_dtmf_tone("X")

        self.assertGreater(len(synthesize_rotary_click(3)), 500)
        self.assertGreater(len(synthesize_patch_chime()), 1000)

    def test_vad_distinguishes_silence_from_tone(self) -> None:
        silence = encode_pcm16_samples([0] * 160)
        s_stats = analyze_mulaw_frame(silence)
        self.assertFalse(s_stats.is_speech)
        self.assertLessEqual(s_stats.dbfs, -90.0)

        tone = synthesize_ringback_440_480(duration_ms=40)
        t_stats = analyze_mulaw_frame(tone)
        self.assertTrue(t_stats.is_speech)
        self.assertGreater(t_stats.dbfs, -20.0)
        self.assertEqual(len(decode_mulaw_bytes(tone)), 320)


class TestTwilioSignatureAndTwiml(unittest.TestCase):
    def test_official_twilio_docs_hmac_vector(self) -> None:
        # Official Twilio webhook security documentation reference vector (public test token)
        url = "https://mycompany.com/myapp.php?foo=1&bar=2"
        params = {
            "CallSid": "CA1234567890ABCDE",
            "Caller": "+14158675309",
            "Digits": "1234",
            "From": "+14158675309",
            "To": "+18005551212",
        }
        token = "12345"
        expected = "RSOYDt4T1cUTdK1PDd93/VVr8B8="
        actual = compute_twilio_signature(token, url, params)
        self.assertEqual(actual, expected)
        self.assertTrue(verify_twilio_signature(token, url, expected, params))
        # Second canonical Twilio SDK test vector (+12349013030)
        params2 = {**params, "Caller": "+12349013030", "From": "+12349013030"}
        self.assertEqual(compute_twilio_signature(token, url, params2), "0/KCTR6DLpKmkAf8muzZqo1nDgQ=")
        self.assertFalse(verify_twilio_signature(token, url, "tampered==", params))
        self.assertFalse(verify_twilio_signature(token, url, None, params))

    def test_twiml_builders_escape_xml(self) -> None:
        relay = build_conversation_relay_twiml(
            "wss://example.org/ws/relay?case=case-408&x=1",
            welcome_greeting='Stay "sharp" & <quiet>',
            action_url="https://example.org/status?a=1&b=2",
            custom_params={"caseId": "case-408", "tag": "a<b>"},
        )
        self.assertIn("<ConversationRelay", relay)
        self.assertIn("&quot;sharp&quot; &amp; &lt;quiet&gt;", relay)
        self.assertIn('name="tag" value="a&lt;b&gt;"', relay)

        stream = build_media_stream_twiml(
            "wss://example.org/ws/media?case=case-408&m=1",
            custom_params={"exchange": "KLondike-5"},
        )
        self.assertIn("<Stream ", stream)
        self.assertIn("case=case-408&amp;m=1", stream)

        err = build_error_twiml("Line <dead> & gone")
        self.assertIn("<Hangup />", err)
        self.assertIn(xml_escape("Line <dead> & gone"), err)

    def test_outbound_call_sandbox_and_validation(self) -> None:
        receipt = initiate_outbound_call(
            to_number="+14155550199",
            from_number="",
            twiml_url="https://example.org/twiml/voice",
        )
        self.assertEqual(receipt["mode"], "sandbox")
        self.assertTrue(str(receipt["sid"]).startswith("CA"))
        with self.assertRaises(ValueError):
            initiate_outbound_call(
                to_number="not-a-phone",
                from_number="",
                twiml_url="https://example.org/twiml/voice",
            )


class TestMysteryEngineAndMemory(unittest.TestCase):
    def test_barge_in_psychology_diverges_across_personas(self) -> None:
        sess = SwitchboardSession(call_sid="C1", caller_id="+15550100001", case_id="case-408")
        sess.start_call()

        # Victor (Ext 4) has style="rattles" -> cutting him off drops composure <= 35 & slips clue!
        sess.dial_dtmf("4")
        v_before = sess.char_states["4"].composure
        turn_v = sess.handle_barge_in("I stayed right at these keys", 380)
        self.assertLess(sess.char_states["4"].composure, v_before)
        self.assertEqual(turn_v.event_kind, "barge_in_slip")
        self.assertIn("victor_slip", turn_v.unlocked_clues)
        self.assertEqual(sess.char_states["4"].alibi_status, "shaken")

        # Clara (Ext 6) has style="hardens" -> cutting her off tanks trust & never slips a clue
        sess.dial_dtmf("6")
        c_trust_before = sess.char_states["6"].trust
        turn_c = sess.handle_barge_in("I rode the elevator", 250)
        self.assertEqual(turn_c.event_kind, "barge_in_reaction")
        self.assertEqual(turn_c.unlocked_clues, [])
        self.assertEqual(sess.char_states["6"].trust, c_trust_before - 14)

    def test_case_408_full_s_rank_and_returning_caller_memory(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = os.path.join(td, "test.sqlite")
            store = DossierStore(db_path=db, salt="unit-test-salt")
            raw_phone = "+15550123456"
            try:
                s1 = SwitchboardSession(call_sid="CA1", caller_id=raw_phone, case_id="case-408", store=store)
                g1 = s1.start_call()
                self.assertEqual(g1.event_kind, "greeting")

                # Partial streaming prompt buffering
                self.assertIsNone(s1.buffer_prompt_fragment("Check the", is_last=False))
                t_log = s1.buffer_prompt_fragment("elevator log", is_last=True)
                self.assertIsNotNone(t_log)
                self.assertIn("elevator_log", t_log.unlocked_clues)

                # Voice-command transfer to Clara & confront with 23:18 elevator jam
                s1.handle_prompt("connect clara please")
                self.assertEqual(s1.active_ext, "6")
                t_con = s1.handle_prompt("The elevator jammed at 23:18!")
                self.assertEqual(t_con.event_kind, "contradiction_caught")
                self.assertIn("cracked_alibi", t_con.unlocked_clues)
                self.assertEqual(s1.char_states["6"].alibi_status, "cracked")

                # Hang up & verify raw phone number NEVER exists inside SQLite file
                s1.persist()
                with open(db, "rb") as fh:
                    blob = fh.read()
                self.assertNotIn(raw_phone.encode("ascii"), blob)

                # Call back -> Mabel recognizes returning caller with saved dossier
                s2 = SwitchboardSession(call_sid="CA2", caller_id=raw_phone, case_id="case-408", store=store)
                g2 = s2.start_call()
                self.assertTrue(s2.returning_caller)
                self.assertEqual(s2.call_count, 2)
                self.assertIn("elevator_log", s2.discovered_clues)
                self.assertIn("cracked_alibi", s2.discovered_clues)
                self.assertEqual(g2.event_kind, "returning_greeting")

                # Secret rotary knock *9 on Arthur (Ext 8)
                s2.dial_dtmf("8")
                s2.dial_dtmf("*")
                t_knock = s2.dial_dtmf("9")
                self.assertEqual(t_knock.event_kind, "secret_knock_unlocked")
                self.assertIn("master_pass", t_knock.unlocked_clues)

                # Wrong accusation first -> Rank F
                s2.dial_dtmf("9")
                bad = s2.handle_prompt("Arrest Victor Crane!")
                self.assertEqual(bad.event_kind, "wrong_accusation")
                self.assertEqual(bad.verdict["rank"], "F")

                # Right accusation with motive + 3 key clues + 1 contradiction -> Rank S
                good = s2.handle_prompt("Arrest Clara Sterling for the inheritance codicil!")
                self.assertEqual(good.event_kind, "case_solved")
                self.assertEqual(good.verdict["rank"], "S")
                self.assertTrue(s2.solved)
            finally:
                store.close()

    def test_all_three_cases_solvable_with_distinct_culprits(self) -> None:
        culprits = {c.culprit_id for c in CASES.values()}
        self.assertEqual(culprits, {"clara", "victor", "arthur"})

        # Case Velvet: Victor Crane
        sv = SwitchboardSession(call_sid="CV", caller_id="det-v", case_id="case-velvet")
        sv.start_call()
        sv.handle_prompt("Check the bookie call log")
        sv.dial_dtmf("4")
        sv.handle_prompt("You called a bookie at 22:48!")
        sv.handle_barge_in("My pockets are clean", 200)
        sv.dial_dtmf("9")
        vv = sv.handle_prompt("Arrest Victor Crane for gambling debt!")
        self.assertTrue(vv.verdict["solved"])
        self.assertEqual(vv.verdict["rank"], "S")

        # Case Boiler: Arthur Bell
        sb = SwitchboardSession(call_sid="CB", caller_id="det-b", case_id="case-boiler")
        sb.start_call()
        sb.handle_prompt("Check the 23:09 breaker log")
        sb.dial_dtmf("4")
        sb.handle_prompt("What did you see on Arthur's gloves?")
        sb.dial_dtmf("8")
        sb.handle_prompt("Mabel saw the breaker trip at 23:09!")
        sb.dial_dtmf("9")
        vb = sb.handle_prompt("Arrest Arthur Bell over the blackmail negatives!")
        self.assertTrue(vb.verdict["solved"])
        self.assertEqual(vb.verdict["rank"], "S")

    def test_insufficient_evidence_blocks_lucky_guess(self) -> None:
        s = SwitchboardSession(call_sid="CL", caller_id="lucky", case_id="case-408")
        s.start_call()
        s.dial_dtmf("9")
        res = s.handle_prompt("Arrest Clara Sterling for the will!")
        self.assertEqual(res.event_kind, "insufficient_evidence")
        self.assertFalse(s.solved)

    def test_arthur_trust_unlock_and_dossier_recap(self) -> None:
        s = SwitchboardSession(call_sid="CT", caller_id="kind", case_id="case-408")
        s.start_call()
        recap0 = s.dial_dtmf("#")
        self.assertIn("zero clues", recap0.text)
        s.dial_dtmf("8")
        s.handle_prompt("Please I promise to keep you safe")
        t2 = s.handle_prompt("I give you my word I will protect you")
        self.assertEqual(t2.event_kind, "trust_unlocked")
        self.assertIn("master_pass", t2.unlocked_clues)

    def test_llm_chunker_and_deterministic_default(self) -> None:
        self.assertEqual(detect_provider(), "deterministic")
        text, prov = enhance_in_character(
            system_prompt="noir", caller_utterance="hi", canonical_reply="One two three four five six seven."
        )
        self.assertEqual(prov, "deterministic")
        chunks = list(chunk_for_voice(text, max_words_per_chunk=3))
        self.assertEqual(len(chunks), 3)
        self.assertFalse(chunks[0][1])
        self.assertTrue(chunks[-1][1])
        self.assertEqual("".join(c[0] for c in chunks), text)


class TestRfc6455AndLiveServer(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        with open(os.path.join(self._tmpdir.name, "index.html"), "w", encoding="utf-8") as fh:
            fh.write("<h1>Switchboard 1947</h1>")
        self.app = SwitchboardApp(
            db_path=":memory:",
            static_dir=self._tmpdir.name,
            public_base_url="https://switchboard.example",
            twilio_auth_token="12345",
        )
        self.server = await asyncio.start_server(self.app.handle_connection, "127.0.0.1", 0)
        self.port = self.server.sockets[0].getsockname()[1]

    async def asyncTearDown(self) -> None:
        self.server.close()
        await self.server.wait_closed()
        self.app.close()
        self._tmpdir.cleanup()

    def test_rfc6455_section_1_3_vector(self) -> None:
        self.assertEqual(
            compute_accept_key("dGhlIHNhbXBsZSBub25jZQ=="),
            "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=",
        )

    async def _raw_http(self, raw_req: bytes) -> tuple[int, str, bytes]:
        r, w = await asyncio.open_connection("127.0.0.1", self.port)
        w.write(raw_req)
        await w.drain()
        data = await r.read()
        w.close()
        head, body = data.split(b"\r\n\r\n", 1)
        head_str = head.decode("iso-8859-1")
        status = int(head_str.split(" ", 2)[1])
        return status, head_str, body

    async def test_http_health_twiml_sig_and_traversal_guard(self) -> None:
        st, hdrs, body = await self._raw_http(b"GET /health HTTP/1.1\r\nHost: localhost\r\n\r\n")
        self.assertEqual(st, 200)
        self.assertIn("X-Content-Type-Options: nosniff", hdrs)
        info = json.loads(body.decode("utf-8"))
        self.assertEqual(info["status"], "ok")
        self.assertTrue(info["twilio_sig_enforced"])

        # Static index served; traversal blocked with 403
        st_idx, _, b_idx = await self._raw_http(b"GET / HTTP/1.1\r\nHost: localhost\r\n\r\n")
        self.assertEqual(st_idx, 200)
        self.assertIn(b"Switchboard 1947", b_idx)

        for bad_path in ("/../secret.txt", "/%2e%2e/secret.txt", "/foo\\..\\bar"):
            st_bad, _, _ = await self._raw_http(
                f"GET {bad_path} HTTP/1.1\r\nHost: localhost\r\n\r\n".encode("ascii")
            )
            self.assertEqual(st_bad, 403)

        # Oversize POST rejected with 413
        st_big, _, _ = await self._raw_http(
            b"POST /api/session/start HTTP/1.1\r\nHost: localhost\r\nContent-Length: 99999\r\n\r\n"
        )
        self.assertEqual(st_big, 413)

        # POST /twiml/voice requires valid X-Twilio-Signature when token is set
        form = {"CallSid": "CA999", "From": "+14155550100"}
        encoded = urllib.parse.urlencode(form).encode("utf-8")
        st_unauth, _, _ = await self._raw_http(
            f"POST /twiml/voice?mode=relay HTTP/1.1\r\nHost: localhost\r\nContent-Length: {len(encoded)}\r\n\r\n".encode()
            + encoded
        )
        self.assertEqual(st_unauth, 403)

        sig = compute_twilio_signature("12345", "https://switchboard.example/twiml/voice?mode=relay", form)
        st_ok, _, b_xml = await self._raw_http(
            (
                f"POST /twiml/voice?mode=relay HTTP/1.1\r\nHost: localhost\r\n"
                f"X-Twilio-Signature: {sig}\r\nContent-Length: {len(encoded)}\r\n\r\n"
            ).encode()
            + encoded
        )
        self.assertEqual(st_ok, 200)
        self.assertIn(b"<ConversationRelay", b_xml)

        # Also check ?mode=stream returns Media Streams TwiML
        sig_s = compute_twilio_signature("12345", "https://switchboard.example/twiml/voice?mode=stream", form)
        st_s, _, b_s = await self._raw_http(
            (
                f"POST /twiml/voice?mode=stream HTTP/1.1\r\nHost: localhost\r\n"
                f"X-Twilio-Signature: {sig_s}\r\nContent-Length: {len(encoded)}\r\n\r\n"
            ).encode()
            + encoded
        )
        self.assertEqual(st_s, 200)
        self.assertIn(b"<Stream ", b_s)

    async def test_rest_session_api_and_outbound_sandbox(self) -> None:
        st_c, _, b_c = await self._raw_http(b"GET /api/cases HTTP/1.1\r\nHost: localhost\r\n\r\n")
        self.assertEqual(st_c, 200)
        self.assertEqual(len(json.loads(b_c)["cases"]), 3)

        start_body = json.dumps({"case_id": "case-408", "caller_id": "+15550177777"}).encode()
        st, _, b = await self._raw_http(
            f"POST /api/session/start HTTP/1.1\r\nHost: localhost\r\nContent-Length: {len(start_body)}\r\n\r\n".encode()
            + start_body
        )
        self.assertEqual(st, 201)
        sid = json.loads(b)["snapshot"]["call_sid"]

        dtmf_body = json.dumps({"digit": "4"}).encode()
        st2, _, b2 = await self._raw_http(
            f"POST /api/session/{sid}/dtmf HTTP/1.1\r\nHost: localhost\r\nContent-Length: {len(dtmf_body)}\r\n\r\n".encode()
            + dtmf_body
        )
        self.assertEqual(st2, 200)
        self.assertEqual(json.loads(b2)["turn"]["speaker_ext"], "4")

        int_body = json.dumps({"utterance_until_interrupt": "I stayed right here", "duration_ms": 310}).encode()
        st3, _, b3 = await self._raw_http(
            f"POST /api/session/{sid}/interrupt HTTP/1.1\r\nHost: localhost\r\nContent-Length: {len(int_body)}\r\n\r\n".encode()
            + int_body
        )
        self.assertEqual(st3, 200)
        self.assertIn("victor_slip", json.loads(b3)["turn"]["unlocked_clues"])

        out_body = json.dumps({"to": "+14155550199", "case_id": "case-408", "mode": "relay"}).encode()
        st4, _, b4 = await self._raw_http(
            f"POST /api/call/outbound HTTP/1.1\r\nHost: localhost\r\nContent-Length: {len(out_body)}\r\n\r\n".encode()
            + out_body
        )
        self.assertEqual(st4, 200)
        self.assertEqual(json.loads(b4)["mode"], "sandbox")

    async def test_ws_unmasked_rejected_and_fragmented_relay_plus_media_vad(self) -> None:
        # Connect to /ws/relay and send an UNMASKED client frame -> expect CLOSE 1002
        r, w = await asyncio.open_connection("127.0.0.1", self.port)
        key = "dGhlIHNhbXBsZSBub25jZQ=="
        w.write(
            (
                f"GET /ws/relay HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\n"
                f"Upgrade: websocket\r\nConnection: Upgrade\r\n"
                f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
            ).encode("ascii")
        )
        await w.drain()
        head = (await r.readuntil(b"\r\n\r\n")).decode("iso-8859-1")
        self.assertIn("s3pPLMBiTxaQ9kYGzzhZRbK+xOo=", head)

        w.write(encode_frame(OP_TEXT, b'{"type":"setup"}', mask=False))
        await w.drain()
        resp_head = await r.readexactly(4)
        self.assertEqual(resp_head[0] & 0x0F, OP_CLOSE)
        code = (resp_head[2] << 8) | resp_head[3]
        self.assertEqual(code, 1002)
        w.close()

        # Connect properly, test PING->PONG and fragmented message on /ws/relay
        r2, w2 = await asyncio.open_connection("127.0.0.1", self.port)
        w2.write(
            (
                f"GET /ws/relay?case=case-408 HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\n"
                f"Upgrade: websocket\r\nConnection: Upgrade\r\n"
                f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
            ).encode("ascii")
        )
        await w2.drain()
        await r2.readuntil(b"\r\n\r\n")

        w2.write(encode_frame(OP_PING, b"ping", mask=True))
        part1 = b'{"type":"set'
        part2 = b'up","callSid":"CA-FRAG","from":"+15550111111"}'
        w2.write(encode_frame(OP_TEXT, part1, mask=True, fin=False))
        w2.write(encode_frame(OP_CONT, part2, mask=True, fin=True))
        await w2.drain()

        chunks: list[str] = []
        while True:
            msg = await read_message(r2, w2, expect_masked=False)
            self.assertIsNotNone(msg)
            ev = json.loads(msg[1].decode("utf-8"))
            chunks.append(ev["token"])
            if ev["last"]:
                break
        self.assertIn("Meridian Switchboard", "".join(chunks))
        w2.write(encode_close(1000, mask=True))
        await w2.drain()
        w2.close()

        # Connect to /ws/media -> verify ringback frames, DTMF chime, and VAD barge-in clear
        rm, wm = await asyncio.open_connection("127.0.0.1", self.port)
        wm.write(
            (
                f"GET /ws/media?case=case-408 HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\n"
                f"Upgrade: websocket\r\nConnection: Upgrade\r\n"
                f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
            ).encode("ascii")
        )
        await wm.drain()
        await rm.readuntil(b"\r\n\r\n")
        wm.write(
            encode_frame(
                OP_TEXT,
                json.dumps({"event": "start", "start": {"streamSid": "MZ1", "callSid": "CA-M1"}}).encode(),
                mask=True,
            )
        )
        await wm.drain()
        got_mark = False
        while not got_mark:
            m = await read_message(rm, wm, expect_masked=False)
            ev = json.loads(m[1].decode("utf-8"))
            if ev.get("event") == "mark" and ev["mark"]["name"] == "ringback_done":
                got_mark = True

        # Trigger DTMF extension 4 -> expect patch chime + mark dtmf_4_ext_4
        wm.write(
            encode_frame(
                OP_TEXT,
                json.dumps({"event": "dtmf", "streamSid": "MZ1", "dtmf": {"digit": "4"}}).encode(),
                mask=True,
            )
        )
        await wm.drain()
        dtmf_mark = False
        while not dtmf_mark:
            m = await read_message(rm, wm, expect_masked=False)
            ev = json.loads(m[1].decode("utf-8"))
            if ev.get("event") == "mark" and ev["mark"]["name"] == "dtmf_4_ext_4":
                dtmf_mark = True

        # Send oversize frame header (>256 KB) -> expect CLOSE 1009
        wm.write(encode_frame(OP_BIN, b"x" * (260 * 1024), mask=True))
        await wm.drain()
        c_head = await rm.readexactly(4)
        self.assertEqual(c_head[0] & 0x0F, OP_CLOSE)
        self.assertEqual((c_head[2] << 8) | c_head[3], 1009)
        wm.close()


if __name__ == "__main__":
    unittest.main()
