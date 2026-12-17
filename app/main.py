"""FastAPI server for WhatsApp-style voice-bridge calling and translation."""

import asyncio
import importlib.util
import json
import logging
import os
import re
import time
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import auth, db
from app import events as ev
from app.ai_limits import AudioBandwidthLimiter, ai_limiter
from app.free_translator import FreeTranslationSession, preload_local_whisper
from app.languages import (
    DEFAULT_VOICE,
    LANGUAGE_CODES,
    SUPPORTED_LANGUAGES,
    VOICE_PRESETS,
    normalize_voice_name,
    resolve_edge_tts_voice,
)
from app.translator import TranslationSession

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

load_dotenv(dotenv_path=BASE_DIR / ".env")
db.init_db()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Warm the local STT model so the first phrase of the first call isn't slow.
    warmup = asyncio.create_task(asyncio.to_thread(preload_local_whisper))
    yield
    warmup.cancel()


app = FastAPI(title="voice-bridge", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

USERNAME_RE = re.compile(r"^[a-z0-9_.-]{2,24}$")
login_limiter = auth.RateLimiter(limit=6, window=300)
register_limiter = auth.RateLimiter(limit=10, window=3600)
preview_limiter = auth.RateLimiter(limit=30, window=60)
_voice_preview_cache: dict[str, tuple[bytes, str]] = {}


def current_user(authorization: str = Header(default="")) -> str:
    """Authenticated username from the `Authorization: Bearer <token>` header."""
    scheme, _, token = authorization.partition(" ")
    username = auth.verify_token(token) if scheme.lower() == "bearer" else None
    if not username or not db.get_user(username):
        raise HTTPException(401, "Not signed in.")
    return username


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "unknown")


class RegisterRequest(BaseModel):
    username: str
    display_name: str = ""
    pin: str
    speak_lang: str = "auto"
    listen_lang: str = "en"
    voice_name: str = DEFAULT_VOICE


class LoginRequest(BaseModel):
    username: str
    pin: str


class AddContactRequest(BaseModel):
    contact_username: str


class ContactRequestCreate(BaseModel):
    identifier: str


class ContactRequestRespond(BaseModel):
    accept: bool


class UpdateProfileRequest(BaseModel):
    username: str | None = None
    display_name: str | None = None


@dataclass
class UserSession:
    username: str
    display_name: str
    websocket: WebSocket
    speak_lang: str
    listen_lang: str
    voice_name: str = DEFAULT_VOICE
    smart_cleanup: bool = True
    is_muted: bool = False
    active_call_id: str | None = None
    pending_call_id: str | None = None
    solo_target_lang: str | None = None
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()), repr=False)
    audio_limiter: AudioBandwidthLimiter = field(default_factory=ai_limiter.new_audio_limiter, repr=False)
    translator: TranslationSession | FreeTranslationSession | None = field(default=None, repr=False)


@dataclass
class PendingCall:
    call_id: str
    caller: str
    callee: str
    log_id: int


@dataclass
class ActiveCall:
    call_id: str
    user_a: str
    user_b: str
    log_id: int


FLOOR_CONTROL = False  # Always full-duplex: never hold either speaker's mic automatically
RING_TIMEOUT_SECONDS = float(os.getenv("RING_TIMEOUT_SECONDS", "35"))
CALL_RECONNECT_GRACE_SECONDS = float(os.getenv("CALL_RECONNECT_GRACE_SECONDS", "45"))
WS_SERVER_KEEPALIVE_SECONDS = float(os.getenv("WS_SERVER_KEEPALIVE_SECONDS", "20"))


async def _run_db(fn, *args, **kwargs):
    """Offloads network Postgres calls to a worker thread so WS audio never stalls."""
    if db.is_postgres():
        return await asyncio.to_thread(fn, *args, **kwargs)
    return fn(*args, **kwargs)


@dataclass
class Floor:
    """Legacy stub preserved for test compatibility; automatic mic holding is permanently disabled."""

    holder: str | None = None
    active_utts: dict[str, set[int]] = field(default_factory=dict)
    busy_until: float = 0.0
    last_activity: float = 0.0

    def free_for(self, username: str) -> bool:
        return True


