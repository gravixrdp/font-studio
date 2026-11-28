"""Long-polling loop: fetch updates, route them, remember the offset."""

from __future__ import annotations

import asyncio
import logging

from .api import TelegramAPI, TelegramError
from .bot import Bot
from .config import Config
from .db import Database

log = logging.getLogger(__name__)


async def poll_once(
    api: TelegramAPI, bot: Bot, db: Database, offset: int, timeout: int = 0
) -> int:
    """Fetch and handle one batch. Returns the next offset."""
    try:
        updates = await api.get_updates(offset or None, timeout)
    except TelegramError as exc:
        log.error("getUpdates failed: %s", exc)
        await asyncio.sleep(3)
        return offset
    for update in updates:
        offset = max(offset, int(update.get("update_id", 0)) + 1)
        db.kv_set("offset", str(offset))
        await bot.handle_update(update)
    return offset


async def run(cfg: Config | None = None) -> None:
    cfg = cfg or Config.from_env()
    db = Database(cfg.db_path)
    api = TelegramAPI(cfg.token, cfg.api_base)
    try:
        me = await api.get_me()
        bot = Bot(api, db, cfg)
        await bot.on_startup(me)
        offset = int(db.kv_get("offset") or 0)
        log.info("polling as @%s from offset %s", me.get("username"), offset)
        while True:
            offset = await poll_once(api, bot, db, offset, cfg.poll_timeout)
    finally:
        await api.close()
        db.close()
