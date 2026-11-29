from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from fontbot import ui
from fontbot.api import TelegramAPI
from fontbot.bot import Bot
from fontbot.config import Config
from fontbot.db import Database
from fontbot.fonts import STYLE_COUNT
from fontbot.runner import poll_once

from .fake_api import FakeTelegram, callback_update, message_update

ADMIN = 5610858626
USER = 5550001
SECOND = 5550002


class Harness:
    def __init__(self, tmp_path: Path, admin_ids: tuple[int, ...] = (ADMIN,)) -> None:
        self.path = tmp_path / "fontbot.sqlite3"
        self.fake = FakeTelegram()
        self.cfg = Config(
            token="TEST:TOKEN",
            admin_ids=admin_ids,
            db_path=str(self.path),
            poll_timeout=0,
        )
        self.api = TelegramAPI("TEST:TOKEN", transport=httpx.MockTransport(self.fake.handler))
        self.db = Database(str(self.path))
        self.bot = Bot(self.api, self.db, self.cfg)
        self._update_id = 100

    # ---- driving ---------------------------------------------------------
    def _next(self) -> int:
        self._update_id += 1
        return self._update_id

    def send(self, user_id: int, text: str) -> list[str]:
        update = message_update(self._next(), user_id, text)
        asyncio.run(self.bot.handle_update(update))
        return self.fake.texts()

    def click(self, user_id: int, data: str, message_id: int = 1000) -> list[str]:
        update = callback_update(self._next(), user_id, data, message_id=message_id)
        asyncio.run(self.bot.handle_update(update))
        return self.fake.texts()

    def restart(self) -> "Harness":
        """Simulate a process restart against the same database file."""
        self.db.close()
        fresh = Harness.__new__(Harness)
        fresh.path = self.path
        fresh.fake = self.fake
        fresh.cfg = self.cfg
        fresh.api = self.api
        fresh.db = Database(str(self.path))
        fresh.bot = Bot(fresh.api, fresh.db, fresh.cfg)
        fresh._update_id = self._update_id + 500
        return fresh

    def last_send(self) -> dict[str, Any]:
        return self.fake.of("sendMessage")[-1]

    def last_edit(self) -> dict[str, Any]:
        return self.fake.of("editMessageText")[-1]

    def keyboard(self, params: dict[str, Any]) -> dict[str, Any]:
        return json.loads(params["reply_markup"]) if "reply_markup" in params else {}


@pytest.fixture()
def h(tmp_path: Path) -> Harness:
    harness = Harness(tmp_path)
    yield harness
    harness.db.close()


def test_start_puts_every_section_in_one_keyboard(h: Harness) -> None:
    texts = h.send(USER, "/start")
    assert "FONT STUDIO" in texts[-1]
    assert f"{STYLE_COUNT} designed fonts" in texts[-1]
    keyboard = h.keyboard(h.last_send())
    labels = [button["text"] for row in keyboard["keyboard"] for button in row]
    assert labels == [
        ui.BTN_STUDIO,
        ui.BTN_TOOLS,
        ui.BTN_FAVORITES,
        ui.BTN_HISTORY,
        ui.BTN_SETTINGS,
        ui.BTN_SUPPORT,
        ui.BTN_HELP,
    ]
    assert keyboard["is_persistent"] is True
    assert h.db.get_user(USER) is not None


def test_admin_keyboard_adds_panel_button(h: Harness) -> None:
    h.send(ADMIN, "/start")
    keyboard = h.keyboard(h.last_send())
    labels = [button["text"] for row in keyboard["keyboard"] for button in row]
    assert labels[-1] == ui.BTN_ADMIN


def test_plain_text_is_styled_and_paginates(h: Harness) -> None:
    h.send(USER, "Hello World")
    sent = h.last_send()
    assert "STYLE PREVIEW" in sent["text"]
    assert "Hello World" in sent["text"]
    assert "01 · Bold Serif" in sent["text"]
    inline = h.keyboard(sent)["inline_keyboard"]
    flat = [button["callback_data"] for row in inline for button in row]
    assert any(data.startswith("pg:") for data in flat)
    assert any(data.startswith("sv:") for data in flat)
    assert any(data.startswith("xp:") for data in flat)

    conversion = h.db.recent_conversions(USER, 1)[0]
    assert conversion["text"] == "Hello World"
    assert h.db.get_user(USER)["conversions"] == 1

    h.click(USER, f"pg:{conversion['id']}:1")
    edited = h.last_edit()
    assert "05 · Italic Serif" in edited["text"]
    assert "Page 2 of 11" in edited["text"]