class CallCoordinator:
    """Manages online user presence, ringing, and active translated calls."""

    def __init__(self) -> None:
        self.online: dict[str, UserSession] = {}
        self.pending_calls: dict[str, PendingCall] = {}
        self.active_calls: dict[str, ActiveCall] = {}
        self.floors: dict[str, Floor] = {}
        self._ring_timers: dict[str, asyncio.Task] = {}
        self._reconnect_timers: dict[str, asyncio.Task] = {}
        self._disconnected_in_call: dict[str, str] = {}

    @staticmethod
    def _has_backup_translator() -> bool:
        if os.getenv("GROQ_API_KEY", "").strip():
            return True
        if os.getenv("DEEPGRAM_API_KEY", "").strip():
            return True
        return importlib.util.find_spec("faster_whisper") is not None

    def _cancel_ring_timeout(self, call_id: str) -> None:
        task = self._ring_timers.pop(call_id, None)
        if task and not task.done():
            task.cancel()

    def _schedule_ring_timeout(self, call_id: str) -> None:
        self._cancel_ring_timeout(call_id)
        if RING_TIMEOUT_SECONDS <= 0:
            return

        async def _timeout() -> None:
            try:
                await asyncio.sleep(RING_TIMEOUT_SECONDS)
            except asyncio.CancelledError:
                return
            pending = self.pending_calls.get(call_id)
            if pending:
                await self.cancel_or_decline(pending.caller, call_id, reason="no_answer")

        self._ring_timers[call_id] = asyncio.create_task(_timeout())

    def _cancel_reconnect_timer(self, username: str) -> None:
        task = self._reconnect_timers.pop(username, None)
        if task and not task.done():
            task.cancel()

    def _provider_and_key(self) -> tuple[str, str]:
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        has_gemini = bool(api_key and api_key != "your_api_key_here")
        provider = os.getenv("TRANSLATION_PROVIDER", "").strip().lower()
        if provider not in {"gemini", "free"}:
            provider = "gemini" if has_gemini else "free"
        return provider, api_key

    async def connect_user(self, session: UserSession) -> None:
        old = self.online.get(session.username)
        if old:
            await self._send_json(old.websocket, {"type": "replaced"})
            await self.disconnect_user(old, allow_grace=False)
            try:
                await old.websocket.close(code=4000)
            except Exception:
                pass
        self.online[session.username] = session

        # Resume an active call if the user reconnected within the grace window.
        held_call_id = self._disconnected_in_call.pop(session.username, None)
        self._cancel_reconnect_timer(session.username)
        if held_call_id and held_call_id in self.active_calls:
            active = self.active_calls[held_call_id]
            peer_name = active.user_b if active.user_a == session.username else active.user_a
            peer = self.online.get(peer_name)
            if peer and peer.active_call_id == held_call_id:
                session.active_call_id = held_call_id
                session.is_muted = False
                await self._start_pair_translators(session, peer)
                provider, _ = self._provider_and_key()
                for me, other in ((session, peer), (peer, session)):
                    await self._send_json(
                        me.websocket,
                        {
                            "type": "call_resumed",
                            "call_id": held_call_id,
                            "provider": provider,
                            "peer_reconnecting": False,
                            "peer": {
                                "username": other.username,
                                "display_name": other.display_name,
                                "speak_lang": other.speak_lang,
                                "listen_lang": other.listen_lang,
                            },
                        },
                    )
            elif self._disconnected_in_call.get(peer_name) == held_call_id:
                session.active_call_id = held_call_id
                session.is_muted = False
                await self._send_json(
                    session.websocket,
                    {
                        "type": "call_resumed",
                        "call_id": held_call_id,
                        "peer_reconnecting": True,
                        "peer": {
                            "username": peer_name,
                            "display_name": peer_name,
                        },
                    },
                )

        await self.send_requests_to(session.username)
        await self.broadcast_contacts()

    async def send_requests_to(self, username: str) -> None:
        sess = self.online.get(username)
        if not sess:
            return
        incoming = await _run_db(db.get_incoming_requests, username)
        outgoing = await _run_db(db.get_outgoing_requests, username)
        await self._send_json(
            sess.websocket,
            {
                "type": "requests_update",
                "incoming": incoming,
                "outgoing": outgoing,
            },
        )

    def rename_online_user(self, old_username: str, new_username: str) -> None:
        old_u = old_username.strip().lower()
        new_u = new_username.strip().lower()
        sess = self.online.pop(old_u, None)
        if sess:
            sess.username = new_u
            sess.display_name = new_u
            self.online[new_u] = sess

    async def disconnect_user(self, session: UserSession, allow_grace: bool = True) -> None:
        if self.online.get(session.username) is not session:
            return
        self.online.pop(session.username, None)

        if session.pending_call_id:
            await self.cancel_or_decline(session.username, session.pending_call_id, reason="missed")
        if session.active_call_id:
            call_id = session.active_call_id
            active = self.active_calls.get(call_id)
            peer_name = (
                (active.user_b if active.user_a == session.username else active.user_a)
                if active
                else None
            )
            peer = self.online.get(peer_name) if peer_name else None
            peer_in_grace = bool(peer_name and self._disconnected_in_call.get(peer_name) == call_id)
            if allow_grace and active and (peer or peer_in_grace) and CALL_RECONNECT_GRACE_SECONDS > 0:
                await self._close_translator(session)
                if peer:
                    await self._close_translator(peer)
                self._disconnected_in_call[session.username] = call_id
                if peer:
                    await self._send_json(
                        peer.websocket,
                        {
                            "type": "peer_reconnecting",
                            "call_id": call_id,
                            "peer": session.username,
                            "grace_seconds": int(CALL_RECONNECT_GRACE_SECONDS),
                        },
                    )
                self._cancel_reconnect_timer(session.username)

                async def _expire_grace(u: str = session.username, cid: str = call_id) -> None:
                    try:
                        await asyncio.sleep(CALL_RECONNECT_GRACE_SECONDS)
                    except asyncio.CancelledError:
                        return
                    if self._disconnected_in_call.get(u) == cid:
                        self._disconnected_in_call.pop(u, None)
                        await self.end_call(u, cid, reason="Connection lost.")

                self._reconnect_timers[session.username] = asyncio.create_task(_expire_grace())
            else:
                await self.end_call(session.username, call_id, reason="Connection lost.")
        else:
            await self._close_translator(session)
        await self.broadcast_contacts()

    def build_contacts_payload(self, username: str) -> list[dict]:
        contacts = db.get_contacts(username)
        result = []
        for c in contacts:
            u = c["username"]
            sess = self.online.get(u)
            status = "offline"
            if sess:
                if sess.active_call_id:
                    status = "in_call"
                elif sess.pending_call_id:
                    status = "ringing"
                else:
                    status = "online"
            elif u in self._disconnected_in_call:
                status = "in_call"
            result.append(
                {
                    "username": u,
                    "display_name": u,
                    "speak_lang": sess.speak_lang if sess else c["speak_lang"],
                    "listen_lang": sess.listen_lang if sess else c["listen_lang"],
                    "status": status,
                }
            )
        return result

    async def broadcast_contacts(self) -> None:
        for uname, sess in list(self.online.items()):
            payload = await _run_db(self.build_contacts_payload, uname)
            await self._send_json(
                sess.websocket,
                {"type": "contacts_update", "contacts": payload},
            )

    async def start_call(self, caller_name: str, target_name: str) -> None:
        caller = self.online.get(caller_name)
        if not caller:
            return
        target_u = target_name.strip().lower()
        if target_u == caller_name:
            await self._send_json(caller.websocket, {"type": "error", "message": "Cannot call yourself."})
            return
        if caller.active_call_id or caller.pending_call_id:
            await self._send_json(caller.websocket, {"type": "error", "message": "You are already in a call."})
            return

        if target_u in self._disconnected_in_call:
            await self._send_json(caller.websocket, {"type": "error", "message": "That person is currently on another call."})
            return

        callee = self.online.get(target_u)
        if not callee:
            user_row = await _run_db(db.get_user, target_u)
            msg = f"@{target_u} is offline." if user_row else f"User @{target_u} not found."
            await self._send_json(caller.websocket, {"type": "error", "message": msg})
            return
        if callee.active_call_id or callee.pending_call_id:
            await self._send_json(caller.websocket, {"type": "error", "message": f"{callee.display_name} is on another call."})
            return

        # Stop solo test if running
        if caller.solo_target_lang:
            await self.stop_solo(caller_name)

        can = ai_limiter.can_start_session(caller_name)
        if not can.allowed:
            await self._send_json(caller.websocket, {"type": "error", "message": can.reason})
            return

        # Ensure both are in each other's contacts
        await _run_db(db.add_contact, caller_name, target_u)
        await _run_db(db.add_contact, target_u, caller_name)

        call_id = str(uuid.uuid4())[:8]
        log_id = await _run_db(db.log_call, caller_name, target_u, "ringing")
        pending = PendingCall(call_id=call_id, caller=caller_name, callee=target_u, log_id=log_id)
        self.pending_calls[call_id] = pending
        caller.pending_call_id = call_id
        callee.pending_call_id = call_id

        await self._send_json(
            caller.websocket,
            {
                "type": "outgoing_ringing",
                "call_id": call_id,
                "peer": {
                    "username": callee.username,
                    "display_name": callee.display_name,
                    "speak_lang": callee.speak_lang,
                    "listen_lang": callee.listen_lang,
                },
            },
        )
        await self._send_json(
            callee.websocket,
            {
                "type": "incoming_call",
                "call_id": call_id,
                "peer": {
                    "username": caller.username,
                    "display_name": caller.display_name,
                    "speak_lang": caller.speak_lang,
                    "listen_lang": caller.listen_lang,
                },
            },
        )
        self._schedule_ring_timeout(call_id)
        await self.broadcast_contacts()

    async def accept_call(self, callee_name: str, call_id: str) -> None:
        pending = self.pending_calls.get(call_id)
        if not pending or pending.callee != callee_name:
            return
        self._cancel_ring_timeout(call_id)
        caller = self.online.get(pending.caller)
        callee = self.online.get(pending.callee)
        if not caller or not callee:
            await self.cancel_or_decline(callee_name, call_id, reason="missed")
            return

        self.pending_calls.pop(call_id, None)
        caller.pending_call_id = None
        callee.pending_call_id = None

        if callee.solo_target_lang:
            await self.stop_solo(callee_name)

        active = ActiveCall(call_id=call_id, user_a=caller.username, user_b=callee.username, log_id=pending.log_id)
        self.active_calls[call_id] = active
        self.floors[call_id] = Floor()
        caller.active_call_id = call_id
        callee.active_call_id = call_id
        caller.is_muted = False
        callee.is_muted = False

        await self._start_pair_translators(caller, callee)
        await self._send_call_started(caller, callee, call_id)
        await self._send_call_started(callee, caller, call_id)
        await self.broadcast_contacts()

    async def cancel_or_decline(self, actor_name: str, call_id: str, reason: str = "declined") -> None:
        self._cancel_ring_timeout(call_id)
        pending = self.pending_calls.pop(call_id, None)
        if not pending:
            return

        caller = self.online.get(pending.caller)
        callee = self.online.get(pending.callee)
        if caller and caller.pending_call_id == call_id:
            caller.pending_call_id = None
        if callee and callee.pending_call_id == call_id:
            callee.pending_call_id = None

        if reason == "no_answer":
            msg_for_caller = "No answer."
            msg_for_callee = "Missed call."
        else:
            msg_for_caller = "Call cancelled." if actor_name == pending.caller else "Call declined."
            msg_for_callee = "Missed call." if actor_name == pending.caller else "Call declined."
        if caller:
            await self._send_json(caller.websocket, {"type": "call_ended", "reason": msg_for_caller})
        if callee:
            await self._send_json(callee.websocket, {"type": "call_ended", "reason": msg_for_callee})

        final_status = "missed" if actor_name == pending.caller or reason in {"missed", "no_answer"} else "declined"
        await _run_db(db.finish_call_log, pending.log_id, final_status)
        await self.broadcast_contacts()

    async def end_call(self, actor_name: str, call_id: str, reason: str = "Call ended.") -> None:
        active = self.active_calls.pop(call_id, None)
        self.floors.pop(call_id, None)
        if not active:
            return
        for u in (active.user_a, active.user_b):
            self._disconnected_in_call.pop(u, None)
            self._cancel_reconnect_timer(u)

        user_a = self.online.get(active.user_a)
        user_b = self.online.get(active.user_b)
        for sess in (user_a, user_b):
            if sess:
                if sess.active_call_id == call_id:
                    sess.active_call_id = None
                sess.is_muted = False
                await self._close_translator(sess)
                await self._send_json(sess.websocket, {"type": "call_ended", "reason": reason})

        await _run_db(db.finish_call_log, active.log_id, "completed")
        await self.broadcast_contacts()

    async def start_solo(self, username: str, target_lang: str) -> None:
        sess = self.online.get(username)
        if not sess or sess.active_call_id or sess.pending_call_id:
            return
        if sess.translator is None:
            can = ai_limiter.can_start_session(username)
            if not can.allowed:
                await self._send_json(sess.websocket, {"type": "error", "message": can.reason})
                return
        if target_lang not in LANGUAGE_CODES:
            target_lang = "zh"
        sess.solo_target_lang = target_lang
        provider, api_key = self._provider_and_key()
        await self._start_translator(sess, sess, target_lang, provider, api_key)
        if sess.translator is not None:
            await self._send_json(
                sess.websocket,
                {"type": "solo_started", "target_lang": target_lang, "provider": provider},
            )
        else:
            sess.solo_target_lang = None

    async def stop_solo(self, username: str) -> None:
        sess = self.online.get(username)
        if not sess:
            return
        sess.solo_target_lang = None
        await self._close_translator(sess)
        await self._send_json(sess.websocket, {"type": "solo_stopped"})

    async def reconfigure_user(self, sess: UserSession) -> None:
        """Applies language/cleanup/voice changes. Live-updates running translators when the
        provider allows it, so a settings tweak never drops the phrase being translated."""
        await asyncio.to_thread(
            db.update_user_langs,
            sess.username,
            sess.speak_lang,
            sess.listen_lang,
            sess.voice_name,
        )
        provider, api_key = self._provider_and_key()

        if sess.active_call_id:
            active = self.active_calls.get(sess.active_call_id)
            if active:
                other_name = active.user_b if active.user_a == sess.username else active.user_a
                other = self.online.get(other_name)
                if other:
                    # sess speaks -> other hears (other.listen_lang); other speaks -> sess hears.
                    if not self._live_update(sess, target=other.listen_lang, source=sess.speak_lang, voice=sess.voice_name):
                        await self._start_translator(sess, other, other.listen_lang, provider, api_key)
                    if not self._live_update(other, target=sess.listen_lang, source=other.speak_lang, voice=other.voice_name):
                        await self._start_translator(other, sess, sess.listen_lang, provider, api_key)
        elif sess.solo_target_lang:
            if not self._live_update(sess, target=sess.solo_target_lang, source=sess.speak_lang, voice=sess.voice_name):
                await self._start_translator(sess, sess, sess.solo_target_lang, provider, api_key)

        await self.broadcast_contacts()

    @staticmethod
    def _live_update(
        speaker: "UserSession",
        target: str,
        source: str | None = None,
        voice: str | None = None,
    ) -> bool:
        tr = speaker.translator
        if tr is None:
            return False
        return tr.update_config(
            target=target,
            source=source if source is not None else speaker.speak_lang,
            cleanup=speaker.smart_cleanup,
            voice=voice if voice is not None else speaker.voice_name,
        )

    async def _start_pair_translators(self, user_a: UserSession, user_b: UserSession) -> None:
        provider, api_key = self._provider_and_key()
        await self._start_translator(user_a, user_b, user_b.listen_lang, provider, api_key)
        await self._start_translator(user_b, user_a, user_a.listen_lang, provider, api_key)

    async def _send_call_started(self, receiver: UserSession, peer: UserSession, call_id: str) -> None:
        await self._send_json(
            receiver.websocket,
            {
                "type": "call_started",
                "call_id": call_id,
                "peer": {
                    "username": peer.username,
                    "display_name": peer.display_name,
                    "speak_lang": peer.speak_lang,
                    "listen_lang": peer.listen_lang,
                },
            },
        )

    # ---- turn-taking ("floor" disabled: full-duplex always) --------------------------------

    def _floor_of(self, sess: UserSession) -> Floor | None:
        return None

    def is_held(self, sess: UserSession) -> bool:
        """Full-duplex mode: neither speaker's mic is ever placed on hold."""
        return False

    async def _floor_filter(self, speaker: UserSession, event: dict) -> bool:
        return True

    async def _close_translator(self, sess: UserSession) -> None:
        ai_limiter.release_session(sess.session_id)
        if sess.translator:
            await sess.translator.close()
            sess.translator = None

    async def _start_translator(
        self,
        speaker: UserSession,
        recipient: UserSession,
        target_lang: str,
        provider: str,
        api_key: str,
    ) -> None:
        await self._close_translator(speaker)

        if provider == "gemini" and (not api_key or api_key == "your_api_key_here"):
            await self._send_json(
                speaker.websocket,
                {"type": "error", "message": "GEMINI_API_KEY is not configured in .env"},
            )
            return

        sess_dec = ai_limiter.acquire_session(speaker.session_id, speaker.username)
        if not sess_dec.allowed:
            if ai_limiter.should_notify(speaker.username):
                await self._send_json(speaker.websocket, {"type": "error", "message": sess_dec.reason})
            return

        async def on_audio(pcm_bytes: bytes) -> None:
            floor = self._floor_of(speaker)
            if floor is not None and recipient is not speaker:
                now = time.monotonic()
                floor.busy_until = max(now, floor.busy_until) + len(pcm_bytes) / 48000.0  # 24 kHz, 16-bit
                floor.last_activity = now
            await self._send_bytes(recipient.websocket, pcm_bytes)

        async def on_event(event: dict) -> None:
            """One phrase-stage event, delivered to both sides from their own perspective."""
            if not await self._floor_filter(speaker, event):
                return
            if (
                recipient is not speaker
                and event.get("stage") == ev.LISTENING
                and recipient.translator is not None
                and hasattr(recipient.translator, "flush_turn")
            ):
                await recipient.translator.flush_turn(min_idle_seconds=0.45)
            payload = {"type": "turn", "name": speaker.display_name, **event}
            await self._send_json(speaker.websocket, {**payload, "who": "self"})
            if recipient is not speaker:
                await self._send_json(recipient.websocket, {**payload, "who": "remote"})

        async def on_interrupted() -> None:
            await self._send_json(recipient.websocket, {"type": "interrupted"})

        async def on_error(msg: str) -> None:
            await self._send_json(speaker.websocket, {"type": "error", "message": msg})

        async def on_status(state: str, detail: str = "") -> None:
            payload = {
                "type": "translator_status",
                "state": state,
                "detail": detail,
                "provider": provider,
            }
            await self._send_json(speaker.websocket, {**payload, "who": "self"})
            if recipient is not speaker:
                await self._send_json(recipient.websocket, {**payload, "who": "remote"})

        translator_ref: list[TranslationSession | FreeTranslationSession | None] = [None]

        async def on_fatal(reason: str) -> bool:
            if speaker.translator is not translator_ref[0]:
                return False
            if provider == "gemini" and self._has_backup_translator():
                logger.warning(
                    "Gemini translator failed for %s (%s); failing over to free pipeline",
                    speaker.username,
                    reason,
                )
                await on_status("reconnecting", "Switching to backup translator...")
                await self._start_translator(speaker, recipient, target_lang, "free", "")
                return True
            await on_status("error", reason)
            await on_error(reason)
            return False

        if provider == "free":
            translator: TranslationSession | FreeTranslationSession = FreeTranslationSession(
                target_language_code=target_lang,
                on_audio=on_audio,
                on_event=on_event,
                on_interrupted=on_interrupted,
                on_error=on_error,
                on_status=on_status,
                source_language_code=speaker.speak_lang,
                smart_cleanup=speaker.smart_cleanup,
                username=speaker.username,
                limiter=ai_limiter,
                voice_name=speaker.voice_name,
            )
        else:
            translator = TranslationSession(
                api_key=api_key,
                target_language_code=target_lang,
                on_audio=on_audio,
                on_event=on_event,
                on_interrupted=on_interrupted,
                on_error=on_error,
                on_status=on_status,
                on_fatal=on_fatal,
                username=speaker.username,
                limiter=ai_limiter,
                voice_name=speaker.voice_name,
                source_language_code=speaker.speak_lang,
            )
        logger.info(
            "Starting %s translator for %s (speak=%s target=%s voice=%s)",
            provider,
            speaker.username,
            speaker.speak_lang,
            target_lang,
            speaker.voice_name,
        )
        translator_ref[0] = translator
        speaker.translator = translator
        translator.start()

    @staticmethod
    async def _send_json(ws: WebSocket, payload: dict) -> None:
        try:
            await ws.send_text(json.dumps(payload))
        except Exception:
            pass

    @staticmethod
    async def _send_bytes(ws: WebSocket, data: bytes) -> None:
        try:
            await ws.send_bytes(data)
        except Exception:
            pass


