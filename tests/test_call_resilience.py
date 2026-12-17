"""Tests for WhatsApp-style calling resilience, reconnect grace, failover, and heartbeat."""

import asyncio
import json
import os
import struct
import time
import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import patch

from app import events as ev
from app import main as app_main
from app import translator as app_translator
from app.ai_limits import AILimiter, LimitConfig
from app.free_translator import FreeTranslationSession
from app.translator import TranslationSession


class FakeWebSocket:
    def __init__(self) -> None:
        self.sent_json: list[dict] = []
        self.sent_bytes: list[bytes] = []
        self.closed = False

    async def send_text(self, text: str) -> None:
        self.sent_json.append(json.loads(text))

    async def send_bytes(self, data: bytes) -> None:
        self.sent_bytes.append(data)

    async def close(self, code: int = 1000) -> None:
        self.closed = True


class FakeLiveSession:
    def __init__(self, fail_on_receive: Exception | None = None) -> None:
        self.sent: list[dict] = []
        self._fail_on_receive = fail_on_receive

    async def send_realtime_input(self, **kwargs) -> None:
        self.sent.append(kwargs)

    async def receive(self):
        if self._fail_on_receive is not None:
            raise self._fail_on_receive
        await asyncio.sleep(0.05)
        return
        yield  # pragma: no cover


class FakeTranslator:
    def __init__(self, **kwargs) -> None:
        self.kwargs = kwargs
        self.started = False
        self.closed = False

    def start(self) -> None:
        self.started = True

    async def send_audio(self, chunk: bytes) -> None:
        pass

    async def flush_turn(self, min_idle_seconds: float = 0.5) -> None:
        pass

    async def close(self) -> None:
        self.closed = True