def test_save_page_writes_favorites_and_favorites_screen_reads_them(h: Harness) -> None:
    h.send(USER, "Studio")
    conversion = h.db.recent_conversions(USER, 1)[0]
    h.click(USER, f"sv:{conversion['id']}:0")
    assert h.db.favorites_count(USER) == 4
    toast = h.fake.of("answerCallbackQuery")[-1]
    assert "Saved 4 styles" in toast["text"]

    h.send(USER, ui.BTN_FAVORITES)
    body = h.last_send()["text"]
    assert "FAVORITES" in body
    assert "4 saved" in body
    inline = h.keyboard(h.last_send())["inline_keyboard"]
    assert any(button["callback_data"].startswith("fd:") for row in inline for button in row)


def test_favorite_delete_and_reuse(h: Harness) -> None:
    h.send(USER, "Reuse me")
    conversion = h.db.recent_conversions(USER, 1)[0]
    h.click(USER, f"sv:{conversion['id']}:0")
    favorite_id = h.db.favorites(USER)[0]["id"]

    h.click(USER, f"fd:{favorite_id}")
    assert h.db.favorites_count(USER) == 3

    remaining = h.db.favorites(USER)[0]
    h.click(USER, f"fu:{remaining['id']}")
    assert "STYLE PREVIEW" in h.last_send()["text"]


def test_export_sends_a_text_document(h: Harness) -> None:
    h.send(USER, "Export")
    conversion = h.db.recent_conversions(USER, 1)[0]
    h.click(USER, f"xp:{conversion['id']}")
    document = h.fake.of("sendDocument")[-1]
    assert document["_multipart"] > 0
    assert "font-studio-styles.txt" in document["_body"]
    assert f"All {STYLE_COUNT} styles" in document["_body"]


def test_tools_ask_for_input_and_convert(h: Harness) -> None:
    h.send(USER, ui.BTN_TOOLS)
    assert "TEXT TOOLS" in h.last_send()["text"]
    inline = h.keyboard(h.last_send())["inline_keyboard"]
    assert any(button["callback_data"] == "tl:zalgo" for row in inline for button in row)

    h.click(USER, "tl:zalgo")
    assert "GLITCH TEXT" in h.last_edit()["text"]
    assert h.db.get_user(USER)["state"] == "tool:zalgo"

    h.send(USER, "hello")
    assert "GLITCH TEXT" in h.last_send()["text"]
    assert h.db.get_user(USER)["state"] is None


def test_morse_and_count_tools(h: Harness) -> None:
    h.click(USER, "tl:morse")
    h.send(USER, "sos")
    assert "... --- ..." in h.last_send()["text"]

    h.click(USER, "tl:count")
    h.send(USER, "one two")
    body = h.last_send()["text"]
    assert "CHARACTER COUNT" in body
    assert "<b>7</b>" in body


def test_settings_toggle_is_persisted(h: Harness) -> None:
    h.send(USER, ui.BTN_SETTINGS)
    assert "Automatic styling    <b>ON</b>" in h.last_send()["text"]

    h.click(USER, "st:auto")
    assert h.db.get_user(USER)["auto_convert"] == 0
    assert "Automatic styling    <b>OFF</b>" in h.last_edit()["text"]

    before = h.db.stats()["conversions"]
    h.send(USER, "should not auto convert")
    assert "STYLE STUDIO" in h.last_send()["text"]
    assert h.db.stats()["conversions"] == before

    h.click(USER, "st:auto")
    assert h.db.get_user(USER)["auto_convert"] == 1


def test_delete_my_data_hides_history(h: Harness) -> None:
    h.send(USER, "secret text")
    assert h.db.recent_conversions(USER, 5)
    h.click(USER, "del:ask")
    h.click(USER, "del:yes")
    assert h.db.recent_conversions(USER, 5) == []
    assert h.db.favorites_count(USER) == 0