coordinator = CallCoordinator()


@app.get("/")
@app.head("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/favicon.ico")
async def favicon() -> FileResponse:
    return FileResponse(STATIC_DIR / "icon.svg", media_type="image/svg+xml")


@app.api_route("/healthz", methods=["GET", "HEAD"])
async def healthz() -> dict:
    return {"status": "ok"}


@app.get("/api/languages")
async def get_languages() -> dict:
    return {"languages": SUPPORTED_LANGUAGES, "voices": VOICE_PRESETS, "default_voice": DEFAULT_VOICE}


@app.get("/api/voices")
async def get_voices() -> dict:
    return {"voices": VOICE_PRESETS, "default_voice": DEFAULT_VOICE}


_UI_I18N_CACHE: dict[str, dict[str, str]] = {}
_UI_PLACEHOLDER_RE = re.compile(r"\{[a-zA-Z0-9_]+\}")


class UiTranslateRequest(BaseModel):
    lang: str
    strings: dict[str, str]


@app.post("/api/ui-i18n")
async def translate_ui_strings(req: UiTranslateRequest) -> dict:
    """Batch-translates UI labels for languages outside the pre-bundled client dictionaries."""
    import httpx

    code = (req.lang or "").strip()
    if not code or code == "en" or code not in LANGUAGE_CODES:
        return {"lang": code, "strings": req.strings}
    cached = _UI_I18N_CACHE.get(code)
    if cached and all(k in cached for k in req.strings):
        return {"lang": code, "strings": {k: cached[k] for k in req.strings}}

    keys = list(req.strings.keys())[:220]
    vals = [str(req.strings[k])[:300] for k in keys]
    if not keys:
        return {"lang": code, "strings": {}}

    tl = {"zh": "zh-CN", "he": "iw", "fil": "tl"}.get(code, code)
    translated_vals: list[str] = []
    batch_size = 30
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=4.0)) as client:
            for start in range(0, len(vals), batch_size):
                chunk = vals[start : start + batch_size]
                joined = "\n".join(f"[{i}] {v}" for i, v in enumerate(chunk))
                resp = await client.get(
                    "https://translate.googleapis.com/translate_a/single",
                    params={"client": "gtx", "sl": "en", "tl": tl, "dt": "t", "q": joined},
                )
                if resp.status_code != 200:
                    raise HTTPException(502, "UI translation service unavailable.")
                text = "".join(seg[0] for seg in resp.json()[0] if seg and seg[0])
                lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
                parsed: dict[int, str] = {}
                for ln in lines:
                    m = re.match(r"^\[(\d+)\]\s*(.+)$", ln)
                    if m:
                        parsed[int(m.group(1))] = m.group(2).strip()
                for i, orig in enumerate(chunk):
                    cand = parsed.get(i, orig)
                    orig_ph = set(_UI_PLACEHOLDER_RE.findall(orig))
                    if orig_ph and orig_ph != set(_UI_PLACEHOLDER_RE.findall(cand)):
                        cand = orig
                    translated_vals.append(cand)
    except HTTPException:
        raise
    except Exception:
        return {"lang": code, "strings": req.strings}

    out = dict(zip(keys, translated_vals))
    if len(_UI_I18N_CACHE) >= 32:
        _UI_I18N_CACHE.pop(next(iter(_UI_I18N_CACHE)), None)
    _UI_I18N_CACHE[code] = out
    return {"lang": code, "strings": out}