class TranslatorResilienceTests(unittest.IsolatedAsyncioTestCase):
    async def test_bounded_audio_queue_drops_oldest(self) -> None:
        async def noop(*_a, **_kw):
            pass

        sess = TranslationSession(
            api_key="test-key",
            target_language_code="en",
            on_audio=noop,
            on_event=noop,
            on_interrupted=noop,
            on_error=noop,
        )
        sess._running = True
        for i in range(app_translator.MAX_QUEUE_CHUNKS + 10):
            await sess.send_audio(i.to_bytes(4, "little"))

        self.assertEqual(sess._audio_queue.qsize(), app_translator.MAX_QUEUE_CHUNKS)
        first = sess._audio_queue.get_nowait()
        self.assertEqual(int.from_bytes(first, "little"), 10)

    async def test_free_translator_bounded_queue_and_status(self) -> None:
        statuses: list[tuple[str, str]] = []

        async def noop(*_a, **_kw):
            pass

        async def on_status(state: str, detail: str) -> None:
            statuses.append((state, detail))

        sess = FreeTranslationSession(
            target_language_code="en",
            on_audio=noop,
            on_event=noop,
            on_interrupted=noop,
            on_error=noop,
            on_status=on_status,
        )
        sess._running = True
        for i in range(170):
            await sess.send_audio(i.to_bytes(4, "little"))

        self.assertEqual(sess._audio_queue.qsize(), 160)
        first = sess._audio_queue.get_nowait()
        self.assertEqual(int.from_bytes(first, "little"), 10)

        await sess._notify_status("ready", "")
        self.assertEqual(statuses, [("ready", "")])

    async def test_translator_reconnects_and_calls_on_fatal_on_exhaustion(self) -> None:
        statuses: list[str] = []
        fatals: list[str] = []
        connect_calls = 0

        async def noop(*_a, **_kw):
            pass

        async def on_status(state: str, detail: str) -> None:
            statuses.append(state)

        async def on_fatal(reason: str) -> bool:
            fatals.append(reason)
            return True

        sess = TranslationSession(
            api_key="test-key",
            target_language_code="en",
            on_audio=noop,
            on_event=noop,
            on_interrupted=noop,
            on_error=noop,
            on_status=on_status,
            on_fatal=on_fatal,
        )

        @asynccontextmanager
        async def fake_connect(**_kwargs):
            nonlocal connect_calls
            connect_calls += 1
            yield FakeLiveSession(fail_on_receive=RuntimeError("1006 abnormal closure"))

        class FakeClient:
            class aio:
                class live:
                    connect = staticmethod(fake_connect)

        with (
            patch.object(app_translator, "MAX_RECONNECTS", 1),
            patch.object(app_translator, "RECONNECT_BASE_DELAY", 0.01),
            patch.object(app_translator, "RECONNECT_MAX_DELAY", 0.01),
            patch.object(app_translator.genai, "Client", return_value=FakeClient()),
        ):
            sess.start()
            await asyncio.wait_for(sess._task, timeout=2.0)

        self.assertEqual(connect_calls, 2)
        self.assertIn("reconnecting", statuses)
        self.assertEqual(len(fatals), 1)

    async def test_gemini_silence_filtered_and_dialogue_splits_on_pause(self) -> None:
        events: list[dict] = []
        audio_out: list[bytes] = []

        async def on_audio(chunk: bytes) -> None:
            audio_out.append(chunk)

        async def on_event(evt: dict) -> None:
            events.append(evt)

        async def noop(*_a, **_kw) -> None:
            pass

        limiter = AILimiter(
            LimitConfig(
                user_rpm=10,
                user_rph=100,
                user_rpd=1000,
                global_rpm=100,
                global_rpd=1000,
                min_turn_interval_ms=0,
            )
        )
        sess = TranslationSession(
            api_key="test-key",
            target_language_code="en",
            on_audio=on_audio,
            on_event=on_event,
            on_interrupted=noop,
            on_error=noop,
            username="alice",
            limiter=limiter,
        )
        sess._running = True

        silent_12k = b"\x00" * 12000
        voiced_12k = struct.pack("<6000h", *([600] * 6000))
        clock = [1000.0]

        def make_pkt(
            *,
            in_text: str | None = None,
            out_text: str | None = None,
            pcm: bytes | None = None,
            turn_complete: bool = False,
        ):
            return SimpleNamespace(
                go_away=None,
                server_content=SimpleNamespace(
                    input_transcription=SimpleNamespace(text=in_text) if in_text else None,
                    output_transcription=SimpleNamespace(text=out_text) if out_text else None,
                    model_turn=SimpleNamespace(
                        parts=[SimpleNamespace(inline_data=SimpleNamespace(data=pcm))]
                    )
                    if pcm is not None
                    else None,
                    interrupted=False,
                    turn_complete=turn_complete,
                ),
            )

        class _ReceiveOnceSession:
            def __init__(self) -> None:
                self._calls = 0

            async def receive(self):
                self._calls += 1
                if self._calls > 1:
                    return
                # Initial rms=0 idle packets before any speech must be ignored.
                yield make_pkt(pcm=silent_12k)
                clock[0] += 0.25
                yield make_pkt(pcm=silent_12k)

                # First dialogue turn
                clock[0] += 0.25
                yield make_pkt(in_text="Hello there.")
                clock[0] += 0.05
                yield make_pkt(pcm=voiced_12k, out_text="Hola.")
                # Tiny post-word tail within 0.30s is kept; later rms=0 gap frames are dropped.
                clock[0] += 0.20
                yield make_pkt(pcm=silent_12k)

                # Quiet pause >= TURN_IDLE_SECONDS with rms=0 packets arriving from Gemini
                clock[0] += app_translator.TURN_IDLE_SECONDS + 0.35
                yield make_pkt(pcm=silent_12k)

                # Second dialogue turn after pause splits into a new bubble
                yield make_pkt(in_text="How are you?")
                clock[0] += 0.05
                yield make_pkt(pcm=voiced_12k, out_text="Como estas?", turn_complete=True)

        fake_time = SimpleNamespace(monotonic=lambda: clock[0])
        with patch.object(app_translator, "time", fake_time):
            await sess._receive_loop(_ReceiveOnceSession())

        self.assertEqual(len(audio_out), 3)
        self.assertEqual(audio_out[0], voiced_12k)
        self.assertEqual(audio_out[1], silent_12k)
        self.assertEqual(audio_out[2], voiced_12k)

        done_events = [e for e in events if e["stage"] == ev.DONE]
        self.assertEqual(len(done_events), 2)
        self.assertNotEqual(done_events[0]["utt"], done_events[1]["utt"])
        self.assertEqual(done_events[0].get("original"), "Hello there.")
        self.assertEqual(done_events[0].get("translated"), "Hola.")
        self.assertEqual(done_events[1].get("original"), "How are you?")
        self.assertEqual(done_events[1].get("translated"), "Como estas?")


class CallCoordinatorResilienceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.coord = app_main.CallCoordinator()

    def _make_session(self, username: str) -> tuple[app_main.UserSession, FakeWebSocket]:
        ws = FakeWebSocket()
        sess = app_main.UserSession(
            username=username,
            display_name=username,
            websocket=ws,
            speak_lang="en",
            listen_lang="ur",
        )
        return sess, ws

    async def test_ring_timeout_cancels_unanswered_call(self) -> None:
        alice, alice_ws = self._make_session("alice")
        bob, bob_ws = self._make_session("bob")

        with (
            patch.object(app_main, "RING_TIMEOUT_SECONDS", 0.05),
            patch.object(app_main.db, "get_incoming_requests", return_value=[]),
            patch.object(app_main.db, "get_outgoing_requests", return_value=[]),
            patch.object(app_main.db, "get_contacts", return_value=[]),
            patch.object(app_main.db, "add_contact"),
            patch.object(app_main.db, "log_call", return_value=1),
            patch.object(app_main.db, "finish_call_log") as finish_log,
        ):
            await self.coord.connect_user(alice)
            await self.coord.connect_user(bob)
            await self.coord.start_call("alice", "bob")
            self.assertEqual(len(self.coord.pending_calls), 1)

            await asyncio.sleep(0.12)

            self.assertEqual(len(self.coord.pending_calls), 0)
            self.assertIsNone(alice.pending_call_id)
            self.assertIsNone(bob.pending_call_id)
            finish_log.assert_called_with(1, "missed")
            self.assertTrue(
                any(m.get("type") == "call_ended" and m.get("reason") == "No answer." for m in alice_ws.sent_json)
            )
            self.assertTrue(
                any(m.get("type") == "call_ended" and m.get("reason") == "Missed call." for m in bob_ws.sent_json)
            )

    async def test_mid_call_disconnect_grace_and_resume(self) -> None:
        alice, alice_ws = self._make_session("alice")
        bob, bob_ws = self._make_session("bob")

        with (
            patch.object(app_main, "CALL_RECONNECT_GRACE_SECONDS", 0.3),
            patch.object(app_main, "RING_TIMEOUT_SECONDS", 0),
            patch.object(app_main.db, "get_incoming_requests", return_value=[]),
            patch.object(app_main.db, "get_outgoing_requests", return_value=[]),
            patch.object(app_main.db, "get_contacts", return_value=[]),
            patch.object(app_main.db, "add_contact"),
            patch.object(app_main.db, "log_call", return_value=2),
            patch.object(app_main.db, "finish_call_log") as finish_log,
            patch.object(self.coord, "_start_pair_translators", return_value=None) as start_pair,
        ):
            await self.coord.connect_user(alice)
            await self.coord.connect_user(bob)
            await self.coord.start_call("alice", "bob")
            call_id = alice.pending_call_id
            assert call_id is not None
            await self.coord.accept_call("bob", call_id)
            self.assertEqual(start_pair.call_count, 1)

            # Alice drops briefly
            await self.coord.disconnect_user(alice)
            self.assertIn(call_id, self.coord.active_calls)
            self.assertTrue(
                any(m.get("type") == "peer_reconnecting" for m in bob_ws.sent_json)
            )
            finish_log.assert_not_called()

            # Alice reconnects within grace period
            alice2, alice2_ws = self._make_session("alice")
            await self.coord.connect_user(alice2)

            self.assertEqual(alice2.active_call_id, call_id)
            self.assertEqual(start_pair.call_count, 2)
            self.assertTrue(any(m.get("type") == "call_resumed" for m in alice2_ws.sent_json))
            self.assertTrue(any(m.get("type") == "call_resumed" for m in bob_ws.sent_json))

            await self.coord.end_call("bob", call_id)

    async def test_both_users_disconnect_and_resume(self) -> None:
        alice, _ = self._make_session("alice")
        bob, _ = self._make_session("bob")

        with (
            patch.object(app_main, "CALL_RECONNECT_GRACE_SECONDS", 0.3),
            patch.object(app_main, "RING_TIMEOUT_SECONDS", 0),
            patch.object(app_main.db, "get_incoming_requests", return_value=[]),
            patch.object(app_main.db, "get_outgoing_requests", return_value=[]),
            patch.object(app_main.db, "get_contacts", return_value=[]),
            patch.object(app_main.db, "add_contact"),
            patch.object(app_main.db, "log_call", return_value=4),
            patch.object(app_main.db, "finish_call_log"),
            patch.object(self.coord, "_start_pair_translators", return_value=None) as start_pair,
        ):
            await self.coord.connect_user(alice)
            await self.coord.connect_user(bob)
            await self.coord.start_call("alice", "bob")
            call_id = alice.pending_call_id
            assert call_id is not None
            await self.coord.accept_call("bob", call_id)
            self.assertEqual(start_pair.call_count, 1)

            # Both drop within the grace period
            await self.coord.disconnect_user(alice)
            await self.coord.disconnect_user(bob)
            self.assertIn(call_id, self.coord.active_calls)

            # Alice reconnects first while Bob is still reconnecting
            alice2, alice2_ws = self._make_session("alice")
            await self.coord.connect_user(alice2)
            self.assertEqual(alice2.active_call_id, call_id)
            self.assertTrue(
                any(m.get("type") == "call_resumed" and m.get("peer_reconnecting") is True for m in alice2_ws.sent_json)
            )
            self.assertEqual(start_pair.call_count, 1)

            # Bob reconnects: both are back online, translators restart cleanly
            bob2, bob2_ws = self._make_session("bob")
            await self.coord.connect_user(bob2)
            self.assertEqual(bob2.active_call_id, call_id)
            self.assertEqual(start_pair.call_count, 2)
            self.assertTrue(
                any(m.get("type") == "call_resumed" and m.get("peer_reconnecting") is False for m in alice2_ws.sent_json)
            )
            self.assertTrue(
                any(m.get("type") == "call_resumed" and m.get("peer_reconnecting") is False for m in bob2_ws.sent_json)
            )
            await self.coord.end_call("alice", call_id)

    async def test_mid_call_disconnect_grace_expires(self) -> None:
        alice, _ = self._make_session("alice")
        bob, bob_ws = self._make_session("bob")

        with (
            patch.object(app_main, "CALL_RECONNECT_GRACE_SECONDS", 0.05),
            patch.object(app_main, "RING_TIMEOUT_SECONDS", 0),
            patch.object(app_main.db, "get_incoming_requests", return_value=[]),
            patch.object(app_main.db, "get_outgoing_requests", return_value=[]),
            patch.object(app_main.db, "get_contacts", return_value=[]),
            patch.object(app_main.db, "add_contact"),
            patch.object(app_main.db, "log_call", return_value=3),
            patch.object(app_main.db, "finish_call_log") as finish_log,
            patch.object(self.coord, "_start_pair_translators", return_value=None),
        ):
            await self.coord.connect_user(alice)
            await self.coord.connect_user(bob)
            await self.coord.start_call("alice", "bob")
            call_id = alice.pending_call_id
            assert call_id is not None
            await self.coord.accept_call("bob", call_id)

            await self.coord.disconnect_user(alice)
            await asyncio.sleep(0.12)

            self.assertNotIn(call_id, self.coord.active_calls)
            self.assertIsNone(bob.active_call_id)
            finish_log.assert_called_with(3, "completed")
            self.assertTrue(
                any(m.get("type") == "call_ended" and m.get("reason") == "Connection lost." for m in bob_ws.sent_json)
            )

    async def test_gemini_fatal_fails_over_to_free_translator(self) -> None:
        alice, alice_ws = self._make_session("alice")
        bob, _ = self._make_session("bob")
        created: list[tuple[str, FakeTranslator]] = []

        def make_gemini(**kwargs):
            t = FakeTranslator(**kwargs)
            created.append(("gemini", t))
            return t

        def make_free(**kwargs):
            t = FakeTranslator(**kwargs)
            created.append(("free", t))
            return t

        fresh_limiter = AILimiter(LimitConfig(max_concurrent_sessions=10, user_max_concurrent_sessions=5))
        with (
            patch.object(app_main, "ai_limiter", fresh_limiter),
            patch.object(app_main, "TranslationSession", side_effect=make_gemini),
            patch.object(app_main, "FreeTranslationSession", side_effect=make_free),
            patch.dict(os.environ, {"GROQ_API_KEY": "gsk_test_backup"}),
        ):
            await self.coord._start_translator(alice, bob, "ur", "gemini", "gem_key")
            self.assertEqual(len(created), 1)
            self.assertEqual(created[0][0], "gemini")

            # Simulate Gemini exhausting retries
            on_fatal = created[0][1].kwargs["on_fatal"]
            await on_fatal("Gemini unavailable")

            self.assertEqual(len(created), 2)
            self.assertEqual(created[1][0], "free")
            self.assertTrue(created[1][1].started)
            self.assertIs(alice.translator, created[1][1])
            self.assertTrue(
                any(
                    m.get("type") == "translator_status" and m.get("state") == "reconnecting"
                    for m in alice_ws.sent_json
                )
            )

    async def test_cross_speaker_listening_flushes_peer_open_turn(self) -> None:
        alice, _ = self._make_session("alice")
        bob, _ = self._make_session("bob")
        alice_events: list[dict] = []
        created: dict[str, FakeTranslator] = {}

        async def on_alice_event(evt: dict) -> None:
            alice_events.append(evt)

        async def noop(*_a, **_kw) -> None:
            pass

        alice_sess = TranslationSession(
            api_key="test-key",
            target_language_code="ur",
            on_audio=noop,
            on_event=on_alice_event,
            on_interrupted=noop,
            on_error=noop,
            username="alice",
        )
        alice_sess._running = True
        alice_sess._utt = 9001
        alice_sess._original = "First speaker sentence."
        alice_sess._translated = "First speaker translation."
        alice_sess._last_activity = time.monotonic() - 0.6

        def make_gemini(**kwargs):
            t = FakeTranslator(**kwargs)
            created[kwargs["username"]] = t
            return t

        fresh_limiter = AILimiter(LimitConfig(max_concurrent_sessions=10, user_max_concurrent_sessions=5))
        with (
            patch.object(app_main, "ai_limiter", fresh_limiter),
            patch.object(app_main, "TranslationSession", side_effect=make_gemini),
        ):
            await self.coord._start_translator(alice, bob, "ur", "gemini", "gem_key")
            await self.coord._start_translator(bob, alice, "en", "gemini", "gem_key")
            alice.translator = alice_sess

            bob_on_event = created["bob"].kwargs["on_event"]
            await bob_on_event({"utt": 9002, "stage": ev.LISTENING, "target_lang": "en"})

        self.assertIsNone(alice_sess._utt)
        self.assertTrue(any(e["utt"] == 9001 and e["stage"] == ev.DONE for e in alice_events))

    async def test_translator_source_lang_resumption_and_roman_fallback(self) -> None:
        alice, _ = self._make_session("alice")
        bob, _ = self._make_session("bob")
        alice.speak_lang = "ur"
        alice.voice_name = "Charon"
        captured: list[FakeTranslator] = []

        def make_gemini(**kwargs):
            t = FakeTranslator(**kwargs)
            captured.append(t)
            return t

        fresh_limiter = AILimiter(LimitConfig(max_concurrent_sessions=10, user_max_concurrent_sessions=5))
        with (
            patch.object(app_main, "ai_limiter", fresh_limiter),
            patch.object(app_main, "TranslationSession", side_effect=make_gemini),
        ):
            await self.coord._start_translator(alice, bob, "en", "gemini", "gem_key")

        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0].kwargs.get("source_language_code"), "ur")
        self.assertEqual(captured[0].kwargs.get("voice_name"), "Charon")

        # Verify session_resumption_update handle capture & ev.DONE original text fallback when Roman fails
        events: list[dict] = []

        async def on_event(evt: dict) -> None:
            events.append(evt)

        async def noop(*_a, **_kw) -> None:
            pass

        sess = TranslationSession(
            api_key="test-key",
            target_language_code="en",
            on_audio=noop,
            on_event=on_event,
            on_interrupted=noop,
            on_error=noop,
            username="alice",
            source_language_code="ur",
        )
        sess._running = True
        sess._limiter.circuit.mark_rate_limited("groq_llm", 30.0)

        pkt = SimpleNamespace(
            go_away=None,
            session_resumption_update=SimpleNamespace(resumable=True, new_handle="handle_abc123"),
            server_content=SimpleNamespace(
                input_transcription=SimpleNamespace(text="السلام علیکم"),
                output_transcription=SimpleNamespace(text="Hello."),
                model_turn=None,
                interrupted=False,
                turn_complete=True,
            ),
        )

        class _SinglePktSess:
            def __init__(self) -> None:
                self._n = 0

            async def receive(self):
                self._n += 1
                if self._n == 1:
                    yield pkt

        await sess._receive_loop(_SinglePktSess())
        self.assertEqual(sess._resumption_handle, "handle_abc123")
        done = [e for e in events if e["stage"] == ev.DONE]
        self.assertEqual(len(done), 1)
        self.assertEqual(done[0].get("source_lang"), "ur")
        self.assertEqual(done[0].get("original"), "السلام علیکم")


if __name__ == "__main__":
    unittest.main()
