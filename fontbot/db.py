"""SQLite persistence: users, conversions, favorites, feedback, admin counters."""

from __future__ import annotations

import os
import sqlite3
import time
from typing import Any, Iterable

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY,
    username      TEXT,
    first_name    TEXT,
    state         TEXT,
    state_data    TEXT,
    auto_convert  INTEGER NOT NULL DEFAULT 1,
    save_history  INTEGER NOT NULL DEFAULT 1,
    is_banned     INTEGER NOT NULL DEFAULT 0,
    conversions   INTEGER NOT NULL DEFAULT 0,
    created_at    INTEGER NOT NULL,
    last_seen     INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS conversions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    text       TEXT NOT NULL,
    created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_conversions_user ON conversions(user_id, id DESC);
CREATE TABLE IF NOT EXISTS favorites (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    text       TEXT NOT NULL,
    style_key  TEXT NOT NULL,
    created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_favorites_user ON favorites(user_id, id DESC);
CREATE TABLE IF NOT EXISTS feedback (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    text       TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'open',
    created_at INTEGER NOT NULL,
    reply      TEXT
);
CREATE INDEX IF NOT EXISTS idx_feedback_status ON feedback(status, id);
CREATE TABLE IF NOT EXISTS style_stats (
    key  TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    uses INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS broadcasts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    admin_id   INTEGER NOT NULL,
    sent       INTEGER NOT NULL,
    failed     INTEGER NOT NULL,
    created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS kv (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

USER_FLAGS = {"auto_convert", "save_history", "is_banned"}


def _row(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


class Database:
    def __init__(self, path: str = "data/fontbot.sqlite3") -> None:
        if path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # ---- users -----------------------------------------------------------
    def touch_user(self, user_id: int, username: str | None, first_name: str | None) -> dict[str, Any]:
        now = int(time.time())
        self.conn.execute(
            "INSERT INTO users (id, username, first_name, created_at, last_seen) "
            "VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET username=excluded.username, "
            "first_name=excluded.first_name, last_seen=excluded.last_seen",
            (user_id, username, first_name, now, now),
        )
        self.conn.commit()
        return self.get_user(user_id) or {}

    def get_user(self, user_id: int) -> dict[str, Any] | None:
        return _row(self.conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone())

    def find_user(self, query: str) -> dict[str, Any] | None:
        query = query.strip()
        if query.lstrip("-").isdigit():
            return self.get_user(int(query))
        return _row(
            self.conn.execute(
                "SELECT * FROM users WHERE lower(username)=lower(?) ORDER BY last_seen DESC LIMIT 1",
                (query.lstrip("@"),),
            ).fetchone()
        )

    def set_state(self, user_id: int, state: str | None, data: str | None = None) -> None:
        self.conn.execute(
            "UPDATE users SET state=?, state_data=? WHERE id=?", (state, data, user_id)
        )
        self.conn.commit()

    def set_flag(self, user_id: int, field: str, value: Any) -> None:
        if field not in USER_FLAGS:
            raise ValueError(f"unknown flag {field}")
        self.conn.execute(f"UPDATE users SET {field}=? WHERE id=?", (value, user_id))
        self.conn.commit()

    def set_banned(self, user_id: int, banned: bool) -> None:
        self.set_flag(user_id, "is_banned", 1 if banned else 0)

    def add_conversion_count(self, user_id: int) -> None:
        self.conn.execute("UPDATE users SET conversions=conversions+1 WHERE id=?", (user_id,))
        self.conn.commit()

    # ---- conversions -----------------------------------------------------
    def add_conversion(self, user_id: int, text: str) -> int:
        cur = self.conn.execute(
            "INSERT INTO conversions (user_id, text, created_at) VALUES (?, ?, ?)",
            (user_id, text, int(time.time())),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def get_conversion(self, conversion_id: int) -> dict[str, Any] | None:
        return _row(
            self.conn.execute("SELECT * FROM conversions WHERE id=?", (conversion_id,)).fetchone()
        )

    def recent_conversions(self, user_id: int, limit: int = 10) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM conversions WHERE user_id=? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]

    def prune_conversions(self, keep_hours: int = 48) -> int:
        cutoff = int(time.time()) - keep_hours * 3600
        cur = self.conn.execute("DELETE FROM conversions WHERE created_at < ?", (cutoff,))
        self.conn.commit()
        return cur.rowcount

    # ---- favorites -------------------------------------------------------
    def add_favorite(self, user_id: int, text: str, style_key: str) -> int | None:
        exists = self.conn.execute(
            "SELECT id FROM favorites WHERE user_id=? AND text=? AND style_key=?",
            (user_id, text, style_key),
        ).fetchone()
        if exists:
            return None
        cur = self.conn.execute(
            "INSERT INTO favorites (user_id, text, style_key, created_at) VALUES (?, ?, ?, ?)",
            (user_id, text, style_key, int(time.time())),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def favorites(self, user_id: int, limit: int = 5, offset: int = 0) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM favorites WHERE user_id=? ORDER BY id DESC LIMIT ? OFFSET ?",
            (user_id, limit, offset),
        ).fetchall()
        return [dict(r) for r in rows]

    def favorites_count(self, user_id: int) -> int:
        return int(
            self.conn.execute(
                "SELECT count(*) FROM favorites WHERE user_id=?", (user_id,)
            ).fetchone()[0]
        )

    def get_favorite(self, favorite_id: int, user_id: int | None = None) -> dict[str, Any] | None:
        if user_id is None:
            sql, args = "SELECT * FROM favorites WHERE id=?", (favorite_id,)
        else:
            sql, args = "SELECT * FROM favorites WHERE id=? AND user_id=?", (favorite_id, user_id)
        return _row(self.conn.execute(sql, args).fetchone())

    def delete_favorite(self, favorite_id: int, user_id: int) -> bool:
        cur = self.conn.execute(
            "DELETE FROM favorites WHERE id=? AND user_id=?", (favorite_id, user_id)
        )
        self.conn.commit()
        return cur.rowcount > 0

    # ---- style usage -----------------------------------------------------
    def record_style(self, key: str, name: str) -> None:
        self.conn.execute(
            "INSERT INTO style_stats (key, name, uses) VALUES (?, ?, 1) "
            "ON CONFLICT(key) DO UPDATE SET uses=uses+1",
            (key, name),
        )
        self.conn.commit()

    def top_styles(self, limit: int = 5) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT name, uses FROM style_stats ORDER BY uses DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]

    # ---- feedback --------------------------------------------------------
    def add_feedback(self, user_id: int, text: str) -> int:
        cur = self.conn.execute(
            "INSERT INTO feedback (user_id, text, created_at) VALUES (?, ?, ?)",
            (user_id, text, int(time.time())),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def get_feedback(self, feedback_id: int) -> dict[str, Any] | None:
        return _row(self.conn.execute("SELECT * FROM feedback WHERE id=?", (feedback_id,)).fetchone())

    def pending_feedback(self, limit: int = 5, offset: int = 0) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM feedback WHERE status='open' ORDER BY id DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
        return [dict(r) for r in rows]

    def pending_feedback_count(self) -> int:
        return int(
            self.conn.execute("SELECT count(*) FROM feedback WHERE status='open'").fetchone()[0]
        )

    def reply_feedback(self, feedback_id: int, reply: str) -> None:
        self.conn.execute(
            "UPDATE feedback SET status='answered', reply=? WHERE id=?", (reply, feedback_id)
        )
        self.conn.commit()

    def close_feedback(self, feedback_id: int) -> None:
        self.conn.execute("UPDATE feedback SET status='closed' WHERE id=?", (feedback_id,))
        self.conn.commit()

    # ---- stats -----------------------------------------------------------
    def stats(self) -> dict[str, Any]:
        now = int(time.time())
        q = self.conn.execute
        return {
            "users": q("SELECT count(*) FROM users").fetchone()[0],
            "new_today": q("SELECT count(*) FROM users WHERE created_at>=?", (now - 86400,)).fetchone()[0],
            "active_day": q("SELECT count(*) FROM users WHERE last_seen>=?", (now - 86400,)).fetchone()[0],
            "active_week": q("SELECT count(*) FROM users WHERE last_seen>=?", (now - 604800,)).fetchone()[0],
            "banned": q("SELECT count(*) FROM users WHERE is_banned=1").fetchone()[0],
            "conversions": q("SELECT count(*) FROM conversions").fetchone()[0],
            "favorites": q("SELECT count(*) FROM favorites").fetchone()[0],
            "feedback_open": q("SELECT count(*) FROM feedback WHERE status='open'").fetchone()[0],
            "broadcasts": q("SELECT count(*) FROM broadcasts").fetchone()[0],
        }

    def all_user_ids(self, exclude_banned: bool = True) -> list[int]:
        sql = "SELECT id FROM users" + (" WHERE is_banned=0" if exclude_banned else "")
        return [int(r[0]) for r in self.conn.execute(sql).fetchall()]

    def add_broadcast(self, admin_id: int, sent: int, failed: int) -> None:
        self.conn.execute(
            "INSERT INTO broadcasts (admin_id, sent, failed, created_at) VALUES (?, ?, ?, ?)",
            (admin_id, sent, failed, int(time.time())),
        )
        self.conn.commit()

    # ---- key/value -------------------------------------------------------
    def kv_get(self, key: str) -> str | None:
        row = self.conn.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
        return row[0] if row else None

    def kv_set(self, key: str, value: str) -> None:
        self.conn.execute(
            "INSERT INTO kv (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )
        self.conn.commit()

    # ---- privacy ---------------------------------------------------------
    def delete_user_data(self, user_id: int) -> None:
        for table in ("conversions", "favorites"):
            self.conn.execute(f"DELETE FROM {table} WHERE user_id=?", (user_id,))
        self.conn.execute(
            "UPDATE users SET state=NULL, state_data=NULL, conversions=0 WHERE id=?", (user_id,)
        )
        self.conn.commit()

    def delete_conversions_of(self, user_id: int) -> None:
        self.conn.execute("DELETE FROM conversions WHERE user_id=?", (user_id,))
        self.conn.commit()