async def _synthesize_voice_preview(voice_id: str) -> tuple[bytes, str]:
    cached = _voice_preview_cache.get(voice_id)
    if cached:
        return cached

    sample_text = (
        "Hi there! When you speak in your language, VoiceBridge translates your speech live in this voice."
        if voice_id != "auto"
        else "Adaptive mode matches your voice tone dynamically during live calls."
    )
    tts_voice = DEFAULT_VOICE if voice_id == "auto" else voice_id
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    audio_bytes = b""
    media_type = "audio/wav"

    if gemini_key and gemini_key != "your_api_key_here":
        def _run_gemini_tts() -> bytes:
            import base64
            from google import genai

            client = genai.Client(api_key=gemini_key, http_options={"api_version": "v1beta"})
            inter = client.interactions.create(
                model=os.getenv("GEMINI_PREVIEW_TTS_MODEL", "gemini-3.8-flash-tts"),
                input=[
                    {
                        "type": "user_input",
                        "content": [
                            {
                                "type": "text",
                                "text": sample_text,
                                "annotations": [{"type": "speech_metadata", "style": "natural, clear conversational tone"}],
                            }
                        ],
                    }
                ],
                response_format={"type": "audio"},
                generation_config={"speech_config": [{"voice": tts_voice}]},
            )
            out_audio = getattr(inter, "output_audio", None)
            raw_b64 = getattr(out_audio, "data", "") if out_audio else ""
            return base64.b64decode(raw_b64) if raw_b64 else b""

        try:
            audio_bytes = await asyncio.to_thread(_run_gemini_tts)
        except Exception as exc:
            logger.warning("Gemini voice preview failed for %s (%s); using Edge TTS fallback.", tts_voice, exc)

    if not audio_bytes:
        import edge_tts