def test_support_ticket_reaches_admin_and_admin_replies(h: Harness) -> None:
    h.send(USER, ui.BTN_SUPPORT)
    assert "SUPPORT" in h.last_send()["text"]
    assert h.db.get_user(USER)["state"] == "feedback"

    h.send(USER, "Please add more fonts")
    sent = h.fake.texts()
    assert any("MESSAGE SENT" in text for text in sent)
    tickets = h.db.pending_feedback()
    assert len(tickets) == 1
    ticket_id = tickets[0]["id"]

    admin_texts = [text for text in h.fake.texts() if "NEW SUPPORT TICKET" in text]
    assert admin_texts, "admin was not notified"

    h.click(ADMIN, f"adm:fb:{ticket_id}")
    assert f"TICKET #{ticket_id}" in h.last_edit()["text"]

    h.click(ADMIN, f"adm:fr:{ticket_id}")
    assert h.db.get_user(ADMIN)["state"] == f"admin:reply:{ticket_id}"
    h.fake.clear()
    h.send(ADMIN, "Three new fonts are coming this week.")

    delivered = [text for text in h.fake.texts() if "SUPPORT REPLY" in text]
    assert delivered and "Three new fonts" in delivered[0]
    assert h.db.get_feedback(ticket_id)["status"] == "answered"


def test_admin_panel_stats_and_user_lookup(h: Harness) -> None:
    h.send(USER, "Alpha")
    h.send(ADMIN, "/admin")
    assert "ADMIN PANEL" in h.last_send()["text"]

    h.click(ADMIN, "adm:stats")
    stats = h.last_edit()["text"]
    assert "STATISTICS" in stats
    assert "Top styles" in stats
    assert "Bold Serif" in stats

    h.click(ADMIN, "adm:find")
    assert h.db.get_user(ADMIN)["state"] == "admin:lookup"
    h.fake.clear()
    h.send(ADMIN, str(USER))
    card = [text for text in h.fake.texts() if "USER CARD" in text]
    assert card and str(USER) in card[0]
    assert "Texts styled" in card[0]


def test_non_admin_cannot_open_panel(h: Harness) -> None:
    h.send(USER, "/admin")
    assert "owner only" in h.last_send()["text"]


def test_broadcast_copies_message_to_every_user(h: Harness) -> None:
    h.send(USER, "/start")
    h.send(SECOND, "/start")

    h.click(ADMIN, "adm:bc")
    assert h.db.get_user(ADMIN)["state"] == "admin:broadcast"
    recipients = h.db.all_user_ids()
    assert USER in recipients and SECOND in recipients
    h.fake.clear()
    h.send(ADMIN, "Big news for the studio")
    confirm = [text for text in h.fake.texts() if "CONFIRM BROADCAST" in text]
    assert confirm, "confirm card missing"

    h.fake.clear()
    h.click(ADMIN, "adm:bcsend")
    copies = h.fake.of("copyMessage")
    assert len(copies) == len(recipients)
    assert {int(params["chat_id"]) for params in copies} == set(recipients)
    assert h.db.get_user(ADMIN)["state"] is None
    summary = h.fake.of("editMessageText")[-1]
    assert "BROADCAST COMPLETE" in summary["text"]

    with h.db.conn as conn:
        row = conn.execute("SELECT sent, failed FROM broadcasts ORDER BY id DESC").fetchone()
    assert row["sent"] == len(recipients)
    assert row["failed"] == 0


def test_ban_and_unban_control_access(h: Harness) -> None:
    h.send(USER, "/start")
    h.click(ADMIN, f"adm:ban:{USER}")
    assert h.db.get_user(USER)["is_banned"] == 1

    h.fake.clear()
    h.send(USER, "Hello")
    assert "restricted" in h.last_send()["text"]
    assert h.db.stats()["conversions"] == 0

    h.click(ADMIN, f"adm:unban:{USER}")
    assert h.db.get_user(USER)["is_banned"] == 0
    h.send(USER, "Hello")
    assert "STYLE PREVIEW" in h.last_send()["text"]


def test_data_and_state_survive_a_restart(h: Harness) -> None:
    h.send(USER, "Persisted")
    conversion = h.db.recent_conversions(USER, 1)[0]
    h.click(USER, f"sv:{conversion['id']}:0")
    h.send(USER, ui.BTN_STUDIO)
    assert h.db.get_user(USER)["state"] == "await_text"

    fresh = h.restart()
    try:
        assert fresh.db.favorites_count(USER) == 4
        assert fresh.db.get_user(USER)["state"] == "await_text"
        fresh.fake.clear()
        fresh.send(USER, "After restart")
        assert "STYLE PREVIEW" in fresh.last_send()["text"]
    finally:
        fresh.db.close()


def test_poll_once_advances_the_stored_offset(h: Harness) -> None:
    h.fake.updates = [message_update(41, USER, "Queued text"), message_update(42, USER, "Second")]
    offset = asyncio.run(poll_once(h.api, h.bot, h.db, 0, 0))
    assert offset == 43
    assert h.db.kv_get("offset") == "43"
    previews = [text for text in h.fake.texts() if "STYLE PREVIEW" in text]
    assert len(previews) == 2


