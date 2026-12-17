"""AI rate limiting, quota enforcement, flood protection, and provider 429 circuit breakers."""

import asyncio
import math
import os
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timezone

from app import db


def _env_int(name: str, default: int) -> int:
    try:
        raw = os.getenv(name, "").strip()
        return int(raw) if raw != "" else default
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    try:
        raw = os.getenv(name, "").strip()
        return float(raw) if raw != "" else default
    except ValueError:
        return default


def _utc_day() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def parse_retry_after(header_value: str | None) -> float | None:
    """Parses HTTP Retry-After header (seconds) if numeric."""
    if not header_value:
        return None
    try:
        secs = float(header_value.strip())
        return secs if secs > 0 else None
    except ValueError:
        return None


@dataclass(frozen=True)
class LimitConfig:
    user_rpm: int = 90
    user_rph: int = 600
    user_rpd: int = 1200
    user_daily_audio_seconds: float = 3600.0
    global_rpm: int = 240
    global_rpd: int = 5000
    max_concurrent_sessions: int = 20
    user_max_concurrent_sessions: int = 1
    min_turn_interval_ms: int = 150
    provider_cooldown_seconds: float = 45.0
    ws_control_rpm: int = 60
    max_audio_bytes_per_sec: int = 64000
    max_audio_burst_bytes: int = 96000
    max_audio_frame_bytes: int = 65536

    @classmethod
    def from_env(cls) -> "LimitConfig":
        return cls(
            user_rpm=_env_int("AI_USER_RPM", 90),
            user_rph=_env_int("AI_USER_RPH", 600),
            user_rpd=_env_int("AI_USER_RPD", 1200),
            user_daily_audio_seconds=_env_float("AI_USER_DAILY_AUDIO_SECONDS", 3600.0),
            global_rpm=_env_int("AI_GLOBAL_RPM", 240),
            global_rpd=_env_int("AI_GLOBAL_RPD", 5000),
            max_concurrent_sessions=_env_int("AI_MAX_CONCURRENT_SESSIONS", 20),
            user_max_concurrent_sessions=_env_int("AI_USER_MAX_CONCURRENT_SESSIONS", 1),
            min_turn_interval_ms=_env_int("AI_MIN_TURN_INTERVAL_MS", 150),
            provider_cooldown_seconds=_env_float("AI_PROVIDER_COOLDOWN_SECONDS", 45.0),
            ws_control_rpm=_env_int("AI_MAX_WS_CONTROL_RPM", 60),
            max_audio_bytes_per_sec=_env_int("AI_MAX_AUDIO_BYTES_PER_SEC", 64000),
            max_audio_burst_bytes=_env_int("AI_MAX_AUDIO_BURST_BYTES", 96000),
            max_audio_frame_bytes=_env_int("AI_MAX_AUDIO_FRAME_BYTES", 65536),
        )


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    scope: str = ""
    reason: str = ""
    retry_after: float = 0.0


class SlidingWindow:
    """Thread-safe sliding window counter without premature slot consumption."""

    def __init__(self, window_seconds: float) -> None:
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str, now: float) -> deque[float]:
        q = self._hits.get(key)
        if not q:
            return deque()
        while q and now - q[0] >= self.window:
            q.popleft()
        if not q:
            self._hits.pop(key, None)
            return deque()
        return q

    def count(self, key: str, now: float | None = None) -> int:
        ts = time.monotonic() if now is None else now
        return len(self._prune(key, ts))

    def check(self, key: str, limit: int, now: float | None = None) -> tuple[bool, float]:
        if limit <= 0:
            return True, 0.0
        ts = time.monotonic() if now is None else now
        q = self._prune(key, ts)
        if len(q) >= limit:
            retry_after = max(0.1, self.window - (ts - q[0]))
            return False, retry_after
        return True, 0.0

    def record(self, key: str, now: float | None = None) -> None:
        ts = time.monotonic() if now is None else now
        q = self._hits[key]
        while q and ts - q[0] >= self.window:
            q.popleft()
        q.append(ts)

    def rename_key(self, old_key: str, new_key: str) -> None:
        if old_key == new_key:
            return
        old_q = self._hits.pop(old_key, None)
        if old_q:
            merged = sorted(list(self._hits.get(new_key, ())) + list(old_q))
            self._hits[new_key] = deque(merged)


