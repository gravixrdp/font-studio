"""Update router: commands, the one reply keyboard, and every user flow."""

from __future__ import annotations

import logging
import random
import time
from collections import deque
from typing import Any

from . import tools, ui
from .api import TelegramAPI, TelegramError
from .config import Config
from .db import Database
from .fonts import STYLE_COUNT, STYLES, page_count, style_slice

log = logging.getLogger(__name__)

PUBLIC_COMMANDS = [
    {"command": "studio", "description": "Style a text"},
    {"command": "styles", "description": "Browse the font library"},
    {"command": "font", "description": "Style text: /font your text"},
    {"command": "card", "description": "A designed name card"},
    {"command": "tools", "description": "Frames, name cards, fusion"},
    {"command": "favorites", "description": "Your saved styles"},
    {"command": "history", "description": "Your recent texts"},
    {"command": "settings", "description": "Preferences"},
    {"command": "support", "description": "Message the owner"},
    {"command": "help", "description": "How the bot works"},
]

ADMIN_COMMANDS = PUBLIC_COMMANDS + [{"command": "admin", "description": "Admin panel"}]


def arg_int(args: list[str], index: int) -> int | None:
    """Read an integer callback argument, or None when it is absent or not a number."""
    try:
        return int(args[index])
    except (IndexError, ValueError):
        return None