import utils.transport
import utils.session
        edge_voice = resolve_edge_tts_voice("en", tts_voice)
        communicate = edge_tts.Communicate(sample_text, edge_voice, rate="+4%")
        chunks: list[bytes] = []
        async for item in communicate.stream():
            if item["type"] == "audio":
                chunks.append(item["data"])
        audio_bytes = b"".join(chunks)
        media_type = "audio/mpeg"

    if audio_bytes:
        if len(_voice_preview_cache) >= 24:
            _voice_preview_cache.pop(next(iter(_voice_preview_cache)), None)
        _voice_preview_cache[voice_id] = (audio_bytes, media_type)
    return audio_bytes, media_type


@app.get("/api/voice-preview")
async def voice_preview(voice: str = DEFAULT_VOICE, me: str = Depends(current_user)) -> Response:
    if preview_limiter.blocked(me):
        raise HTTPException(429, "Too many voice preview requests. Wait a moment.")
    voice_id = normalize_voice_name(voice)
    if voice_id not in _voice_preview_cache:
        preview_limiter.hit(me)
    audio_bytes, media_type = await _synthesize_voice_preview(voice_id)
    if not audio_bytes:
        raise HTTPException(502, "Could not generate voice preview.")
    return Response(
        content=audio_bytes,
        media_type=media_type,
        headers={"Cache-Control": "public, max-age=86400"},
    )


