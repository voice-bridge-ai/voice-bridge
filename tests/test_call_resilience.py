"""Tests for WhatsApp-style calling resilience, reconnect grace, failover, and heartbeat."""

import asyncio
import json
import os
import unittest
from contextlib import asynccontextmanager
from unittest.mock import patch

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


if __name__ == "__main__":
    unittest.main()