class Bot:
    def __init__(self, api: TelegramAPI, db: Database, cfg: Config) -> None:
        self.api = api
        self.db = db
        self.cfg = cfg
        self._hits: dict[int, deque[float]] = {}
        from .admin import AdminPanel

        self.admin = AdminPanel(self)

    # ---- lifecycle -------------------------------------------------------
    async def on_startup(self, me: dict[str, Any]) -> None:
        log.info("running as @%s (%s)", me.get("username"), me.get("id"))
        self.db.kv_set("me", str(me.get("username") or ""))
        self.db.prune_conversions()
        try:
            await self.api.set_my_commands(PUBLIC_COMMANDS)
            for admin_id in self.cfg.admin_ids:
                await self.api.set_my_commands(
                    ADMIN_COMMANDS, scope={"type": "chat", "chat_id": admin_id}
                )
        except TelegramError as exc:  # command setup never blocks startup
            log.warning("setMyCommands failed: %s", exc)

    async def handle_update(self, update: dict[str, Any]) -> None:
        try:
            if "message" in update:
                await self.on_message(update["message"])
            elif "callback_query" in update:
                await self.on_callback(update["callback_query"])
        except TelegramError as exc:
            log.warning("telegram error while handling update: %s", exc)
        except Exception:  # never let one bad update kill the loop
            log.exception("unhandled error for update %s", update.get("update_id"))

    # ---- helpers ---------------------------------------------------------
    def _allow(self, user_id: int) -> bool:
        now = time.monotonic()
        window = self._hits.setdefault(user_id, deque(maxlen=self.cfg.rate_limit_per_minute))
        while window and now - window[0] > 60:
            window.popleft()
        if len(window) >= self.cfg.rate_limit_per_minute:
            return False
        window.append(now)
        return True

    def _user(self, frm: dict[str, Any]) -> dict[str, Any]:
        return self.db.touch_user(
            int(frm.get("id")), frm.get("username"), frm.get("first_name")
        )

    async def show(
        self, chat_id: int, message_id: int | None, text: str, keyboard: dict | None = None
    ) -> None:
        if message_id:
            try:
                if await self.api.edit_message(chat_id, message_id, text, keyboard) is not None:
                    return
            except TelegramError:
                pass
        await self.api.send_message(chat_id, text, keyboard)

    # ---- messages --------------------------------------------------------
    async def on_message(self, msg: dict[str, Any]) -> None:
        chat_id = (msg.get("chat") or {}).get("id")
        if chat_id is None:
            return
        frm = msg.get("from") or {}
        user = self._user(frm)
        user_id = int(user["id"])
        text = (msg.get("text") or msg.get("caption") or "").strip()
        state = user.get("state") or ""

        if user.get("is_banned") and not self.cfg.is_admin(user_id):
            await self.api.send_message(chat_id, ui.banned_text())
            return
        if not text:
            if state.startswith("admin:") and self.cfg.is_admin(user_id):
                await self.admin.handle_input(msg, user)
                return
            await self.api.send_message(
                chat_id, "Text only, please — photos, files and stickers cannot be styled."
            )
            return
        if text.startswith("/"):
            await self.on_command(msg, text, user)
            return

        route = ui.route_for(text)
        if route:
            self.db.set_state(user_id, None)
            await self.open_section(route, chat_id, user)
            return

        if state.startswith("admin:") and self.cfg.is_admin(user_id):
            await self.admin.handle_input(msg, user)
            return
        if state == "feedback":
            await self.save_feedback(msg, user, text)
            return
        if state.startswith("tool:"):
            await self.run_tool(chat_id, user, state.split(":", 1)[1], text)
            return
        if user.get("auto_convert"):
            await self.convert(chat_id, user, text)
            return
        self.db.set_state(user_id, "await_text")
        await self.api.send_message(
            chat_id,
            ui.studio_prompt(self.cfg.max_input),
            ui.main_keyboard(self.cfg.is_admin(user_id)),
        )

    async def on_command(self, msg: dict[str, Any], text: str, user: dict[str, Any]) -> None:
        chat_id = (msg.get("chat") or {}).get("id")
        user_id = int(user["id"])
        command, _, args = text.partition(" ")
        command = command[1:].split("@")[0].lower()
        args = args.strip()
        is_admin = self.cfg.is_admin(user_id)

        if command == "start":
            self.db.set_state(user_id, None)
            await self.api.send_message(
                chat_id,
                ui.start_text(user.get("first_name"), is_admin),
                ui.main_keyboard(is_admin),
            )
        elif command == "help":
            await self.api.send_message(chat_id, ui.help_text(is_admin), ui.main_keyboard(is_admin))
        elif command == "studio":
            self.db.set_state(user_id, "await_text")
            await self.api.send_message(
                chat_id, ui.studio_prompt(self.cfg.max_input), ui.main_keyboard(is_admin)
            )
        elif command == "font":
            if args:
                await self.convert(chat_id, user, args)
            else:
                self.db.set_state(user_id, "await_text")
                await self.api.send_message(
                    chat_id, ui.studio_prompt(self.cfg.max_input), ui.main_keyboard(is_admin)
                )
        elif command == "styles":
            await self.show_library(chat_id, None, 0)
        elif command == "card":
            name = user.get("first_name") or "Your Name"
            await self.api.send_message(
                chat_id,
                tools.card_text(name, user.get("username")),
                ui.inline([[ui.btn(f"{ui.STAR} Use another name", "tl:card")]]),
            )
        elif command == "tools":
            await self.api.send_message(chat_id, ui.tools_text(), ui.tools_keyboard())
        elif command == "favorites":
            await self.show_favorites(chat_id, None, user, 0)
        elif command == "history":
            await self.show_history(chat_id, None, user)
        elif command == "settings":
            await self.api.send_message(
                chat_id, ui.settings_text(user, self.cfg.per_page), ui.settings_keyboard(user)
            )
        elif command == "support":
            self.db.set_state(user_id, "feedback")
            await self.api.send_message(chat_id, ui.support_text(), ui.main_keyboard(is_admin))
        elif command == "id":
            await self.api.send_message(
                chat_id,
                f"<b>YOUR ID</b>\n{ui.RULE}\n<code>{user_id}</code>",
            )
        elif command == "cancel":
            self.db.set_state(user_id, None)
            await self.api.send_message(
                chat_id, "Cancelled. Send any text to style it.", ui.main_keyboard(is_admin)
            )
        elif command == "admin":
            if is_admin:
                self.db.set_state(user_id, None)
                await self.admin.open_panel(chat_id, user, None)
            else:
                await self.api.send_message(chat_id, "That command is for the studio owner only.")
        else:
            await self.api.send_message(
                chat_id, "Unknown command. Try /help for the full list."
            )

    async def open_section(self, route: str, chat_id: int, user: dict[str, Any]) -> None:
        is_admin = self.cfg.is_admin(int(user["id"]))
        if route == "studio":
            self.db.set_state(int(user["id"]), "await_text")
            await self.api.send_message(
                chat_id, ui.studio_prompt(self.cfg.max_input), ui.main_keyboard(is_admin)
            )
        elif route == "tools":
            await self.api.send_message(chat_id, ui.tools_text(), ui.tools_keyboard())
        elif route == "favorites":
            await self.show_favorites(chat_id, None, user, 0)
        elif route == "history":
            await self.show_history(chat_id, None, user)
        elif route == "settings":
            await self.api.send_message(
                chat_id, ui.settings_text(user, self.cfg.per_page), ui.settings_keyboard(user)
            )
        elif route == "support":
            self.db.set_state(int(user["id"]), "feedback")
            await self.api.send_message(chat_id, ui.support_text(), ui.main_keyboard(is_admin))
        elif route == "help":
            await self.api.send_message(chat_id, ui.help_text(is_admin), ui.main_keyboard(is_admin))
        elif route == "admin":
            if is_admin:
                await self.admin.open_panel(chat_id, user, None)
            else:
                await self.api.send_message(chat_id, "That section is for the studio owner only.")

    # ---- styling ---------------------------------------------------------
    async def convert(self, chat_id: int, user: dict[str, Any], text: str) -> None:
        user_id = int(user["id"])
        if not self._allow(user_id):
            await self.api.send_message(chat_id, ui.rate_text())
            return
        clean = text.strip()
        trimmed = False
        if len(clean) > self.cfg.max_input:
            clean = clean[: self.cfg.max_input]
            trimmed = True
        if not clean:
            return
        conversion_id = self.db.add_conversion(user_id, clean)
        self.db.add_conversion_count(user_id)
        for _, style in style_slice(0, self.cfg.per_page):
            self.db.record_style(style.key, style.name)
        body = ui.preview_text(clean, 0, self.cfg.per_page)
        if trimmed:
            body += f"\n\n<i>Trimmed to {self.cfg.max_input} characters.</i>"
        await self.api.send_message(
            chat_id, body, ui.preview_keyboard(conversion_id, 0, self.cfg.per_page)
        )

    async def show_favorites(
        self, chat_id: int, message_id: int | None, user: dict[str, Any], page: int
    ) -> None:
        user_id = int(user["id"])
        per_page = self.cfg.per_page
        total = self.db.favorites_count(user_id)
        pages = max(1, (total + per_page - 1) // per_page)
        page = max(0, min(page, pages - 1))
        items = self.db.favorites(user_id, limit=per_page, offset=page * per_page)
        await self.show(
            chat_id,
            message_id,
            ui.favorites_text(items, page, total),
            ui.favorites_keyboard(items, page, per_page, total),
        )

    async def show_history(
        self, chat_id: int, message_id: int | None, user: dict[str, Any]
    ) -> None:
        enabled = bool(user.get("save_history"))
        items = self.db.recent_conversions(int(user["id"]), 10) if enabled else []
        await self.show(chat_id, message_id, ui.history_text(items, enabled), ui.history_keyboard(items))

    async def show_library(self, chat_id: int, message_id: int | None, page: int) -> None:
        page = max(0, min(page, page_count(self.cfg.per_page) - 1))
        await self.show(
            chat_id,
            message_id,
            ui.library_text(page, self.cfg.per_page),
            ui.library_keyboard(page, self.cfg.per_page),
        )

    async def run_tool(self, chat_id: int, user: dict[str, Any], key: str, text: str) -> None:
        self.db.set_state(int(user["id"]), None)
        if len(text) > 1000:
            text = text[:1000]
        await self.api.send_message(
            chat_id,
            tools.result_text(key, text, user.get("username")),
            ui.main_keyboard(self.cfg.is_admin(int(user["id"]))),
        )

    async def save_feedback(self, msg: dict[str, Any], user: dict[str, Any], text: str) -> None:
        chat_id = (msg.get("chat") or {}).get("id")
        user_id = int(user["id"])
        feedback_id = self.db.add_feedback(user_id, text[:2000])
        self.db.set_state(user_id, None)
        await self.api.send_message(
            chat_id,
            ui.support_sent_text(feedback_id),
            ui.main_keyboard(self.cfg.is_admin(user_id)),
        )
        await self.admin.notify_feedback(feedback_id)

    # ---- callbacks -------------------------------------------------------
    async def on_callback(self, cb: dict[str, Any]) -> None:
        data = cb.get("data") or ""
        message = cb.get("message") or {}
        chat_id = (message.get("chat") or {}).get("id")
        message_id = message.get("message_id")
        user = self._user(cb.get("from") or {})
        user_id = int(user["id"])
        callback_id = cb.get("id")

        if user.get("is_banned") and not self.cfg.is_admin(user_id):
            await self.api.answer_callback(callback_id, "This account is restricted.", alert=True)
            return
        if data == "noop":
            await self.api.answer_callback(callback_id)
            return
        if chat_id is None:
            await self.api.answer_callback(callback_id)
            return

        toast: tuple[str, bool] | None = None
        try:
            if data.startswith("adm:") and self.cfg.is_admin(user_id):
                toast = await self.admin.handle_callback(cb, user, data, chat_id, message_id)
            else:
                toast = await self.route_callback(cb, user, data, chat_id, message_id)
        except TelegramError as exc:
            log.warning("callback %s failed: %s", data, exc)
        finally:
            text, alert = toast if toast else (None, False)
            await self.api.answer_callback(callback_id, text, alert)

    async def route_callback(
        self,
        cb: dict[str, Any],
        user: dict[str, Any],
        data: str,
        chat_id: int,
        message_id: int | None,
    ) -> tuple[str, bool] | None:
        user_id = int(user["id"])
        head, *args = data.split(":")
        first = args[0] if args else ""

        if head == "pg":
            conversion_id, page = arg_int(args, 0), arg_int(args, 1)
            if conversion_id is None or page is None:
                return ("This preview is out of date.", True)
            conversion = self.db.get_conversion(conversion_id)
            if not conversion or conversion["user_id"] != user_id:
                return ("This preview has expired.", True)
            page = max(0, min(page, page_count(self.cfg.per_page) - 1))
            await self.show(
                chat_id,
                message_id,
                ui.preview_text(conversion["text"], page, self.cfg.per_page),
                ui.preview_keyboard(conversion["id"], page, self.cfg.per_page),
            )
        elif head == "sv":
            conversion_id, page = arg_int(args, 0), arg_int(args, 1)
            if conversion_id is None or page is None:
                return ("This preview is out of date.", True)
            conversion = self.db.get_conversion(conversion_id)
            if not conversion or conversion["user_id"] != user_id:
                return None
            page = max(0, min(page, page_count(self.cfg.per_page) - 1))
            saved = 0
            for _, style in style_slice(page, self.cfg.per_page):
                if self.db.add_favorite(user_id, conversion["text"], style.key):
                    saved += 1
            return (
                f"Saved {saved} styles to favorites" if saved else "Those styles are already saved",
                False,
            )
        elif head == "xp":
            conversion_id = arg_int(args, 0)
            if conversion_id is None:
                return None
            conversion = self.db.get_conversion(conversion_id)
            if conversion and conversion["user_id"] == user_id:
                await self.export_styles(chat_id, conversion["text"])
        elif head == "sp":
            conversion_id, page = arg_int(args, 0), arg_int(args, 1)
            if conversion_id is None:
                return ("This preview is out of date.", True)
            conversion = self.db.get_conversion(conversion_id)
            if not conversion or conversion["user_id"] != user_id:
                return ("This preview has expired.", True)
            page = max(0, min(page or 0, page_count(self.cfg.per_page) - 1))
            style = random.choice(STYLES)
            await self.show(
                chat_id,
                message_id,
                ui.spotlight_text(conversion["text"], style),
                ui.spotlight_keyboard(conversion["id"], style.key, page),
            )
        elif head == "fs":
            conversion_id = arg_int(args, 0)
            style_key = args[1] if len(args) > 1 else ""
            if conversion_id is None or not style_key:
                return ("This preview is out of date.", True)
            conversion = self.db.get_conversion(conversion_id)
            if not conversion or conversion["user_id"] != user_id:
                return ("This preview has expired.", True)
            if self.db.add_favorite(user_id, conversion["text"], style_key):
                return ("Saved to favorites", False)
            return ("This style is already saved", False)
        elif head == "lb":
            page = arg_int(args, 0)
            if page is not None:
                await self.show_library(chat_id, message_id, page)
        elif head == "th" and first == "studio":
            self.db.set_state(user_id, "await_text")
            await self.show(
                chat_id,
                message_id,
                ui.studio_prompt(self.cfg.max_input),
                ui.main_keyboard(self.cfg.is_admin(user_id)),
            )
        elif head == "tl":
            await self.select_tool(chat_id, user, first, message_id)
        elif head == "fl":
            page = arg_int(args, 0)
            if page is not None:
                await self.show_favorites(chat_id, message_id, user, page)
        elif head == "fd":
            favorite_id = arg_int(args, 0)
            if favorite_id is None:
                return None
            removed = self.db.delete_favorite(favorite_id, user_id)
            await self.show_favorites(chat_id, message_id, user, 0)
            return ("Removed from favorites", False) if removed else None
        elif head == "fu":
            favorite_id = arg_int(args, 0)
            if favorite_id is None:
                return None
            favorite = self.db.get_favorite(favorite_id, user_id)
            if favorite:
                await self.convert(chat_id, user, favorite["text"])
        elif head == "hg":
            conversion_id = arg_int(args, 0)
            if conversion_id is None:
                return None
            conversion = self.db.get_conversion(conversion_id)
            if conversion and conversion["user_id"] == user_id:
                await self.convert(chat_id, user, conversion["text"])
        elif head == "st":
            await self.toggle_setting(chat_id, user, first, message_id)
        elif head == "del":
            await self.delete_data_step(chat_id, user, first, message_id)
        elif head == "cd":
            refreshed = self.db.get_user(user_id) or user
            await self.show(
                chat_id,
                message_id,
                ui.settings_text(refreshed, self.cfg.per_page),
                ui.settings_keyboard(refreshed),
            )
        return None

    async def select_tool(
        self, chat_id: int, user: dict[str, Any], key: str, message_id: int | None
    ) -> None:
        user_id = int(user["id"])
        if key == "studio":
            self.db.set_state(user_id, "await_text")
            await self.show(
                chat_id,
                message_id,
                ui.studio_prompt(self.cfg.max_input),
                ui.main_keyboard(self.cfg.is_admin(user_id)),
            )
            return
        if key not in ui.TOOLS and key != "random":
            return
        self.db.set_state(user_id, f"tool:{key}")
        await self.show(chat_id, message_id, ui.tool_prompt(key), None)

    async def toggle_setting(
        self, chat_id: int, user: dict[str, Any], key: str, message_id: int | None
    ) -> None:
        user_id = int(user["id"])
        field = "auto_convert" if key == "auto" else "save_history"
        current = bool(user.get(field))
        self.db.set_flag(user_id, field, 0 if current else 1)
        if field == "save_history" and current:
            self.db.delete_conversions_of(user_id)
        refreshed = self.db.get_user(user_id) or user
        await self.show(
            chat_id,
            message_id,
            ui.settings_text(refreshed, self.cfg.per_page),
            ui.settings_keyboard(refreshed),
        )

    async def delete_data_step(
        self, chat_id: int, user: dict[str, Any], step: str, message_id: int | None
    ) -> None:
        user_id = int(user["id"])
        if step == "ask":
            keyboard = ui.inline(
                [
                    [
                        ui.btn(f"{ui.MARK} Delete everything", "del:yes"),
                        ui.btn("← Keep my data", "cd:no"),
                    ]
                ]
            )
            await self.show(
                chat_id,
                message_id,
                f"{ui.GEAR} <b>DELETE MY DATA</b>\n"
                f"{ui.RULE}\n"
                "This removes your saved styles, your history and your counters. "
                "Your account stays active.",
                keyboard,
            )
            return
        if step == "yes":
            self.db.delete_user_data(user_id)
            refreshed = self.db.get_user(user_id) or user
            await self.show(
                chat_id,
                message_id,
                "All your data is deleted.\n\n"
                + ui.settings_text(refreshed, self.cfg.per_page),
                ui.settings_keyboard(refreshed),
            )

    async def export_styles(self, chat_id: int, text: str) -> None:
        from .fonts import STYLES

        lines = [
            f"FONT STUDIO — {STYLE_COUNT} styles",
            f'Source text: "{text}"',
            "",
        ]
        for index, style in enumerate(STYLES, start=1):
            lines.append(f"{index:02d}. {style.name}")
            lines.append(style.apply(text))
            lines.append("")
        payload = "\n".join(lines).encode("utf-8")
        await self.api.send_document(
            chat_id,
            "font-studio-styles.txt",
            payload,
            caption=f"<b>All {STYLE_COUNT} styles</b>\n{ui.RULE}\nSame text, every font, ready to copy.",
        )