@app.post("/api/register")
def register(req: RegisterRequest, request: Request) -> dict:
    ip = _client_ip(request)
    if register_limiter.blocked(ip):
        raise HTTPException(429, "Too many sign-ups from this network. Try again later.")
    uname = req.username.strip().lower().lstrip("@")
    if not USERNAME_RE.match(uname):
        raise HTTPException(400, "Username must be 2-24 characters (letters, numbers, _, ., -).")
    if len(req.pin.strip()) < 8:
        raise HTTPException(400, "Password must be at least 8 characters.")
    speak = req.speak_lang if (req.speak_lang == "auto" or req.speak_lang in LANGUAGE_CODES) else "en"
    listen = req.listen_lang if req.listen_lang in LANGUAGE_CODES else "en"
    voice = normalize_voice_name(req.voice_name)
    register_limiter.hit(ip)
    user = db.create_user(uname, uname, req.pin.strip(), speak, listen, voice_name=voice)
    if not user:
        raise HTTPException(409, f"Username '@{uname}' is already taken.")
    return {"user": user, "token": auth.issue_token(user["username"])}


@app.post("/api/login")
def login(req: LoginRequest, request: Request) -> dict:
    uname = req.username.strip().lower().lstrip("@")
    key = f"{_client_ip(request)}|{uname}"
    if login_limiter.blocked(key):
        raise HTTPException(429, "Too many failed attempts. Wait a few minutes and try again.")
    user = db.authenticate_user(uname, req.pin.strip())
    if not user:
        login_limiter.hit(key)
        raise HTTPException(401, "Invalid username or password.")
    login_limiter.reset(key)
    return {"user": user, "token": auth.issue_token(user["username"])}


