"""Runtime configuration, read once from the environment."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

DEFAULT_ADMIN_ID = 5610858626


def _admin_ids(raw: str) -> tuple[int, ...]:
    ids: list[int] = []
    for part in raw.replace(";", ",").split(","):
        part = part.strip()
        if part.lstrip("-").isdigit():
            ids.append(int(part))
    return tuple(dict.fromkeys(ids)) or (DEFAULT_ADMIN_ID,)


@dataclass(frozen=True)
class Config:
    token: str
    admin_ids: tuple[int, ...] = field(default_factory=lambda: (DEFAULT_ADMIN_ID,))
    db_path: str = "data/fontbot.sqlite3"
    api_base: str = "https://api.telegram.org"
    poll_timeout: int = 30
    max_input: int = 280
    per_page: int = 4
    rate_limit_per_minute: int = 24

    @classmethod
    def from_env(cls) -> "Config":
        token = (os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
        if not token:
            raise SystemExit(
                "BOT_TOKEN is not set. Add it to the environment (or .env) and start again."
            )
        return cls(
            token=token,
            admin_ids=_admin_ids(os.getenv("ADMIN_IDS", str(DEFAULT_ADMIN_ID))),
            db_path=os.getenv("DB_PATH", "data/fontbot.sqlite3"),
            api_base=os.getenv("TELEGRAM_API_BASE", "https://api.telegram.org").rstrip("/"),
            poll_timeout=int(os.getenv("POLL_TIMEOUT", "30")),
            max_input=int(os.getenv("MAX_INPUT", "280")),
            per_page=int(os.getenv("PER_PAGE", "4")),
            rate_limit_per_minute=int(os.getenv("RATE_LIMIT", "24")),
        )

    def is_admin(self, user_id: int | None) -> bool:
        return user_id is not None and user_id in self.admin_ids
