"""Stateless signed session tokens and a small login rate limiter."""

import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from collections import defaultdict, deque
from pathlib import Path

logger = logging.getLogger(__name__)

TOKEN_TTL_SECONDS = 30 * 24 * 3600
SECRET_FILE = Path(__file__).resolve().parent.parent / ".auth_secret"

_secret_cache: bytes | None = None


def _secret() -> bytes:
    """AUTH_SECRET env var, else a secret persisted next to the app (survives restarts)."""
    global _secret_cache
    if _secret_cache:
        return _secret_cache

    env = os.getenv("AUTH_SECRET", "").strip()
    if env:
        _secret_cache = env.encode()
        return _secret_cache

    try:
        if SECRET_FILE.exists():
            _secret_cache = SECRET_FILE.read_text().strip().encode()
        if not _secret_cache:
            generated = secrets.token_hex(32)
            SECRET_FILE.write_text(generated)
            _secret_cache = generated.encode()
    except OSError:
        logger.warning("Could not persist auth secret; sessions will reset on restart. Set AUTH_SECRET.")
        _secret_cache = secrets.token_hex(32).encode()
    return _secret_cache


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def issue_token(username: str) -> str:
    payload = _b64(json.dumps({"u": username, "exp": int(time.time()) + TOKEN_TTL_SECONDS}).encode())
    sig = _b64(hmac.new(_secret(), payload.encode(), hashlib.sha256).digest())
    return f"{payload}.{sig}"


def verify_token(token: str) -> str | None:
    """Returns the username for a valid, unexpired token, else None."""
    try:
        payload, sig = token.strip().split(".", 1)
        expected = _b64(hmac.new(_secret(), payload.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expected):
            return None
        data = json.loads(_unb64(payload))
        if int(data["exp"]) < time.time():
            return None
        return str(data["u"])
    except Exception:
        return None


class RateLimiter:
    """Sliding-window limiter: at most `limit` hits per `window` seconds per key."""

    def __init__(self, limit: int, window: float) -> None:
        self.limit = limit
        self.window = window
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str, now: float) -> deque[float]:
        hits = self._hits[key]
        while hits and now - hits[0] > self.window:
            hits.popleft()
        if not hits:
            self._hits.pop(key, None)
            return deque()
        return hits

    def blocked(self, key: str) -> bool:
        return len(self._prune(key, time.monotonic())) >= self.limit

    def hit(self, key: str) -> None:
        self._hits[key].append(time.monotonic())

    def reset(self, key: str) -> None:
        self._hits.pop(key, None)