@app.get("/api/contacts")
async def get_contacts(me: str = Depends(current_user)) -> dict:
    return {"contacts": await asyncio.to_thread(coordinator.build_contacts_payload, me)}


@app.post("/api/contacts")
async def add_contact(req: AddContactRequest, me: str = Depends(current_user)) -> dict:
    err = db.add_contact(me, req.contact_username)
    if err:
        raise HTTPException(400, err)
    await coordinator.broadcast_contacts()
    return {"contacts": coordinator.build_contacts_payload(me)}


@app.get("/api/users/search")
async def search_users(q: str = "", me: str = Depends(current_user)) -> dict:
    return {"users": db.search_users(me, q)}


@app.get("/api/contact-requests")
async def get_contact_requests(me: str = Depends(current_user)) -> dict:
    return {
        "incoming": db.get_incoming_requests(me),
        "outgoing": db.get_outgoing_requests(me),
    }


@app.post("/api/contact-requests")
async def create_contact_request(req: ContactRequestCreate, me: str = Depends(current_user)) -> dict:
    target_u, err = db.send_contact_request(me, req.identifier)
    if err:
        raise HTTPException(400, err)
    if target_u:
        await coordinator.send_requests_to(target_u)
        await coordinator.send_requests_to(me)
    await coordinator.broadcast_contacts()
    return {"ok": True, "target": target_u}


@app.post("/api/contact-requests/{request_id}/respond")
async def respond_contact_request(
    request_id: int, req: ContactRequestRespond, me: str = Depends(current_user)
) -> dict:
    sender_u = db.respond_contact_request(request_id, me, req.accept)
    if not sender_u:
        raise HTTPException(404, "Contact request not found.")
    await coordinator.send_requests_to(me)
    await coordinator.send_requests_to(sender_u)
    if req.accept:
        await coordinator.broadcast_contacts()
    return {"ok": True, "accepted": req.accept}


@app.delete("/api/contact-requests/{request_id}")
async def cancel_contact_request(request_id: int, me: str = Depends(current_user)) -> dict:
    target_u = db.cancel_contact_request(request_id, me)
    if not target_u:
        raise HTTPException(404, "Contact request not found.")
    await coordinator.send_requests_to(me)
    await coordinator.send_requests_to(target_u)
    return {"ok": True}


@app.get("/api/profile")
async def get_profile(me: str = Depends(current_user)) -> dict:
    user = await asyncio.to_thread(db.get_user, me)
    if not user:
        raise HTTPException(404, "User not found.")
    return {"user": user}


@app.patch("/api/profile")
async def update_profile(req: UpdateProfileRequest, me: str = Depends(current_user)) -> dict:
    raw_new = (req.username if req.username is not None else (req.display_name or "")).strip().lower().lstrip("@")
    if not USERNAME_RE.match(raw_new):
        raise HTTPException(400, "Username must be 2-24 characters (letters, numbers, _, ., -).")

    sess = coordinator.online.get(me)
    if sess and (sess.active_call_id or sess.pending_call_id or sess.solo_target_lang):
        raise HTTPException(409, "End your active call or solo test before changing your username.")

    user, err, status_code = db.change_username(me, raw_new)
    if err or not user:
        raise HTTPException(status_code, err or "Could not update username.")

    new_u = user["username"]
    coordinator.rename_online_user(me, new_u)
    ai_limiter.rename_user(me, new_u)
    token = auth.issue_token(new_u)
    await coordinator.send_requests_to(new_u)
    await coordinator.broadcast_contacts()
    return {"user": user, "token": token}


