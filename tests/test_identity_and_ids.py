"""Tests for cryptographic Secure IDs, single username identity, and username cooldowns."""

import os
import re
import sqlite3
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from app import db
from app.main import app, login_limiter, register_limiter

SECURE_ID_RE = re.compile(r"^[23456789ABCDEFGHJKLMNPQRSTUVWXYZ]{4}(-[23456789ABCDEFGHJKLMNPQRSTUVWXYZ]{4}){3}$")


class TestIdentityAndSecureIDs(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._orig_db_path = db.DB_PATH
        self._orig_cooldown = os.environ.get("USERNAME_CHANGE_COOLDOWN_SECONDS")
        os.environ["USERNAME_CHANGE_COOLDOWN_SECONDS"] = "604800"
        db.DB_PATH = Path(self._tmp.name) / "test_identity.db"
        db.init_db()
        register_limiter._hits.clear()
        login_limiter._hits.clear()

    def tearDown(self) -> None:
        if self._orig_cooldown is None:
            os.environ.pop("USERNAME_CHANGE_COOLDOWN_SECONDS", None)
        else:
            os.environ["USERNAME_CHANGE_COOLDOWN_SECONDS"] = self._orig_cooldown
        db.DB_PATH = self._orig_db_path
        self._tmp.cleanup()

    def test_secure_id_format_migration_and_privacy(self) -> None:
        # Simulate an older user row still holding a legacy VB- code and NULL username_changed_at
        with closing(sqlite3.connect(db.DB_PATH)) as conn:
            conn.execute(
                """
                INSERT INTO users (username, user_code, display_name, pin_hash, speak_lang, listen_lang, created_at)
                VALUES ('legacy_user', 'VB-123456', 'Old Display', 'hash', 'en', 'en', 1000.0)
                """
            )
            conn.commit()

        db.init_db()
        migrated = db.get_user("legacy_user")
        self.assertIsNotNone(migrated)
        self.assertFalse(migrated["user_code"].startswith("VB-"))
        self.assertRegex(migrated["user_code"], SECURE_ID_RE)
        self.assertEqual(migrated["display_name"], "legacy_user")

        client = TestClient(app)
        r1 = client.post("/api/register", json={"username": "alice", "pin": "password123"})
        r2 = client.post("/api/register", json={"username": "bob_99", "pin": "password123"})
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r2.status_code, 200)

        alice_data = r1.json()
        bob_data = r2.json()
        self.assertRegex(alice_data["user"]["user_code"], SECURE_ID_RE)
        self.assertRegex(bob_data["user"]["user_code"], SECURE_ID_RE)
        self.assertNotEqual(alice_data["user"]["user_code"], bob_data["user"]["user_code"])

        alice_headers = {"Authorization": f"Bearer {alice_data['token']}"}

        # Partial substring of Bob's Secure ID must NOT match (prevents ID enumeration)
        partial_id = bob_data["user"]["user_code"][:4]
        s_partial = client.get(f"/api/users/search?q={partial_id}", headers=alice_headers)
        self.assertEqual(s_partial.status_code, 200)
        self.assertEqual(s_partial.json()["users"], [])

        # Exact normalized ID (even lowercase and without hyphens) resolves Bob cleanly, without leaking user_code
        compact_id = bob_data["user"]["user_code"].replace("-", "").lower()
        s_exact = client.get(f"/api/users/search?q={compact_id}", headers=alice_headers)
        self.assertEqual(s_exact.status_code, 200)
        found = s_exact.json()["users"]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["username"], "bob_99")
        self.assertNotIn("user_code", found[0])

    def test_duplicate_username_blocked_case_insensitive_and_leading_at(self) -> None:
        client = TestClient(app)
        r1 = client.post("/api/register", json={"username": "Haram_User", "pin": "password123"})
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.json()["user"]["username"], "haram_user")

        for dup in ("haram_user", "HARAM_USER", "@haram_user"):
            r_dup = client.post("/api/register", json={"username": dup, "pin": "password123"})
            self.assertEqual(r_dup.status_code, 409)

        # Sign in works seamlessly with or without @ and case differences
        login_res = client.post("/api/login", json={"username": "@Haram_User", "pin": "password123"})
        self.assertEqual(login_res.status_code, 200)
        self.assertEqual(login_res.json()["user"]["username"], "haram_user")

    def test_username_waiting_period_and_atomic_rename(self) -> None:
        client = TestClient(app)
        alice_r = client.post("/api/register", json={"username": "alice_one", "pin": "password123"})
        bob_r = client.post("/api/register", json={"username": "bob_two", "pin": "password123"})
        self.assertEqual(alice_r.status_code, 200)
        self.assertEqual(bob_r.status_code, 200)

        alice_token = alice_r.json()["token"]
        bob_token = bob_r.json()["token"]
        alice_headers = {"Authorization": f"Bearer {alice_token}"}
        bob_headers = {"Authorization": f"Bearer {bob_token}"}

        # Newly created user must NOT be able to change username immediately
        self.assertFalse(alice_r.json()["user"]["can_change_username"])
        self.assertGreater(alice_r.json()["user"]["username_cooldown_remaining"], 600000)
        blocked = client.patch("/api/profile", json={"username": "alice_new"}, headers=alice_headers)
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("change it again in", blocked.json()["detail"])

        # Add a contact and log a call before renaming so we verify cascade integrity
        db.add_contact("alice_one", "bob_two")
        db.add_contact("bob_two", "alice_one")
        db.log_call("alice_one", "bob_two", "completed")
        db.check_and_increment_ai_usage("2026-12-16", "alice_one", 100, 3600, 500, add_turns=4, add_audio_seconds=12.5)

        # Fast-forward Alice's username_changed_at past the 7-day cooldown window
        old_ts = time.time() - (7 * 86400 + 60)
        with closing(sqlite3.connect(db.DB_PATH)) as conn:
            conn.execute("UPDATE users SET username_changed_at = ? WHERE username = 'alice_one'", (old_ts,))
            conn.commit()

        # Cannot rename to an existing user's username
        conflict = client.patch("/api/profile", json={"username": "@BOB_TWO"}, headers=alice_headers)
        self.assertEqual(conflict.status_code, 409)

        # Valid unique rename succeeds and issues a fresh bearer token
        ok = client.patch("/api/profile", json={"username": "alice_renamed"}, headers=alice_headers)
        self.assertEqual(ok.status_code, 200)
        ok_data = ok.json()
        self.assertEqual(ok_data["user"]["username"], "alice_renamed")
        self.assertEqual(ok_data["user"]["user_code"], alice_r.json()["user"]["user_code"])
        self.assertFalse(ok_data["user"]["can_change_username"])
        new_headers = {"Authorization": f"Bearer {ok_data['token']}"}

        # Immediate second rename is blocked again by waiting period
        blocked_again = client.patch("/api/profile", json={"username": "alice_third"}, headers=new_headers)
        self.assertEqual(blocked_again.status_code, 429)

        # Contacts, call logs, and AI usage followed the renamed account cleanly
        bob_contacts = client.get("/api/contacts", headers=bob_headers).json()["contacts"]
        self.assertEqual([c["username"] for c in bob_contacts], ["alice_renamed"])
        self.assertNotIn("user_code", bob_contacts[0])

        calls = client.get("/api/calls", headers=new_headers).json()["calls"]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["caller"], "alice_renamed")

        usage = db.get_ai_usage("2026-12-16", "alice_renamed")
        self.assertEqual(usage["turns"], 4)
        self.assertAlmostEqual(usage["audio_seconds"], 12.5, places=1)

    def test_healthz_and_cloud_whisper_disable(self) -> None:
        client = TestClient(app)
        res = client.get("/healthz")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"status": "ok"})

        from app import free_translator

        prev = os.environ.get("DISABLE_LOCAL_WHISPER")
        try:
            os.environ["DISABLE_LOCAL_WHISPER"] = "1"
            self.assertIsNone(free_translator._get_local_whisper())
        finally:
            if prev is None:
                os.environ.pop("DISABLE_LOCAL_WHISPER", None)
            else:
                os.environ["DISABLE_LOCAL_WHISPER"] = prev

        head_root = client.head("/")
        self.assertEqual(head_root.status_code, 200)
        head_hz = client.head("/healthz")
        self.assertEqual(head_hz.status_code, 200)
        fav = client.get("/favicon.ico")
        self.assertEqual(fav.status_code, 200)

    def test_voice_selection_persistence_config_and_preview(self) -> None:
        from unittest.mock import AsyncMock, patch
        from app.languages import DEFAULT_VOICE, resolve_edge_tts_voice
        from app.translator import TranslationSession

        client = TestClient(app)
        voices_res = client.get("/api/voices")
        self.assertEqual(voices_res.status_code, 200)
        self.assertEqual(voices_res.json()["default_voice"], DEFAULT_VOICE)
        self.assertGreaterEqual(len(voices_res.json()["voices"]), 10)

        langs_res = client.get("/api/languages")
        self.assertEqual(langs_res.status_code, 200)
        self.assertIn("voices", langs_res.json())

        reg = client.post(
            "/api/register",
            json={"username": "voice_tester", "pin": "password123"},
        )
        self.assertEqual(reg.status_code, 200)
        self.assertEqual(reg.json()["user"]["voice_name"], DEFAULT_VOICE)
        token = reg.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}

        # WebSocket config updates voice_name in Postgres/SQLite and session
        with client.websocket_connect("/ws") as ws:
            ws.send_json({"type": "auth", "token": token})
            self.assertEqual(ws.receive_json()["type"], "auth_ok")
            ws.receive_json()  # requests_update
            ws.receive_json()  # contacts_update
            ws.send_json({"type": "config", "speak_lang": "ur", "listen_lang": "en", "voice_name": "Puck"})
            prof = client.get("/api/profile", headers=headers).json()["user"]
            self.assertEqual(prof["voice_name"], "Puck")

        # Voice normalization + Edge TTS male/female resolution across all supported languages
        self.assertEqual(resolve_edge_tts_voice("en", "Puck"), "en-US-AndrewNeural")
        self.assertEqual(resolve_edge_tts_voice("en", "Kore"), "en-US-JennyNeural")
        self.assertEqual(resolve_edge_tts_voice("bn", "Puck"), "bn-BD-PradeepNeural")
        self.assertEqual(resolve_edge_tts_voice("fa", "Charon"), "fa-IR-FaridNeural")
        from app.free_translator import _dg_language
        from app.languages import SUPPORTED_LANGUAGES
        for lang in SUPPORTED_LANGUAGES:
            self.assertTrue(bool(resolve_edge_tts_voice(lang["code"], "Puck")))
        self.assertEqual(_dg_language("ur"), "ur")

        # TranslatorSession binds source, target, and voice and forces reconnect on changes
        async def noop(*_):
            pass

        ts = TranslationSession(
            api_key="k",
            target_language_code="en",
            on_audio=noop,
            on_event=noop,
            on_interrupted=noop,
            on_error=noop,
            voice_name="Charon",
            source_language_code="ur",
        )
        self.assertTrue(ts.update_config(target="en", source="ur", voice="Charon"))
        self.assertFalse(ts.update_config(target="en", source="hi", voice="Charon"))
        self.assertFalse(ts.update_config(target="en", voice="Aoede"))
        self.assertIn("Urdu (not Hindi)", ts._build_system_instruction())

        # Sound preview endpoint serves audio bytes and rejects unauthenticated requests
        self.assertEqual(client.get("/api/voice-preview?voice=Puck").status_code, 401)
        with patch("app.main._synthesize_voice_preview", new=AsyncMock(return_value=(b"RIFFdemoWAVE", "audio/wav"))):
            prev_res = client.get("/api/voice-preview?voice=Puck", headers=headers)
            self.assertEqual(prev_res.status_code, 200)
            self.assertEqual(prev_res.headers["content-type"], "audio/wav")
            self.assertEqual(prev_res.content, b"RIFFdemoWAVE")

        # Auto floor-hold must stay permanently off so speakers are never put on hold
        from app.main import FLOOR_CONTROL, CallCoordinator, Floor, UserSession
        self.assertFalse(FLOOR_CONTROL)
        coord = CallCoordinator()
        coord.floors["c1"] = Floor(holder="alice")
        s_bob = UserSession("bob", "bob", None, "en", "en")
        s_bob.active_call_id = "c1"
        self.assertFalse(coord.is_held(s_bob))

    def test_ui_i18n_endpoint_preserves_placeholders(self) -> None:
        from types import SimpleNamespace
        from unittest.mock import patch
        from app import main as app_main

        client = TestClient(app)
        app_main._UI_I18N_CACHE.clear()

        # English returns source strings directly
        res_en = client.post("/api/ui-i18n", json={"lang": "en", "strings": {"hi": "Hello {name}"}})
        self.assertEqual(res_en.status_code, 200)
        self.assertEqual(res_en.json()["strings"]["hi"], "Hello {name}")

        # Mocked translation keeps valid placeholders and rejects corrupted placeholder lines
        class FakeClient:
            def __init__(self, *_, **__):
                pass
            async def __aenter__(self):
                return self
            async def __aexit__(self, *args):
                pass
            async def get(self, *_args, **_kwargs):
                payload = [[
                    ["[0] Salut\n", "[0] Hello\n"],
                    ["[1] Ciao brokenplaceholder\n", "[1] Bye {name}\n"],
                ]]
                return SimpleNamespace(status_code=200, json=lambda: payload)

        with patch("httpx.AsyncClient", FakeClient):
            res_it = client.post(
                "/api/ui-i18n",
                json={"lang": "it", "strings": {"hi": "Hello", "bye": "Bye {name}"}},
            )
        self.assertEqual(res_it.status_code, 200)
        strings = res_it.json()["strings"]
        self.assertEqual(strings["hi"], "Salut")
        self.assertEqual(strings["bye"], "Bye {name}")
