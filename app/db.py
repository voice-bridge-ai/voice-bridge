"""Database persistence (PostgreSQL via DATABASE_URL, with local SQLite fallback)."""

import hashlib
import math
import os
import queue
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from app.languages import DEFAULT_VOICE, normalize_voice_name

DB_PATH = Path(__file__).resolve().parent.parent / "voice_bridge.db"

_PG_POOL: queue.LifoQueue[Any] = queue.LifoQueue(maxsize=6)
_PG_POOL_URL: str = ""


def _database_url() -> str:
    return os.getenv("DATABASE_URL", "").strip()


def is_postgres() -> bool:
    url = _database_url().lower()
    return url.startswith("postgres://") or url.startswith("postgresql://")


def _drain_pg_pool() -> None:
    while True:
        try:
            conn = _PG_POOL.get_nowait()
        except queue.Empty:
            return
        try:
            conn.close()
        except Exception:
            pass


def _borrow_pg_conn(url: str):
    import psycopg
    from psycopg.rows import dict_row

    global _PG_POOL_URL
    if _PG_POOL_URL != url:
        _drain_pg_pool()
        _PG_POOL_URL = url

    while True:
        try:
            conn = _PG_POOL.get_nowait()
        except queue.Empty:
            break
        try:
            if not conn.closed:
                conn.rollback()
                conn.execute("SELECT 1")
                return conn
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass

    return psycopg.connect(
        url,
        row_factory=dict_row,
        connect_timeout=10,
        prepare_threshold=None,
        keepalives=1,
        keepalives_idle=30,
        keepalives_interval=10,
        keepalives_count=3,
    )


def _return_pg_conn(conn: Any, healthy: bool) -> None:
    if not healthy or getattr(conn, "closed", True):
        try:
            conn.close()
        except Exception:
            pass
        return
    try:
        conn.rollback()
        _PG_POOL.put_nowait(conn)
    except Exception:
        try:
            conn.close()
        except Exception:
            pass


@contextmanager
def _get_conn():
    if is_postgres():
        url = _database_url()
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        conn = _borrow_pg_conn(url)
        healthy = True
        try:
            yield conn, True
            conn.commit()
        except Exception:
            healthy = False
            try:
                conn.rollback()
            except Exception:
                pass
            raise
        finally:
            _return_pg_conn(conn, healthy)
    else:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        try:
            yield conn, False
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def _q(sql: str, pg: bool) -> str:
    return sql.replace("?", "%s") if pg else sql


_SAFE_ID_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
_SECURE_ID_RE = re.compile(r"^[23456789ABCDEFGHJKLMNPQRSTUVWXYZ]{4}(-[23456789ABCDEFGHJKLMNPQRSTUVWXYZ]{4}){3}$")
DEFAULT_USERNAME_COOLDOWN_SECONDS = 7 * 86400


def username_cooldown_seconds() -> int:
    raw = os.getenv("USERNAME_CHANGE_COOLDOWN_SECONDS", "").strip()
    if raw:
        try:
            return max(0, int(raw))
        except ValueError:
            pass
    return DEFAULT_USERNAME_COOLDOWN_SECONDS


def format_wait_duration(seconds: int) -> str:
    secs = max(1, int(seconds))
    days, rem = divmod(secs, 86400)
    hours, rem = divmod(rem, 3600)
    mins, rem = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hours}h" if hours else f"{days}d"
    if hours > 0:
        return f"{hours}h {mins}m" if mins else f"{hours}h"
    if mins > 0:
        return f"{mins}m {rem}s" if rem else f"{mins}m"
    return f"{rem}s"