@app.get("/api/calls")
async def get_calls(me: str = Depends(current_user)) -> dict:
    return {"calls": await asyncio.to_thread(db.get_call_logs, me)}


@app.get("/api/ai-limits")
async def get_ai_limits(me: str = Depends(current_user)) -> dict:
    return await asyncio.to_thread(ai_limiter.get_status, me)


async def _authenticate_socket(websocket: WebSocket) -> dict | None:
    """First frame must be {"type": "auth", "token": ...}. Returns the user row or None."""
    try:
        raw = await asyncio.wait_for(websocket.receive_text(), timeout=10)
        data = json.loads(raw)
    except Exception:
        return None
    if not isinstance(data, dict) or data.get("type") != "auth":
        return None
    username = auth.verify_token(str(data.get("token", "")))
    return (await _run_db(db.get_user, username)) if username else None


@app.websocket("/ws")
async def user_websocket(websocket: WebSocket) -> None:
    await websocket.accept()
    user = await _authenticate_socket(websocket)
    if not user:
        await websocket.send_text(json.dumps({"type": "auth_failed"}))
        await websocket.close(code=1008)
        return

    session = UserSession(
        username=user["username"],
        display_name=user["display_name"],
        websocket=websocket,
        speak_lang=user["speak_lang"],
        listen_lang=user["listen_lang"],
        voice_name=user.get("voice_name", DEFAULT_VOICE),
    )
    await websocket.send_text(json.dumps({"type": "auth_ok"}))
    await coordinator.connect_user(session)

    async def _server_keepalive() -> None:
        while True:
            await asyncio.sleep(WS_SERVER_KEEPALIVE_SECONDS)
            try:
                await websocket.send_text(json.dumps({"type": "ping", "ts": int(time.time() * 1000)}))
            except Exception:
                return

    keepalive_task = asyncio.create_task(_server_keepalive())
    try:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                break

            if message.get("bytes") is not None:
                chunk = message["bytes"]
                if not session.audio_limiter.allow(len(chunk)):
                    continue
                if not session.is_muted and session.translator:
                    if coordinator.is_held(session):
                        chunk = bytes(len(chunk))  # silence keeps the translator's timing intact
                    await session.translator.send_audio(chunk)
            elif message.get("text") is not None:
                try:
                    data = json.loads(message["text"])
                except json.JSONDecodeError:
                    continue
                if not isinstance(data, dict):
                    continue

                msg_type = data.get("type")
                if msg_type == "ping":
                    await coordinator._send_json(
                        session.websocket, {"type": "pong", "ts": data.get("ts")}
                    )
                    continue

                ctrl_dec = ai_limiter.allow_ws_control(session.username)
                if not ctrl_dec.allowed:
                    if ai_limiter.should_notify(session.username):
                        await coordinator._send_json(
                            session.websocket, {"type": "error", "message": ctrl_dec.reason}
                        )
                    continue
                if msg_type == "call":
                    await coordinator.start_call(session.username, str(data.get("target", "")))
                elif msg_type == "accept_call":
                    await coordinator.accept_call(session.username, str(data.get("call_id", "")))
                elif msg_type == "decline_call":
                    await coordinator.cancel_or_decline(session.username, str(data.get("call_id", "")), reason="declined")
                elif msg_type == "cancel_call":
                    await coordinator.cancel_or_decline(session.username, str(data.get("call_id", "")), reason="missed")
                elif msg_type == "end_call":
                    if session.active_call_id:
                        await coordinator.end_call(session.username, session.active_call_id)
                elif msg_type == "start_solo":
                    await coordinator.start_solo(session.username, str(data.get("target_lang", "zh")))
                elif msg_type == "stop_solo":
                    await coordinator.stop_solo(session.username)
                elif msg_type == "mute_self":
                    session.is_muted = bool(data.get("muted", False))
                elif msg_type == "config":
                    new_speak = data.get("speak_lang", session.speak_lang)
                    new_listen = data.get("listen_lang", session.listen_lang)
                    new_cleanup = data.get("smart_cleanup", session.smart_cleanup)
                    has_voice = "voice_name" in data and data.get("voice_name") is not None
                    new_voice = normalize_voice_name(str(data.get("voice_name"))) if has_voice else session.voice_name
                    changed = False
                    if (new_speak == "auto" or new_speak in LANGUAGE_CODES) and new_speak != session.speak_lang:
                        session.speak_lang = new_speak
                        changed = True
                    if new_listen in LANGUAGE_CODES and new_listen != session.listen_lang:
                        session.listen_lang = new_listen
                        changed = True
                    if isinstance(new_cleanup, bool) and new_cleanup != session.smart_cleanup:
                        session.smart_cleanup = new_cleanup
                        changed = True
                    if new_voice != session.voice_name:
                        session.voice_name = new_voice
                        changed = True
                    if changed:
                        await coordinator.reconfigure_user(session)
    except WebSocketDisconnect:
        pass
    finally:
        keepalive_task.cancel()
        await coordinator.disconnect_user(session)
