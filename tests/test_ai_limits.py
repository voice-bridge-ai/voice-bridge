"""Automated tests for AI rate limiting, quotas, circuit breakers, and server enforcement."""

import asyncio
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from app import auth, db
from app import events as ev
from app.ai_limits import AILimiter, AudioBandwidthLimiter, LimitConfig
from app.free_translator import FreeTranslationSession
from app.main import app
from app.translator import TranslationSession


class TestAIRateLimiting(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._orig_db_path = db.DB_PATH
        db.DB_PATH = Path(self._tmp.name) / "test_voice_bridge.db"
        db.init_db()

    def tearDown(self) -> None:
        db.DB_PATH = self._orig_db_path
        self._tmp.cleanup()

    def test_per_user_rpm_and_atomic_rejection(self) -> None:
        cfg = LimitConfig(
            user_rpm=3,
            user_rph=100,
            user_rpd=100,
            user_daily_audio_seconds=3600,
            global_rpm=50,
            global_rpd=500,
            min_turn_interval_ms=0,
        )
        lim = AILimiter(cfg)

        for i in range(3):
            res = asyncio.run(lim.acquire_turn("alice", audio_seconds=1.5))
            self.assertTrue(res.allowed, f"turn {i} should be allowed")

        blocked = asyncio.run(lim.acquire_turn("alice", audio_seconds=1.5))
        self.assertFalse(blocked.allowed)
        self.assertEqual(blocked.scope, "user_rpm")
        self.assertGreater(blocked.retry_after, 0.0)

        # Blocked turn must not increment daily usage counters
        status = lim.get_status("alice")
        self.assertEqual(status["user"]["rpd_used"], 3)
        self.assertEqual(status["user"]["rpm_used"], 3)
        self.assertAlmostEqual(status["user"]["audio_seconds_used"], 4.5, places=1)

        # Another user is unaffected by alice's user_rpm
        other = asyncio.run(lim.acquire_turn("bob", audio_seconds=1.0))
        self.assertTrue(other.allowed)

    def test_min_turn_interval_does_not_consume_rpm(self) -> None:
        cfg = LimitConfig(
            user_rpm=2,
            min_turn_interval_ms=500,
            user_rph=100,
            user_rpd=100,
            global_rpm=50,
            global_rpd=500,
        )
        lim = AILimiter(cfg)

        self.assertTrue(lim.acquire_turn_sync("alice").allowed)
        rapid = lim.acquire_turn_sync("alice")
        self.assertFalse(rapid.allowed)
        self.assertEqual(rapid.scope, "min_interval")

        # Only 1 slot should have been consumed
        self.assertEqual(lim.get_status("alice")["user"]["rpm_used"], 1)

    def test_global_rpm_protects_across_users(self) -> None:
        cfg = LimitConfig(
            user_rpm=10,
            global_rpm=3,
            min_turn_interval_ms=0,
            user_rph=100,
            user_rpd=100,
            global_rpd=500,
        )
        lim = AILimiter(cfg)

        self.assertTrue(lim.acquire_turn_sync("u1").allowed)
        self.assertTrue(lim.acquire_turn_sync("u2").allowed)
        self.assertTrue(lim.acquire_turn_sync("u3").allowed)

        u4 = lim.acquire_turn_sync("u4")
        self.assertFalse(u4.allowed)
        self.assertEqual(u4.scope, "global_rpm")
        # u4 should not have consumed personal RPM or daily turns when blocked globally
        self.assertEqual(lim.get_status("u4")["user"]["rpm_used"], 0)
        self.assertEqual(lim.get_status("u4")["user"]["rpd_used"], 0)

    def test_daily_quota_persists_across_limiter_restarts(self) -> None:
        cfg = LimitConfig(
            user_rpm=50,
            user_rph=100,
            user_rpd=2,
            user_daily_audio_seconds=10.0,
            global_rpm=50,
            global_rpd=500,
            min_turn_interval_ms=0,
        )
        lim1 = AILimiter(cfg)
        self.assertTrue(lim1.acquire_turn_sync("alice", audio_seconds=2.0).allowed)
        self.assertTrue(lim1.acquire_turn_sync("alice", audio_seconds=2.0).allowed)

        # Simulate server restart with a brand new AILimiter instance
        lim2 = AILimiter(cfg)
        res = lim2.acquire_turn_sync("alice", audio_seconds=1.0)
        self.assertFalse(res.allowed)
        self.assertEqual(res.scope, "daily_quota")
        self.assertIn("Daily AI turn limit", res.reason)

        # Audio seconds daily quota check via record_streamed_audio
        res_audio = asyncio.run(lim2.record_streamed_audio("bob", 8.0))
        self.assertTrue(res_audio.allowed)
        res_audio_over = asyncio.run(lim2.record_streamed_audio("bob", 3.0))
        self.assertFalse(res_audio_over.allowed)
        self.assertEqual(res_audio_over.scope, "user_audio_daily")

    def test_concurrent_session_limits(self) -> None:
        cfg = LimitConfig(
            max_concurrent_sessions=2,
            user_max_concurrent_sessions=1,
            user_rpd=100,
            global_rpd=500,
        )
        lim = AILimiter(cfg)

        self.assertTrue(lim.acquire_session("s1", "alice").allowed)
        # Same user second session blocked
        dup = lim.acquire_session("s2", "alice")
        self.assertFalse(dup.allowed)
        self.assertEqual(dup.scope, "user_sessions")

        self.assertTrue(lim.acquire_session("s3", "bob").allowed)
        # Global max=2 reached
        glob = lim.acquire_session("s4", "charlie")
        self.assertFalse(glob.allowed)
        self.assertEqual(glob.scope, "global_sessions")

        lim.release_session("s1")
        self.assertTrue(lim.acquire_session("s4", "charlie").allowed)

    def test_audio_bandwidth_and_ws_control_limiters(self) -> None:
        bw = AudioBandwidthLimiter(rate_bytes_per_sec=32000, burst_bytes=32000, max_frame_bytes=16000)
        self.assertFalse(bw.allow(20000))  # exceeds max_frame_bytes
        self.assertTrue(bw.allow(16000))
        self.assertTrue(bw.allow(16000))
        self.assertFalse(bw.allow(8000))  # bucket drained

        lim = AILimiter(LimitConfig(ws_control_rpm=2))
        self.assertTrue(lim.allow_ws_control("alice").allowed)
        self.assertTrue(lim.allow_ws_control("alice").allowed)
        c3 = lim.allow_ws_control("alice")
        self.assertFalse(c3.allowed)
        self.assertEqual(c3.scope, "ws_control")

    def test_provider_429_circuit_breaker_and_free_session_blocking(self) -> None:
        cfg = LimitConfig(
            user_rpm=1,
            user_rph=10,
            user_rpd=10,
            global_rpm=10,
            global_rpd=100,
            min_turn_interval_ms=0,
            provider_cooldown_seconds=30.0,
        )
        lim = AILimiter(cfg)

        events: list[dict] = []
        errors: list[str] = []

        async def on_audio(_: bytes) -> None:
            pass

        async def on_event(e: dict) -> None:
            events.append(e)

        async def on_interrupted() -> None:
            pass

        async def on_error(msg: str) -> None:
            errors.append(msg)

        sess = FreeTranslationSession(
            target_language_code="zh",
            on_audio=on_audio,
            on_event=on_event,
            on_interrupted=on_interrupted,
            on_error=on_error,
            source_language_code="en",
            username="alice",
            limiter=lim,
        )
        sess._running = True

        async def run_flow() -> None:
            # First call allowed; mock Groq 429 on STT -> marks circuit breaker & skips Groq on 2nd call
            resp_429 = MagicMock()
            resp_429.status_code = 429
            resp_429.headers = {"retry-after": "35"}
            mock_http = MagicMock()
            mock_http.is_closed = False
            mock_http.post = AsyncMock(return_value=resp_429)
            sess._http = mock_http

            with patch.dict("os.environ", {"GROQ_API_KEY": "gsk_test"}):
                with patch.object(sess, "_transcribe_groq", wraps=sess._transcribe_groq) as spy_groq:
                    res1 = await sess._transcribe_groq(b"\x00" * 3200, "gsk_test", "en", "")
                    self.assertIsNone(res1)
                    self.assertFalse(lim.circuit.is_available("groq_stt"))
                    self.assertGreaterEqual(lim.circuit.cooldown_remaining("groq_stt"), 30.0)

                    # Now run _transcribe: should bypass Groq completely because circuit is open
                    with patch("app.free_translator._get_local_whisper") as mock_local:
                        seg = MagicMock()
                        seg.text = "hello world"
                        seg.no_speech_prob = 0.0
                        seg.avg_logprob = -0.2
                        seg.compression_ratio = 1.0
                        info = MagicMock()
                        info.language = "en"
                        mock_local.return_value.transcribe.return_value = ([seg], info)

                        text, lang = await sess._transcribe(b"\x00" * 3200, "en")
                        self.assertEqual(text, "hello world")
                        self.assertEqual(lang, "en")
                        # spy_groq was only called once (not during _transcribe!)
                        self.assertEqual(spy_groq.call_count, 1)

            # Now test _process rate limiting: 1st turn succeeds, 2nd turn is blocked before STT/LLM/TTS
            with (
                patch.object(sess, "_transcribe", AsyncMock(return_value=("hi", "en"))) as mock_stt,
                patch.object(sess, "_translate", AsyncMock(return_value="你好")) as mock_tr,
                patch.object(sess, "_synthesize", AsyncMock(return_value=b"\x00" * 4800)) as mock_tts,
            ):
                fut1 = asyncio.get_running_loop().create_future()
                await sess._process(1, b"\x00" * 3200, None, fut1)
                self.assertEqual(mock_stt.call_count, 1)
                self.assertEqual(mock_tr.call_count, 1)
                self.assertEqual(mock_tts.call_count, 1)

                fut2 = asyncio.get_running_loop().create_future()
                await sess._process(2, b"\x00" * 3200, None, fut2)
                # Must NOT call STT, LLM, or TTS on rate-limited turn
                self.assertEqual(mock_stt.call_count, 1)
                self.assertEqual(mock_tr.call_count, 1)
                self.assertEqual(mock_tts.call_count, 1)

        asyncio.run(run_flow())
        self.assertTrue(any(e.get("utt") == 2 and e.get("stage") == ev.DROPPED for e in events))
        self.assertEqual(len(errors), 1)
        self.assertIn("rate limit", errors[0].lower())

    def test_api_ai_limits_endpoint(self) -> None:
        client = TestClient(app)
        reg = client.post(
            "/api/register",
            json={"username": "lim_tester", "display_name": "Tester", "pin": "12345678"},
        )
        self.assertEqual(reg.status_code, 200)
        token = reg.json()["token"]

        res = client.get("/api/ai-limits", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertIn("user", body)
        self.assertIn("global", body)
        self.assertIn("provider_cooldowns", body)
        self.assertEqual(body["user"]["rpd_used"], 0)

    def test_gemini_session_gating_and_roman_429(self) -> None:
        cfg = LimitConfig(
            user_rpm=1,
            user_rph=10,
            user_rpd=10,
            global_rpm=10,
            global_rpd=100,
            min_turn_interval_ms=0,
            provider_cooldown_seconds=25.0,
        )
        lim = AILimiter(cfg)
        events: list[dict] = []
        errors: list[str] = []

        async def noop_audio(_: bytes) -> None:
            pass

        async def on_event(e: dict) -> None:
            events.append(e)

        async def noop_int() -> None:
            pass

        async def on_error(msg: str) -> None:
            errors.append(msg)

        ts = TranslationSession(
            api_key="test_key",
            target_language_code="en",
            on_audio=noop_audio,
            on_event=on_event,
            on_interrupted=noop_int,
            on_error=on_error,
            username="gemini_u",
            limiter=lim,
        )
        ts._running = True

        async def run_gemini_checks() -> None:
            # First turn succeeds; end it, then second turn is rate-limited & sets gate
            self.assertTrue(await ts._begin_turn())
            await ts._end_turn(ev.DONE)
            self.assertFalse(await ts._begin_turn())
            self.assertGreater(ts._gate_until, time.monotonic())
            self.assertEqual(len(errors), 1)
            self.assertIn("rate limit", errors[0].lower())

            # Test _roman_once marks groq_llm circuit on 429
            ts._utt = 99
            ts._original = "سلام"
            resp_429 = MagicMock()
            resp_429.status_code = 429
            resp_429.headers = {}
            mock_http = MagicMock()
            mock_http.is_closed = False
            mock_http.post = AsyncMock(return_value=resp_429)
            ts._http = mock_http
            ok = await ts._roman_once()
            self.assertFalse(ok)
            self.assertFalse(lim.circuit.is_available("groq_llm"))

        asyncio.run(run_gemini_checks())

    def test_gemini_multi_turn_receive_and_auto_provider(self) -> None:
        from types import SimpleNamespace
        from app.main import coordinator

        with patch.dict("os.environ", {"GEMINI_API_KEY": "test_gemini_key_value", "TRANSLATION_PROVIDER": "auto"}):
            prov, key = coordinator._provider_and_key()
            self.assertEqual(prov, "gemini")
            self.assertEqual(key, "test_gemini_key_value")

        cfg = LimitConfig(user_rpm=20, user_rph=100, user_rpd=100, global_rpm=50, global_rpd=500, min_turn_interval_ms=0)
        lim = AILimiter(cfg)
        events: list[dict] = []
        audio_chunks: list[bytes] = []

        async def on_audio(b: bytes) -> None:
            audio_chunks.append(b)

        async def on_event(e: dict) -> None:
            events.append(e)

        async def noop() -> None:
            pass

        async def on_err(_: str) -> None:
            pass

        ts = TranslationSession(
            api_key="test_key",
            target_language_code="en",
            on_audio=on_audio,
            on_event=on_event,
            on_interrupted=noop,
            on_error=on_err,
            username="multi_u",
            limiter=lim,
        )
        ts._running = True

        turn1 = [
            SimpleNamespace(go_away=None, server_content=SimpleNamespace(
                input_transcription=SimpleNamespace(text="Salam"),
                output_transcription=SimpleNamespace(text="Hello"),
                model_turn=SimpleNamespace(parts=[SimpleNamespace(inline_data=SimpleNamespace(data=b"\x01\x02"))]),
                interrupted=False,
                turn_complete=True,
            )),
        ]
        turn2 = [
            SimpleNamespace(go_away=None, server_content=SimpleNamespace(
                input_transcription=SimpleNamespace(text="Shukriya"),
                output_transcription=SimpleNamespace(text="Thank you"),
                model_turn=SimpleNamespace(parts=[SimpleNamespace(inline_data=SimpleNamespace(data=b"\x03\x04"))]),
                interrupted=False,
                turn_complete=True,
            )),
        ]
        go_away_turn = [
            SimpleNamespace(go_away=SimpleNamespace(time_left="50s"), server_content=None),
        ]
        calls = iter([turn1, turn2, go_away_turn])

        class FakeSession:
            async def receive(self):
                for item in next(calls, []):
                    yield item

        asyncio.run(ts._receive_loop(FakeSession()))
        self.assertTrue(ts._reconnect_requested)
        self.assertEqual(audio_chunks, [b"\x01\x02", b"\x03\x04"])
        done_texts = [e.get("translated") for e in events if e.get("stage") == ev.DONE]
        self.assertEqual(done_texts, ["Hello", "Thank you"])


if __name__ == "__main__":
    unittest.main()