class AudioBandwidthLimiter:
    """Token-bucket limiter for incoming binary audio frames on a single connection."""

    def __init__(self, rate_bytes_per_sec: int, burst_bytes: int, max_frame_bytes: int) -> None:
        self.rate = max(0, rate_bytes_per_sec)
        self.burst = max(0, burst_bytes)
        self.max_frame = max(0, max_frame_bytes)
        self._tokens = float(burst_bytes)
        self._last = time.monotonic()

    def allow(self, nbytes: int) -> bool:
        if nbytes <= 0:
            return False
        if self.max_frame > 0 and nbytes > self.max_frame:
            return False
        if self.rate <= 0:
            return True
        now = time.monotonic()
        elapsed = max(0.0, now - self._last)
        self._last = now
        self._tokens = min(float(self.burst), self._tokens + elapsed * self.rate)
        if self._tokens >= nbytes:
            self._tokens -= nbytes
            return True
        return False


class ProviderCircuitBreaker:
    """Tracks temporary cooldowns after upstream 429 rate-limit responses."""

    def __init__(self, default_cooldown: float = 45.0) -> None:
        self.default_cooldown = default_cooldown
        self._until: dict[str, float] = {}
        self._lock = threading.Lock()

    def is_available(self, provider: str) -> bool:
        return self.cooldown_remaining(provider) <= 0.0

    def cooldown_remaining(self, provider: str) -> float:
        with self._lock:
            until = self._until.get(provider, 0.0)
            rem = until - time.monotonic()
            if rem <= 0:
                self._until.pop(provider, None)
                return 0.0
            return rem

    def mark_rate_limited(self, provider: str, retry_after: float | None = None) -> float:
        wait = max(self.default_cooldown, retry_after or 0.0)
        wait = min(300.0, max(5.0, wait))
        with self._lock:
            new_until = time.monotonic() + wait
            if new_until > self._until.get(provider, 0.0):
                self._until[provider] = new_until
        return wait

    def clear(self, provider: str | None = None) -> None:
        with self._lock:
            if provider is None:
                self._until.clear()
            else:
                self._until.pop(provider, None)

    def snapshot(self) -> dict[str, int]:
        now = time.monotonic()
        with self._lock:
            out: dict[str, int] = {}
            for name, until in list(self._until.items()):
                rem = until - now
                if rem > 0:
                    out[name] = math.ceil(rem)
                else:
                    self._until.pop(name, None)
            return out