def test_startup_registers_commands(h: Harness) -> None:
    h.fake.updates = []
    asyncio.run(h.bot.on_startup({"id": 1, "username": "font_studio_bot"}))
    scopes = h.fake.of("setMyCommands")
    assert scopes, "commands were not registered"
    parsed = [json.loads(params["commands"]) for params in scopes]
    assert any(command["command"] == "studio" for command in parsed[0])
    assert len(parsed) == 1 + len(h.cfg.admin_ids)


def test_rate_limit_protects_the_queue(h: Harness) -> None:
    h.send(USER, "/start")
    for index in range(h.cfg.rate_limit_per_minute):
        h.send(USER, f"text {index}")
    h.fake.clear()
    h.send(USER, "one too many")
    assert "Slow down" in h.last_send()["text"]


def _photo_update(update_id: int, user_id: int) -> dict[str, Any]:
    return {
        "update_id": update_id,
        "message": {
            "message_id": update_id,
            "from": {"id": user_id, "is_bot": False, "first_name": "Owner", "username": "owner"},
            "chat": {"id": user_id, "type": "private"},
            "date": 0,
            "photo": [{"file_id": "AgAC-photo", "width": 90, "height": 90}],
        },
    }


def test_owner_can_broadcast_media(h: Harness) -> None:
    h.click(ADMIN, "adm:bc")
    asyncio.run(h.bot.handle_update(_photo_update(9001, ADMIN)))
    confirms = [text for text in h.fake.texts() if "CONFIRM BROADCAST" in text]
    assert confirms and "Media message" in confirms[-1]


def test_ticket_can_be_closed_from_panel(h: Harness) -> None:
    h.send(USER, ui.BTN_SUPPORT)
    h.send(USER, "please close me")
    ticket_id = h.db.pending_feedback()[0]["id"]

    h.click(ADMIN, "adm:inbox")
    assert "SUPPORT INBOX" in h.last_edit()["text"]

    h.click(ADMIN, f"adm:fc:{ticket_id}")
    assert h.db.get_feedback(ticket_id)["status"] == "closed"
    assert h.db.pending_feedback_count() == 0


def test_malformed_callback_data_is_answered_not_crashed(h: Harness) -> None:
    h.send(USER, "/start")
    h.click(USER, "pg:not-a-number")
    toast = h.fake.of("answerCallbackQuery")[-1]
    assert "out of date" in toast.get("text", "")
    h.click(USER, "tl:unknown-tool")
    assert h.db.get_user(USER)["state"] is None


def test_users_cannot_send_media(h: Harness) -> None:
    h.send(USER, "/start")
    h.fake.clear()
    asyncio.run(h.bot.handle_update(_photo_update(9002, USER)))
    assert "Text only" in h.last_send()["text"]


def test_premium_tools_render_new_instruments() -> None:
    from fontbot import tools

    frames = tools.result_text("frames", "Aarav")
    assert "PREMIUM FRAMES" in frames
    assert frames.count("<code>") == len(tools.FRAMES)

    card = tools.result_text("card", "Aarav", "aarav_x")
    assert "NAME CARD" in card and "@aarav_x" in card

    assert "STYLE FUSION" in tools.result_text("fusion", "Neon")


def test_card_tool_asks_for_a_name_and_renders_the_card(h: Harness) -> None:
    h.send(USER, ui.BTN_TOOLS)
    h.click(USER, "tl:card")
    assert "NAME CARD" in h.last_edit()["text"]

    h.send(USER, "Aarav")
    sent = h.last_send()["text"]
    assert "NAME CARD" in sent and "Aarav" in sent


def test_spotlight_renders_a_random_style_and_saves_it(h: Harness) -> None:
    h.send(USER, "Hello World")
    conversion_id = h.db.recent_conversions(USER)[0]["id"]

    h.click(USER, f"sp:{conversion_id}:1")
    assert "SPOTLIGHT" in h.last_edit()["text"]

    h.click(USER, f"fs:{conversion_id}:bold_serif")
    assert h.db.favorites_count(USER) == 1


def test_card_command_uses_the_profile_name(h: Harness) -> None:
    h.send(USER, "/card")
    sent = h.last_send()["text"]
    assert "NAME CARD" in sent and "Tester" in sent