def _normalize_id_lookup(raw: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", raw.upper())


def _generate_user_code() -> str:
    chars = "".join(secrets.choice(_SAFE_ID_ALPHABET) for _ in range(16))
    return f"{chars[0:4]}-{chars[4:8]}-{chars[8:12]}-{chars[12:16]}"


def _serialize_user(row: Any, now: float | None = None) -> dict[str, Any]:
    ts = time.time() if now is None else now
    created = float(row["created_at"] or 0.0) if "created_at" in row.keys() else 0.0
    changed_raw = row["username_changed_at"] if "username_changed_at" in row.keys() else None
    changed_at = float(changed_raw) if changed_raw is not None else created
    cooldown = username_cooldown_seconds()
    remaining = max(0, math.ceil((changed_at + cooldown) - ts)) if cooldown > 0 else 0
    return {
        "username": row["username"],
        "user_code": row["user_code"],
        "display_name": row["username"],
        "speak_lang": row["speak_lang"],
        "listen_lang": row["listen_lang"],
        "voice_name": normalize_voice_name(row["voice_name"] if "voice_name" in row.keys() else DEFAULT_VOICE),
        "username_changed_at": changed_at,
        "username_cooldown_seconds": cooldown,
        "username_cooldown_remaining": remaining,
        "can_change_username": remaining == 0,
        "next_username_change_at": changed_at + cooldown if remaining > 0 else 0.0,
    }


def init_db() -> None:
    last_err: Exception | None = None
    for attempt in range(2):
        try:
            _init_db_once()
            return
        except Exception as exc:
            last_err = exc
            if is_postgres() and attempt == 0:
                time.sleep(0.5)
                continue
            raise
    if last_err:
        raise last_err


def _init_db_once() -> None:
    with _get_conn() as (conn, pg):
        if pg:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    username TEXT PRIMARY KEY,
                    user_code TEXT UNIQUE NOT NULL,
                    display_name TEXT NOT NULL,
                    pin_hash TEXT NOT NULL,
                    speak_lang TEXT NOT NULL DEFAULT 'auto',
                    listen_lang TEXT NOT NULL DEFAULT 'en',
                    voice_name TEXT NOT NULL DEFAULT 'Kore',
                    created_at DOUBLE PRECISION NOT NULL,
                    username_changed_at DOUBLE PRECISION
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS contacts (
                    owner_username TEXT NOT NULL,
                    contact_username TEXT NOT NULL,
                    created_at DOUBLE PRECISION NOT NULL,
                    PRIMARY KEY (owner_username, contact_username)
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS call_logs (
                    id SERIAL PRIMARY KEY,
                    caller TEXT NOT NULL,
                    callee TEXT NOT NULL,
                    status TEXT NOT NULL,
                    started_at DOUBLE PRECISION NOT NULL,
                    ended_at DOUBLE PRECISION
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS contact_requests (
                    id SERIAL PRIMARY KEY,
                    from_username TEXT NOT NULL,
                    to_username TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at DOUBLE PRECISION NOT NULL,
                    UNIQUE (from_username, to_username)
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS ai_usage (
                    day TEXT NOT NULL,
                    username TEXT NOT NULL,
                    turns INTEGER NOT NULL DEFAULT 0,
                    audio_seconds DOUBLE PRECISION NOT NULL DEFAULT 0,
                    PRIMARY KEY (day, username)
                );
                """
            )
            conn.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS username_changed_at DOUBLE PRECISION")
            conn.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS voice_name TEXT NOT NULL DEFAULT 'Kore'")
            conn.execute("UPDATE users SET username_changed_at = created_at WHERE username_changed_at IS NULL")
            conn.execute("UPDATE users SET voice_name = 'Kore' WHERE voice_name IS NULL OR voice_name = ''")
            existing_codes = conn.execute("SELECT username, user_code FROM users").fetchall()
            for row in existing_codes:
                cur_code = row["user_code"] or ""
                if not _SECURE_ID_RE.match(cur_code):
                    code = _generate_user_code()
                    while conn.execute("SELECT 1 FROM users WHERE user_code = %s", (code,)).fetchone():
                        code = _generate_user_code()
                    conn.execute("UPDATE users SET user_code = %s WHERE username = %s", (code, row["username"]))
        else:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    username TEXT PRIMARY KEY,
                    user_code TEXT UNIQUE,
                    display_name TEXT NOT NULL,
                    pin_hash TEXT NOT NULL,
                    speak_lang TEXT NOT NULL DEFAULT 'auto',
                    listen_lang TEXT NOT NULL DEFAULT 'en',
                    voice_name TEXT NOT NULL DEFAULT 'Kore',
                    created_at REAL NOT NULL,
                    username_changed_at REAL
                );

                CREATE TABLE IF NOT EXISTS contacts (
                    owner_username TEXT NOT NULL,
                    contact_username TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    PRIMARY KEY (owner_username, contact_username)
                );

                CREATE TABLE IF NOT EXISTS call_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    caller TEXT NOT NULL,
                    callee TEXT NOT NULL,
                    status TEXT NOT NULL,
                    started_at REAL NOT NULL,
                    ended_at REAL
                );

                CREATE TABLE IF NOT EXISTS contact_requests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    from_username TEXT NOT NULL,
                    to_username TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at REAL NOT NULL,
                    UNIQUE (from_username, to_username)
                );

                CREATE TABLE IF NOT EXISTS ai_usage (
                    day TEXT NOT NULL,
                    username TEXT NOT NULL,
                    turns INTEGER NOT NULL DEFAULT 0,
                    audio_seconds REAL NOT NULL DEFAULT 0,
                    PRIMARY KEY (day, username)
                );
                """
            )
            # Migrate existing SQLite users table columns and legacy VB- user_code values
            cols = [r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
            if "user_code" not in cols:
                conn.execute("ALTER TABLE users ADD COLUMN user_code TEXT")
            if "username_changed_at" not in cols:
                conn.execute("ALTER TABLE users ADD COLUMN username_changed_at REAL")
            if "voice_name" not in cols:
                conn.execute("ALTER TABLE users ADD COLUMN voice_name TEXT NOT NULL DEFAULT 'Kore'")
            conn.execute("UPDATE users SET username_changed_at = created_at WHERE username_changed_at IS NULL")
            conn.execute("UPDATE users SET voice_name = 'Kore' WHERE voice_name IS NULL OR voice_name = ''")
            existing_codes = conn.execute("SELECT username, user_code FROM users").fetchall()
            for row in existing_codes:
                cur_code = row["user_code"] or ""
                if not _SECURE_ID_RE.match(cur_code):
                    code = _generate_user_code()
                    while conn.execute("SELECT 1 FROM users WHERE user_code = ?", (code,)).fetchone():
                        code = _generate_user_code()
                    conn.execute("UPDATE users SET user_code = ? WHERE username = ?", (code, row["username"]))


PBKDF2_ITERATIONS = 240_000


def _pbkdf2(pin: str, salt: str, iterations: int) -> str:
    return hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt.encode("utf-8"), iterations).hex()


def _hash_pin(pin: str) -> str:
    """Format: v2$<iterations>$<salt>$<digest>. (Legacy hashes were <salt>$<digest> at 100k.)"""
    salt = secrets.token_hex(16)
    return f"v2${PBKDF2_ITERATIONS}${salt}${_pbkdf2(pin, salt, PBKDF2_ITERATIONS)}"


def _verify_pin(pin: str, stored: str) -> bool:
    try:
        if stored.startswith("v2$"):
            _, iters, salt, digest = stored.split("$", 3)
            return secrets.compare_digest(_pbkdf2(pin, salt, int(iters)), digest)
        salt, digest = stored.split("$", 1)
        return secrets.compare_digest(_pbkdf2(pin, salt, 100_000), digest)
    except ValueError:
        return False


def create_user(
    username: str,
    display_name: str,
    pin: str,
    speak_lang: str,
    listen_lang: str,
    voice_name: str = DEFAULT_VOICE,
) -> dict | None:
    uname = username.strip().lower().lstrip("@")
    if not uname:
        return None
    vname = normalize_voice_name(voice_name)
    now = time.time()
    with _get_conn() as (conn, pg):
        if not pg:
            conn.execute("BEGIN IMMEDIATE")
        existing = conn.execute(_q("SELECT username FROM users WHERE LOWER(username) = ?", pg), (uname,)).fetchone()
        if existing:
            return None

        user_code = _generate_user_code()
        while conn.execute(_q("SELECT 1 FROM users WHERE user_code = ?", pg), (user_code,)).fetchone():
            user_code = _generate_user_code()

        conn.execute(
            _q(
                """
                INSERT INTO users (username, user_code, display_name, pin_hash, speak_lang, listen_lang, voice_name, created_at, username_changed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                pg,
            ),
            (uname, user_code, uname, _hash_pin(pin), speak_lang, listen_lang, vname, now, now),
        )
    return get_user(uname)


def authenticate_user(username: str, pin: str) -> dict | None:
    uname = username.strip().lower().lstrip("@")
    with _get_conn() as (conn, pg):
        row = conn.execute(_q("SELECT * FROM users WHERE LOWER(username) = ?", pg), (uname,)).fetchone()
        if not row or not _verify_pin(pin, row["pin_hash"]):
            return None
        return _serialize_user(row)


def get_user(username: str) -> dict | None:
    uname = username.strip().lower().lstrip("@")
    with _get_conn() as (conn, pg):
        row = conn.execute(
            _q(
                """
                SELECT username, user_code, display_name, speak_lang, listen_lang, voice_name, created_at, username_changed_at
                FROM users WHERE LOWER(username) = ?
                """,
                pg,
            ),
            (uname,),
        ).fetchone()
        return _serialize_user(row) if row else None


def update_user_langs(
    username: str,
    speak_lang: str,
    listen_lang: str,
    voice_name: str | None = None,
) -> None:
    uname = username.strip().lower()
    with _get_conn() as (conn, pg):
        if voice_name is not None:
            conn.execute(
                _q("UPDATE users SET speak_lang = ?, listen_lang = ?, voice_name = ? WHERE username = ?", pg),
                (speak_lang, listen_lang, normalize_voice_name(voice_name), uname),
            )
        else:
            conn.execute(
                _q("UPDATE users SET speak_lang = ?, listen_lang = ? WHERE username = ?", pg),
                (speak_lang, listen_lang, uname),
            )


def change_username(
    old_username: str,
    new_username: str,
    cooldown_seconds: int | None = None,
) -> tuple[dict | None, str | None, int]:
    """Renames a user atomically if unique and outside the change waiting period.

    Returns (updated_user_dict, error_message, http_status).
    """
    old_u = old_username.strip().lower().lstrip("@")
    new_u = new_username.strip().lower().lstrip("@")
    if not new_u:
        return None, "Enter a valid username.", 400
    if old_u == new_u:
        return None, "That is already your current username.", 400

    cooldown = username_cooldown_seconds() if cooldown_seconds is None else max(0, int(cooldown_seconds))
    now = time.time()

    with _get_conn() as (conn, pg):
        if pg:
            row = conn.execute("SELECT * FROM users WHERE username = %s FOR UPDATE", (old_u,)).fetchone()
        else:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM users WHERE username = ?", (old_u,)).fetchone()

        if not row:
            return None, "User not found.", 404

        changed_raw = row["username_changed_at"]
        changed_at = float(changed_raw) if changed_raw is not None else float(row["created_at"] or 0.0)
        rem = (changed_at + cooldown) - now
        if cooldown > 0 and rem > 0:
            wait_str = format_wait_duration(math.ceil(rem))
            return None, f"Username was set recently. You can change it again in {wait_str}.", 429

        taken = conn.execute(_q("SELECT 1 FROM users WHERE LOWER(username) = ?", pg), (new_u,)).fetchone()
        if taken:
            return None, f"Username '@{new_u}' is already taken.", 409

        conn.execute(
            _q("UPDATE users SET username = ?, display_name = ?, username_changed_at = ? WHERE username = ?", pg),
            (new_u, new_u, now, old_u),
        )
        conn.execute(_q("UPDATE contacts SET owner_username = ? WHERE owner_username = ?", pg), (new_u, old_u))
        conn.execute(_q("UPDATE contacts SET contact_username = ? WHERE contact_username = ?", pg), (new_u, old_u))
        conn.execute(_q("UPDATE contact_requests SET from_username = ? WHERE from_username = ?", pg), (new_u, old_u))
        conn.execute(_q("UPDATE contact_requests SET to_username = ? WHERE to_username = ?", pg), (new_u, old_u))
        conn.execute(_q("UPDATE call_logs SET caller = ? WHERE caller = ?", pg), (new_u, old_u))
        conn.execute(_q("UPDATE call_logs SET callee = ? WHERE callee = ?", pg), (new_u, old_u))
        conn.execute(_q("UPDATE ai_usage SET username = ? WHERE username = ?", pg), (new_u, old_u))

    return get_user(new_u), None, 200


def _find_user_by_identifier(conn: Any, pg: bool, raw: str) -> Any:
    lower_u = raw.strip().lower().lstrip("@")
    norm_id = _normalize_id_lookup(raw)
    if len(norm_id) >= 12:
        return conn.execute(
            _q("SELECT username FROM users WHERE REPLACE(UPPER(user_code), '-', '') = ? OR LOWER(username) = ?", pg),
            (norm_id, lower_u),
        ).fetchone()
    return conn.execute(
        _q("SELECT username FROM users WHERE LOWER(username) = ?", pg),
        (lower_u,),
    ).fetchone()


def add_contact(owner: str, identifier: str) -> str | None:
    owner_u = owner.strip().lower()
    raw = identifier.strip()
    if not raw:
        return "Enter a Secure ID or username."

    with _get_conn() as (conn, pg):
        target = _find_user_by_identifier(conn, pg, raw)
        if not target:
            return f"User '{raw}' not found."

        contact_u = target["username"]
        if contact_u == owner_u:
            return "Cannot add yourself."

        if pg:
            conn.execute(
                "INSERT INTO contacts (owner_username, contact_username, created_at) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                (owner_u, contact_u, time.time()),
            )
        else:
            conn.execute(
                "INSERT OR IGNORE INTO contacts (owner_username, contact_username, created_at) VALUES (?, ?, ?)",
                (owner_u, contact_u, time.time()),
            )
    return None


def get_contacts(owner: str) -> list[dict[str, Any]]:
    owner_u = owner.strip().lower()
    with _get_conn() as (conn, pg):
        rows = conn.execute(
            _q(
                """
                SELECT u.username, u.username AS display_name, u.speak_lang, u.listen_lang
                FROM contacts c
                JOIN users u ON u.username = c.contact_username
                WHERE c.owner_username = ?
                ORDER BY LOWER(u.username) ASC
                """,
                pg,
            ),
            (owner_u,),
        ).fetchall()
        return [dict(r) for r in rows]


def search_users(viewer: str, query: str, limit: int = 8) -> list[dict[str, Any]]:
    viewer_u = viewer.strip().lower()
    raw = query.strip()
    if not raw:
        return []
    clean_handle = raw.lower().lstrip("@")
    norm_id = _normalize_id_lookup(raw)

    with _get_conn() as (conn, pg):
        if len(norm_id) >= 12:
            rows = conn.execute(
                _q(
                    """
                    SELECT username, username AS display_name, speak_lang
                    FROM users
                    WHERE username != ?
                      AND (REPLACE(UPPER(user_code), '-', '') = ? OR LOWER(username) LIKE ?)
                    ORDER BY LOWER(username) ASC
                    LIMIT ?
                    """,
                    pg,
                ),
                (viewer_u, norm_id, f"%{clean_handle}%" if clean_handle else "", limit),
            ).fetchall()
        elif clean_handle:
            rows = conn.execute(
                _q(
                    """
                    SELECT username, username AS display_name, speak_lang
                    FROM users
                    WHERE username != ?
                      AND LOWER(username) LIKE ?
                    ORDER BY LOWER(username) ASC
                    LIMIT ?
                    """,
                    pg,
                ),
                (viewer_u, f"%{clean_handle}%", limit),
            ).fetchall()
        else:
            rows = []

        results = []
        for r in rows:
            u = r["username"]
            is_contact = bool(
                conn.execute(
                    _q("SELECT 1 FROM contacts WHERE owner_username = ? AND contact_username = ?", pg),
                    (viewer_u, u),
                ).fetchone()
            )
            pending_out = bool(
                conn.execute(
                    _q(
                        "SELECT 1 FROM contact_requests WHERE from_username = ? AND to_username = ? AND status = 'pending'",
                        pg,
                    ),
                    (viewer_u, u),
                ).fetchone()
            )
            pending_in = bool(
                conn.execute(
                    _q(
                        "SELECT 1 FROM contact_requests WHERE from_username = ? AND to_username = ? AND status = 'pending'",
                        pg,
                    ),
                    (u, viewer_u),
                ).fetchone()
            )
            item = dict(r)
            item["relation"] = (
                "contact" if is_contact
                else "outgoing_pending" if pending_out
                else "incoming_pending" if pending_in
                else "none"
            )
            results.append(item)
        return results


def send_contact_request(from_user: str, identifier: str) -> tuple[str | None, str | None]:
    """Creates a pending contact request. Returns (target_username, error_message)."""
    from_u = from_user.strip().lower()
    raw = identifier.strip()
    if not raw:
        return None, "Enter a Secure ID or username."

    with _get_conn() as (conn, pg):
        target = _find_user_by_identifier(conn, pg, raw)
        if not target:
            return None, f"User '{raw}' not found."

        to_u = target["username"]
        if to_u == from_u:
            return None, "Cannot add yourself."

        already = conn.execute(
            _q("SELECT 1 FROM contacts WHERE owner_username = ? AND contact_username = ?", pg),
            (from_u, to_u),
        ).fetchone()
        if already:
            return None, "Already in your contacts."

        # If the other user already sent us a pending request, auto-accept both ways
        reverse = conn.execute(
            _q(
                "SELECT id FROM contact_requests WHERE from_username = ? AND to_username = ? AND status = 'pending'",
                pg,
            ),
            (to_u, from_u),
        ).fetchone()
        if reverse:
            conn.execute(_q("UPDATE contact_requests SET status = 'accepted' WHERE id = ?", pg), (reverse["id"],))
            _insert_contact_pair(conn, pg, from_u, to_u)
            return to_u, None

        existing = conn.execute(
            _q("SELECT id, status FROM contact_requests WHERE from_username = ? AND to_username = ?", pg),
            (from_u, to_u),
        ).fetchone()
        if existing:
            if existing["status"] == "pending":
                return None, "Contact request already sent."
            conn.execute(
                _q("UPDATE contact_requests SET status = 'pending', created_at = ? WHERE id = ?", pg),
                (time.time(), existing["id"]),
            )
        else:
            conn.execute(
                _q("INSERT INTO contact_requests (from_username, to_username, status, created_at) VALUES (?, ?, 'pending', ?)", pg),
                (from_u, to_u, time.time()),
            )
    return to_u, None


def _insert_contact_pair(conn: Any, pg: bool, user_a: str, user_b: str) -> None:
    now = time.time()
    if pg:
        sql = "INSERT INTO contacts (owner_username, contact_username, created_at) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING"
    else:
        sql = "INSERT OR IGNORE INTO contacts (owner_username, contact_username, created_at) VALUES (?, ?, ?)"
    conn.execute(sql, (user_a, user_b, now))
    conn.execute(sql, (user_b, user_a, now))


def get_incoming_requests(username: str) -> list[dict[str, Any]]:
    uname = username.strip().lower()
    with _get_conn() as (conn, pg):
        rows = conn.execute(
            _q(
                """
                SELECT r.id, r.from_username, r.created_at, u.username AS display_name, u.speak_lang
                FROM contact_requests r
                JOIN users u ON u.username = r.from_username
                WHERE r.to_username = ? AND r.status = 'pending'
                ORDER BY r.created_at DESC
                """,
                pg,
            ),
            (uname,),
        ).fetchall()
        return [dict(r) for r in rows]


def get_outgoing_requests(username: str) -> list[dict[str, Any]]:
    uname = username.strip().lower()
    with _get_conn() as (conn, pg):
        rows = conn.execute(
            _q(
                """
                SELECT r.id, r.to_username, r.created_at, u.username AS display_name, u.speak_lang
                FROM contact_requests r
                JOIN users u ON u.username = r.to_username
                WHERE r.from_username = ? AND r.status = 'pending'
                ORDER BY r.created_at DESC
                """,
                pg,
            ),
            (uname,),
        ).fetchall()
        return [dict(r) for r in rows]


def cancel_contact_request(request_id: int, actor: str) -> str | None:
    actor_u = actor.strip().lower()
    with _get_conn() as (conn, pg):
        row = conn.execute(
            _q("SELECT id, from_username, to_username, status FROM contact_requests WHERE id = ?", pg),
            (request_id,),
        ).fetchone()
        if not row or row["from_username"] != actor_u or row["status"] != "pending":
            return None
        conn.execute(_q("DELETE FROM contact_requests WHERE id = ?", pg), (request_id,))
        return row["to_username"]


def respond_contact_request(request_id: int, actor: str, accept: bool) -> str | None:
    actor_u = actor.strip().lower()
    with _get_conn() as (conn, pg):
        row = conn.execute(
            _q("SELECT id, from_username, to_username, status FROM contact_requests WHERE id = ?", pg),
            (request_id,),
        ).fetchone()
        if not row or row["to_username"] != actor_u or row["status"] != "pending":
            return None
        new_status = "accepted" if accept else "declined"
        conn.execute(_q("UPDATE contact_requests SET status = ? WHERE id = ?", pg), (new_status, request_id))
        if accept:
            _insert_contact_pair(conn, pg, row["from_username"], row["to_username"])
        return row["from_username"]


def log_call(caller: str, callee: str, status: str, started_at: float | None = None, ended_at: float | None = None) -> int:
    ts = started_at or time.time()
    with _get_conn() as (conn, pg):
        if pg:
            row = conn.execute(
                "INSERT INTO call_logs (caller, callee, status, started_at, ended_at) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                (caller.lower(), callee.lower(), status, ts, ended_at),
            ).fetchone()
            return int(row["id"])
        cur = conn.execute(
            "INSERT INTO call_logs (caller, callee, status, started_at, ended_at) VALUES (?, ?, ?, ?, ?)",
            (caller.lower(), callee.lower(), status, ts, ended_at),
        )
        return int(cur.lastrowid)


def finish_call_log(call_log_id: int, status: str) -> None:
    with _get_conn() as (conn, pg):
        conn.execute(
            _q("UPDATE call_logs SET status = ?, ended_at = ? WHERE id = ?", pg),
            (status, time.time(), call_log_id),
        )


def get_call_logs(username: str, limit: int = 30) -> list[dict[str, Any]]:
    uname = username.strip().lower()
    with _get_conn() as (conn, pg):
        rows = conn.execute(
            _q(
                """
                SELECT id, caller, callee, status, started_at, ended_at
                FROM call_logs
                WHERE caller = ? OR callee = ?
                ORDER BY started_at DESC
                LIMIT ?
                """,
                pg,
            ),
            (uname, uname, limit),
        ).fetchall()
        return [dict(r) for r in rows]


GLOBAL_AI_KEY = "_global_"


def get_ai_usage(day: str, username: str) -> dict[str, Any]:
    uname = username.strip().lower()
    with _get_conn() as (conn, pg):
        row = conn.execute(
            _q("SELECT turns, audio_seconds FROM ai_usage WHERE day = ? AND username = ?", pg),
            (day, uname),
        ).fetchone()
        grow = conn.execute(
            _q("SELECT turns, audio_seconds FROM ai_usage WHERE day = ? AND username = ?", pg),
            (day, GLOBAL_AI_KEY),
        ).fetchone()
        return {
            "turns": int(row["turns"]) if row else 0,
            "audio_seconds": float(row["audio_seconds"]) if row else 0.0,
            "global_turns": int(grow["turns"]) if grow else 0,
            "global_audio_seconds": float(grow["audio_seconds"]) if grow else 0.0,
        }


def check_and_increment_ai_usage(
    day: str,
    username: str,
    user_rpd: int,
    user_audio_limit: float,
    global_rpd: int,
    add_turns: int = 1,
    add_audio_seconds: float = 0.0,
) -> tuple[bool, str | None]:
    """Atomically checks daily turn/audio limits for user and global, and increments if allowed.

    Limits <= 0 mean unlimited for that dimension.
    Returns (allowed, reason_if_blocked).
    """
    uname = username.strip().lower()
    with _get_conn() as (conn, pg):
        if pg:
            for target_u in (uname, GLOBAL_AI_KEY):
                conn.execute(
                    "INSERT INTO ai_usage (day, username, turns, audio_seconds) VALUES (%s, %s, 0, 0) ON CONFLICT DO NOTHING",
                    (day, target_u),
                )
            urow = conn.execute(
                "SELECT turns, audio_seconds FROM ai_usage WHERE day = %s AND username = %s FOR UPDATE",
                (day, uname),
            ).fetchone()
            grow = conn.execute(
                "SELECT turns FROM ai_usage WHERE day = %s AND username = %s FOR UPDATE",
                (day, GLOBAL_AI_KEY),
            ).fetchone()
        else:
            conn.execute("BEGIN IMMEDIATE")
            urow = conn.execute(
                "SELECT turns, audio_seconds FROM ai_usage WHERE day = ? AND username = ?",
                (day, uname),
            ).fetchone()
            grow = conn.execute(
                "SELECT turns FROM ai_usage WHERE day = ? AND username = ?",
                (day, GLOBAL_AI_KEY),
            ).fetchone()

        u_turns = int(urow["turns"]) if urow else 0
        u_audio = float(urow["audio_seconds"]) if urow else 0.0

        if user_rpd > 0 and add_turns > 0 and u_turns + add_turns > user_rpd:
            return False, f"Daily AI turn limit reached ({user_rpd} per day)."
        if user_audio_limit > 0 and add_audio_seconds > 0 and u_audio + add_audio_seconds > user_audio_limit:
            mins = max(1, int(round(user_audio_limit / 60)))
            return False, f"Daily AI audio limit reached ({mins} min per day)."

        g_turns = int(grow["turns"]) if grow else 0
        if global_rpd > 0 and add_turns > 0 and g_turns + add_turns > global_rpd:
            return False, "Server daily AI limit reached. Try again tomorrow."

        for target_u in (uname, GLOBAL_AI_KEY):
            if pg:
                conn.execute(
                    """
                    INSERT INTO ai_usage (day, username, turns, audio_seconds)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (day, username) DO UPDATE
                    SET turns = ai_usage.turns + EXCLUDED.turns,
                        audio_seconds = ai_usage.audio_seconds + EXCLUDED.audio_seconds
                    """,
                    (day, target_u, add_turns, add_audio_seconds),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO ai_usage (day, username, turns, audio_seconds)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT (day, username) DO UPDATE
                    SET turns = ai_usage.turns + excluded.turns,
                        audio_seconds = ai_usage.audio_seconds + excluded.audio_seconds
                    """,
                    (day, target_u, add_turns, add_audio_seconds),
                )
        return True, None