class AILimiter:
    """Unified AI rate limiter, quota manager, session cap, and upstream circuit breaker."""

    def __init__(self, config: LimitConfig | None = None) -> None:
        self.config = config or LimitConfig.from_env()
        self._lock = threading.Lock()
        self._async_lock: asyncio.Lock | None = None

        self._user_rpm = SlidingWindow(60.0)
        self._user_rph = SlidingWindow(3600.0)
        self._global_rpm = SlidingWindow(60.0)
        self._ws_control = SlidingWindow(60.0)

        self._last_turn_ts: dict[str, float] = {}
        self._last_notify_ts: dict[str, float] = {}
        self._active_sessions: dict[str, str] = {}  # session_id -> username
        self.circuit = ProviderCircuitBreaker(self.config.provider_cooldown_seconds)

    def _get_async_lock(self) -> asyncio.Lock:
        if self._async_lock is None:
            self._async_lock = asyncio.Lock()
        return self._async_lock

    def reload_from_env(self) -> None:
        self.config = LimitConfig.from_env()
        self.circuit.default_cooldown = self.config.provider_cooldown_seconds

    def new_audio_limiter(self) -> AudioBandwidthLimiter:
        c = self.config
        return AudioBandwidthLimiter(
            rate_bytes_per_sec=c.max_audio_bytes_per_sec,
            burst_bytes=c.max_audio_burst_bytes,
            max_frame_bytes=c.max_audio_frame_bytes,
        )

    def allow_ws_control(self, username: str) -> RateLimitDecision:
        uname = username.strip().lower()
        with self._lock:
            ok, wait = self._ws_control.check(uname, self.config.ws_control_rpm)
            if not ok:
                return RateLimitDecision(
                    allowed=False,
                    scope="ws_control",
                    reason=f"Too many control actions. Wait {math.ceil(wait)}s.",
                    retry_after=wait,
                )
            self._ws_control.record(uname)
            return RateLimitDecision(allowed=True)

    def can_start_session(self, username: str) -> RateLimitDecision:
        uname = username.strip().lower()
        c = self.config
        with self._lock:
            if c.max_concurrent_sessions > 0 and len(self._active_sessions) >= c.max_concurrent_sessions:
                return RateLimitDecision(
                    allowed=False,
                    scope="global_sessions",
                    reason="Server AI capacity is currently full. Try again shortly.",
                    retry_after=10.0,
                )
            if c.user_max_concurrent_sessions > 0:
                user_count = sum(1 for u in self._active_sessions.values() if u == uname)
                if user_count >= c.user_max_concurrent_sessions:
                    return RateLimitDecision(
                        allowed=False,
                        scope="user_sessions",
                        reason="You already have an active AI translation session running.",
                        retry_after=5.0,
                    )

        usage = db.get_ai_usage(_utc_day(), uname)
        if c.user_rpd > 0 and usage["turns"] >= c.user_rpd:
            return RateLimitDecision(
                allowed=False,
                scope="user_rpd",
                reason=f"Daily AI turn limit reached ({c.user_rpd} per day).",
                retry_after=60.0,
            )
        if c.user_daily_audio_seconds > 0 and usage["audio_seconds"] >= c.user_daily_audio_seconds:
            mins = max(1, int(round(c.user_daily_audio_seconds / 60)))
            return RateLimitDecision(
                allowed=False,
                scope="user_audio_daily",
                reason=f"Daily AI audio limit reached ({mins} min per day).",
                retry_after=60.0,
            )
        if c.global_rpd > 0 and usage["global_turns"] >= c.global_rpd:
            return RateLimitDecision(
                allowed=False,
                scope="global_rpd",
                reason="Server daily AI limit reached. Try again tomorrow.",
                retry_after=60.0,
            )
        return RateLimitDecision(allowed=True)

    def acquire_session(self, session_id: str, username: str) -> RateLimitDecision:
        uname = username.strip().lower()
        decision = self.can_start_session(uname)
        if not decision.allowed:
            return decision
        with self._lock:
            c = self.config
            if c.max_concurrent_sessions > 0 and len(self._active_sessions) >= c.max_concurrent_sessions:
                return RateLimitDecision(
                    allowed=False,
                    scope="global_sessions",
                    reason="Server AI capacity is currently full. Try again shortly.",
                    retry_after=10.0,
                )
            if c.user_max_concurrent_sessions > 0:
                user_count = sum(1 for sid, u in self._active_sessions.items() if u == uname and sid != session_id)
                if user_count >= c.user_max_concurrent_sessions:
                    return RateLimitDecision(
                        allowed=False,
                        scope="user_sessions",
                        reason="You already have an active AI translation session running.",
                        retry_after=5.0,
                    )
            self._active_sessions[session_id] = uname
        return RateLimitDecision(allowed=True)

    def release_session(self, session_id: str) -> None:
        with self._lock:
            self._active_sessions.pop(session_id, None)

    def rename_user(self, old_username: str, new_username: str) -> None:
        old_u = old_username.strip().lower()
        new_u = new_username.strip().lower()
        if not old_u or not new_u or old_u == new_u:
            return
        with self._lock:
            self._user_rpm.rename_key(old_u, new_u)
            self._user_rph.rename_key(old_u, new_u)
            self._ws_control.rename_key(old_u, new_u)
            if old_u in self._last_turn_ts:
                self._last_turn_ts[new_u] = max(
                    self._last_turn_ts.get(new_u, 0.0),
                    self._last_turn_ts.pop(old_u),
                )
            if old_u in self._last_notify_ts:
                self._last_notify_ts[new_u] = max(
                    self._last_notify_ts.get(new_u, 0.0),
                    self._last_notify_ts.pop(old_u),
                )
            for sid, owner in list(self._active_sessions.items()):
                if owner == old_u:
                    self._active_sessions[sid] = new_u

    def _check_memory_windows(self, uname: str, now: float) -> RateLimitDecision:
        c = self.config
        if c.min_turn_interval_ms > 0:
            last = self._last_turn_ts.get(uname, 0.0)
            elapsed_ms = (now - last) * 1000.0
            if last > 0 and elapsed_ms < c.min_turn_interval_ms:
                wait = (c.min_turn_interval_ms - elapsed_ms) / 1000.0
                return RateLimitDecision(
                    allowed=False,
                    scope="min_interval",
                    reason="Speaking too rapidly; brief pause required.",
                    retry_after=max(0.1, wait),
                )

        ok_rpm, wait_rpm = self._user_rpm.check(uname, c.user_rpm, now)
        if not ok_rpm:
            return RateLimitDecision(
                allowed=False,
                scope="user_rpm",
                reason=f"AI rate limit reached ({c.user_rpm}/min). Wait {math.ceil(wait_rpm)}s.",
                retry_after=wait_rpm,
            )

        ok_rph, wait_rph = self._user_rph.check(uname, c.user_rph, now)
        if not ok_rph:
            mins = max(1, math.ceil(wait_rph / 60))
            return RateLimitDecision(
                allowed=False,
                scope="user_rph",
                reason=f"Hourly AI limit reached ({c.user_rph}/hr). Wait ~{mins}m.",
                retry_after=wait_rph,
            )

        ok_glob, wait_glob = self._global_rpm.check("_global_", c.global_rpm, now)
        if not ok_glob:
            return RateLimitDecision(
                allowed=False,
                scope="global_rpm",
                reason=f"Server AI is busy ({c.global_rpm}/min). Wait {math.ceil(wait_glob)}s.",
                retry_after=wait_glob,
            )

        return RateLimitDecision(allowed=True)

    def _commit_memory_windows(self, uname: str, now: float) -> None:
        self._user_rpm.record(uname, now)
        self._user_rph.record(uname, now)
        self._global_rpm.record("_global_", now)
        self._last_turn_ts[uname] = now

    def acquire_turn_sync(self, username: str, audio_seconds: float = 0.0) -> RateLimitDecision:
        """Synchronously checks and consumes one AI translation turn across all rate windows & daily DB."""
        uname = username.strip().lower()
        c = self.config
        with self._lock:
            now = time.monotonic()
            mem_res = self._check_memory_windows(uname, now)
            if not mem_res.allowed:
                return mem_res

            ok_db, db_reason = db.check_and_increment_ai_usage(
                day=_utc_day(),
                username=uname,
                user_rpd=c.user_rpd,
                user_audio_limit=c.user_daily_audio_seconds,
                global_rpd=c.global_rpd,
                add_turns=1,
                add_audio_seconds=max(0.0, audio_seconds),
            )
            if not ok_db:
                return RateLimitDecision(
                    allowed=False,
                    scope="daily_quota",
                    reason=db_reason or "Daily AI quota reached.",
                    retry_after=60.0,
                )

            self._commit_memory_windows(uname, now)
            return RateLimitDecision(allowed=True)

    async def acquire_turn(self, username: str, audio_seconds: float = 0.0) -> RateLimitDecision:
        """Async-safe check & consume for one AI translation turn (runs DB check off the event loop)."""
        uname = username.strip().lower()
        c = self.config
        async with self._get_async_lock():
            with self._lock:
                now = time.monotonic()
                mem_res = self._check_memory_windows(uname, now)
                if not mem_res.allowed:
                    return mem_res

            ok_db, db_reason = await asyncio.to_thread(
                db.check_and_increment_ai_usage,
                _utc_day(),
                uname,
                c.user_rpd,
                c.user_daily_audio_seconds,
                c.global_rpd,
                1,
                max(0.0, audio_seconds),
            )
            if not ok_db:
                return RateLimitDecision(
                    allowed=False,
                    scope="daily_quota",
                    reason=db_reason or "Daily AI quota reached.",
                    retry_after=60.0,
                )

            with self._lock:
                self._commit_memory_windows(uname, time.monotonic())
            return RateLimitDecision(allowed=True)

    async def record_streamed_audio(self, username: str, audio_seconds: float) -> RateLimitDecision:
        """Meters continuous live audio (e.g. Gemini Live / Deepgram) against daily audio quota."""
        if audio_seconds <= 0:
            return RateLimitDecision(allowed=True)
        uname = username.strip().lower()
        c = self.config
        ok_db, db_reason = await asyncio.to_thread(
            db.check_and_increment_ai_usage,
            _utc_day(),
            uname,
            c.user_rpd,
            c.user_daily_audio_seconds,
            c.global_rpd,
            0,
            audio_seconds,
        )
        if not ok_db:
            return RateLimitDecision(
                allowed=False,
                scope="user_audio_daily",
                reason=db_reason or "Daily AI audio quota reached.",
                retry_after=60.0,
            )
        return RateLimitDecision(allowed=True)

    def should_notify(self, username: str, cooldown: float = 5.0) -> bool:
        """True at most once per `cooldown` seconds per user to avoid toast floods."""
        uname = username.strip().lower()
        now = time.monotonic()
        with self._lock:
            last = self._last_notify_ts.get(uname, 0.0)
            if now - last < cooldown:
                return False
            self._last_notify_ts[uname] = now
            return True

    def get_status(self, username: str) -> dict:
        uname = username.strip().lower()
        c = self.config
        now = time.monotonic()
        with self._lock:
            rpm_used = self._user_rpm.count(uname, now)
            rph_used = self._user_rph.count(uname, now)
            global_rpm_used = self._global_rpm.count("_global_", now)
            active_user_sessions = sum(1 for u in self._active_sessions.values() if u == uname)
            active_total_sessions = len(self._active_sessions)
        usage = db.get_ai_usage(_utc_day(), uname)
        return {
            "user": {
                "rpm_used": rpm_used,
                "rpm_limit": c.user_rpm,
                "rph_used": rph_used,
                "rph_limit": c.user_rph,
                "rpd_used": usage["turns"],
                "rpd_limit": c.user_rpd,
                "audio_seconds_used": round(usage["audio_seconds"], 1),
                "audio_seconds_limit": c.user_daily_audio_seconds,
                "active_sessions": active_user_sessions,
                "max_sessions": c.user_max_concurrent_sessions,
            },
            "global": {
                "rpm_used": global_rpm_used,
                "rpm_limit": c.global_rpm,
                "rpd_used": usage["global_turns"],
                "rpd_limit": c.global_rpd,
                "active_sessions": active_total_sessions,
                "max_sessions": c.max_concurrent_sessions,
            },
            "provider_cooldowns": self.circuit.snapshot(),
        }


ai_limiter = AILimiter()
