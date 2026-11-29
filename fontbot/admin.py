"""Owner-only panel: statistics, broadcast, user lookup, bans, support inbox."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Awaitable, Callable

from . import ui
from .api import TelegramError

log = logging.getLogger(__name__)

InputHandler = Callable[[dict[str, Any], dict[str, Any], str], Awaitable[None]]


def _row(label: str, value: Any) -> str:
    return f"<code>{label:<18}{value:>7}</code>"


def _argument(args: list[str], index: int) -> int | None:
    """Read an integer action argument, or None when it is missing or malformed."""
    try:
        return int(args[index])
    except (IndexError, ValueError):
        return None


class AdminPanel:
    def __init__(self, bot: Any) -> None:
        self.bot = bot
        self.api = bot.api
        self.db = bot.db
        self.cfg = bot.cfg

    # ---- views -----------------------------------------------------------
    def panel_text(self, admin_id: int) -> str:
        stats = self.db.stats()
        return (
            f"{ui.CREST} <b>ADMIN PANEL</b>\n"
            f"<i>Owner console · {admin_id}</i>\n{ui.RULE}\n"
            + "\n".join(
                [
                    _row("Users", stats["users"]),
                    _row("New today", stats["new_today"]),
                    _row("Active 24h", stats["active_day"]),
                    _row("Texts styled", stats["conversions"]),
                    _row("Saved styles", stats["favorites"]),
                    _row("Open tickets", stats["feedback_open"]),
                    _row("Banned", stats["banned"]),
                ]
            )
            + f"\n{ui.RULE}\n<i>{ui.STAR} Broadcast copies your message exactly as sent.</i>"
        )

    def panel_keyboard(self) -> dict[str, Any]:
        open_tickets = self.db.pending_feedback_count()
        return ui.inline(
            [
                [ui.btn(f"{ui.GEM} Statistics", "adm:stats"), ui.btn(f"{ui.FLAIR} Broadcast", "adm:bc")],
                [
                    ui.btn(f"{ui.FACET} Find user", "adm:find"),
                    ui.btn(f"{ui.DIAMOND} Inbox ({open_tickets})", "adm:inbox"),
                ],
                [ui.btn("↻ Refresh", "adm:home")],
            ]
        )

    def stats_text(self) -> str:
        stats = self.db.stats()
        rows = "\n".join(
            [
                _row("Users", stats["users"]),
                _row("New today", stats["new_today"]),
                _row("Active 24h", stats["active_day"]),
                _row("Active 7d", stats["active_week"]),
                _row("Texts styled", stats["conversions"]),
                _row("Saved styles", stats["favorites"]),
                _row("Open tickets", stats["feedback_open"]),
                _row("Broadcasts", stats["broadcasts"]),
                _row("Banned", stats["banned"]),
            ]
        )
        top = self.db.top_styles(5)
        top_text = (
            "\n".join(f"{index:02d}  {ui.esc(t['name'])} — {t['uses']}" for index, t in enumerate(top, 1))
            if top
            else "No style usage recorded yet."
        )
        return (
            f"{ui.GEM} <b>STATISTICS</b>\n<i>Live from the studio database</i>\n{ui.RULE}\n"
            f"{rows}\n\n{ui.STAR} <b>Top styles</b>\n{top_text}"
        )

    async def open_panel(self, chat_id: int, user: dict[str, Any], message_id: int | None) -> None:
        if not self.cfg.is_admin(int(user["id"])):
            await self.api.send_message(chat_id, "Admins only.")
            return
        await self.bot.show(
            chat_id, message_id, self.panel_text(int(user["id"])), self.panel_keyboard()
        )

    # ---- callbacks -------------------------------------------------------
    async def handle_callback(
        self,
        cb: dict[str, Any],
        user: dict[str, Any],
        data: str,
        chat_id: int,
        message_id: int | None,
    ) -> tuple[str, bool] | None:
        admin_id = int(user["id"])
        _, action, *args = data.split(":")
        show = self.bot.show

        if action == "home":
            await show(chat_id, message_id, self.panel_text(admin_id), self.panel_keyboard())
        elif action == "stats":
            await show(
                chat_id,
                message_id,
                self.stats_text(),
                ui.inline([[ui.btn("↻ Refresh", "adm:stats"), ui.btn("← Back", "adm:home")]]),
            )
        elif action == "bc":
            self.db.set_state(admin_id, "admin:broadcast")
            await show(
                chat_id,
                message_id,
                f"{ui.FLAIR} <b>BROADCAST</b>\n{ui.RULE}\n"
                "Send the message you want every user to receive. Text, photo, video and "
                "forwarded posts all work — the bot copies your message exactly as it is.\n\n"
                f"Recipients   <b>{len(self.db.all_user_ids())}</b>",
                ui.inline([[ui.btn(f"{ui.MARK} Cancel", "adm:home")]]),
            )
        elif action == "bcsend":
            return await self.run_broadcast(admin_id, chat_id)
        elif action == "find":
            self.db.set_state(admin_id, "admin:lookup")
            await show(
                chat_id,
                message_id,
                f"{ui.FACET} <b>FIND USER</b>\n{ui.RULE}\nSend a numeric user ID or an @username.",
                ui.inline([[ui.btn(f"{ui.MARK} Cancel", "adm:home")]]),
            )
        elif action in {"ban", "unban"}:
            target = _argument(args, 0)
            if target is None:
                return None
            banned = action == "ban"
            self.db.set_banned(target, banned)
            if banned:
                await self.api.send_message(target, ui.banned_text())
            else:
                await self.api.send_message(
                    target, "Your access to the studio has been restored. Send any text to style it."
                )
            await show(chat_id, message_id, *self.user_card(target))
            return (f"User {target} {'banned' if banned else 'unbanned'}", False)
        elif action == "inbox":
            await show(chat_id, message_id, *self.inbox_view())
        elif action == "fb":
            ticket_id = _argument(args, 0)
            if ticket_id is None:
                return None
            await show(chat_id, message_id, *self.ticket_view(ticket_id))
        elif action == "fr":
            ticket_id = _argument(args, 0)
            if ticket_id is None:
                return None
            self.db.set_state(admin_id, f"admin:reply:{ticket_id}")
            await show(
                chat_id,
                message_id,
                f"{ui.FLAIR} <b>REPLY TO TICKET #{ticket_id}</b>\n{ui.RULE}\n"
                "Send the reply. It is delivered to the user as a normal message.",
                ui.inline([[ui.btn(f"{ui.MARK} Cancel", "adm:home")]]),
            )
        elif action == "fc":
            ticket_id = _argument(args, 0)
            if ticket_id is None:
                return None
            self.db.close_feedback(ticket_id)
            await show(chat_id, message_id, *self.inbox_view())
            return ("Ticket closed", False)
        return None

    # ---- input -----------------------------------------------------------
    def _input_handler(self, state: str) -> InputHandler | None:
        """Panel steps wait for one incoming message; each step reads it its own way."""
        if state.startswith("admin:reply:"):
            return self._handle_reply
        return {
            "admin:broadcast": self._handle_broadcast,
            "admin:lookup": self._handle_lookup,
        }.get(state)

    async def handle_input(self, msg: dict[str, Any], user: dict[str, Any]) -> None:
        chat_id = (msg.get("chat") or {}).get("id")
        state = user.get("state") or ""
        text = (msg.get("text") or msg.get("caption") or "").strip()
        handler = self._input_handler(state)
        if handler is None:
            self.db.set_state(int(user["id"]), None)
            await self.open_panel(chat_id, user, None)
            return
        await handler(msg, user, text)

    async def _handle_broadcast(
        self, msg: dict[str, Any], user: dict[str, Any], text: str
    ) -> None:
        chat_id = (msg.get("chat") or {}).get("id")
        admin_id = int(user["id"])
        self.db.set_state(
            admin_id,
            "admin:broadcast",
            json.dumps({"chat_id": chat_id, "message_id": msg.get("message_id")}),
        )
        recipients = len(self.db.all_user_ids())
        preview = ui.clip(text, 120) or "Media message"
        await self.api.send_message(
            chat_id,
            f"{ui.STAR} <b>CONFIRM BROADCAST</b>\n{ui.RULE}\n"
            f"Recipients   <b>{recipients}</b>\n"
            f"Preview      {ui.esc(preview)}\n\n"
            "This cannot be undone.",
            ui.inline(
                [
                    [
                        ui.btn(f"{ui.MAIL} Send to {recipients}", "adm:bcsend"),
                        ui.btn(f"{ui.MARK} Cancel", "adm:home"),
                    ]
                ]
            ),
        )

    async def _handle_lookup(
        self, msg: dict[str, Any], user: dict[str, Any], text: str
    ) -> None:
        chat_id = (msg.get("chat") or {}).get("id")
        self.db.set_state(int(user["id"]), None)
        found = self.db.find_user(text)
        if not found:
            await self.api.send_message(
                chat_id,
                "No user matches that ID or username.",
                ui.inline([[ui.btn("← Back", "adm:home")]]),
            )
            return
        await self.api.send_message(chat_id, *self.user_card(int(found["id"])))

    async def _handle_reply(
        self, msg: dict[str, Any], user: dict[str, Any], text: str
    ) -> None:
        chat_id = (msg.get("chat") or {}).get("id")
        state = user.get("state") or ""
        ticket_id = _argument(state.rsplit(":", 1), 1)
        self.db.set_state(int(user["id"]), None)
        if ticket_id is None:
            await self.api.send_message(chat_id, "That ticket no longer exists.")
            return
        ticket = self.db.get_feedback(ticket_id)
        if not ticket:
            await self.api.send_message(chat_id, "That ticket no longer exists.")
            return
        delivered = True
        try:
            await self.api.send_message(
                int(ticket["user_id"]),
                f"<b>SUPPORT REPLY</b>\n<i>Ticket #{ticket_id}</i>\n{ui.RULE}\n{ui.esc(text)}",
                ui.main_keyboard(False),
            )
        except TelegramError as exc:
            delivered = False
            log.warning("reply to %s failed: %s", ticket["user_id"], exc)
        self.db.reply_feedback(ticket_id, text)
        note = "Reply delivered." if delivered else "User is unreachable — saved as answered."
        await self.api.send_message(
            chat_id,
            f"<b>TICKET #{ticket_id} CLOSED</b>\n{ui.RULE}\n{note}",
            self.panel_keyboard(),
        )

    # ---- broadcast -------------------------------------------------------
    async def run_broadcast(self, admin_id: int, chat_id: int) -> tuple[str, bool]:
        state = self.db.get_user(admin_id) or {}
        try:
            payload = json.loads(state.get("state_data") or "{}")
        except json.JSONDecodeError:
            payload = {}
        source_chat = payload.get("chat_id")
        source_message = payload.get("message_id")
        if not source_chat or not source_message:
            await self.api.send_message(chat_id, "Broadcast cancelled — send the message again.")
            self.db.set_state(admin_id, None)
            return ("Broadcast cancelled", False)

        targets = self.db.all_user_ids()
        progress = await self.api.send_message(
            chat_id, f"Broadcasting to {len(targets)} users…"
        )
        progress_id = (progress or {}).get("message_id")
        sent = failed = 0
        for index, target in enumerate(targets, start=1):
            try:
                await self.api.copy_message(target, int(source_chat), int(source_message))
                sent += 1
            except TelegramError as exc:
                if exc.retry_after:
                    await asyncio.sleep(exc.retry_after + 0.5)
                    try:
                        await self.api.copy_message(target, int(source_chat), int(source_message))
                        sent += 1
                    except TelegramError:
                        failed += 1
                else:
                    failed += 1
            if progress_id and index % 20 == 0:
                await self.api.edit_message(
                    chat_id, int(progress_id), f"Broadcasting… {index}/{len(targets)}"
                )
        self.db.add_broadcast(admin_id, sent, failed)
        self.db.set_state(admin_id, None)
        summary = (
            f"<b>BROADCAST COMPLETE</b>\n{ui.RULE}\n"
            f"{_row('Delivered', sent)}\n{_row('Failed', failed)}\n"
            f"{_row('Total', len(targets))}"
        )
        if progress_id:
            await self.api.edit_message(chat_id, int(progress_id), summary, self.panel_keyboard())
        else:  # pragma: no cover
            await self.api.send_message(chat_id, summary, self.panel_keyboard())
        return (f"Delivered to {sent} users", False)

    # ---- support ---------------------------------------------------------
    def user_card(self, target: int) -> tuple[str, dict[str, Any]]:
        found = self.db.get_user(target)
        if not found:
            return (
                f"{ui.DIAMOND} <b>USER CARD</b>\n{ui.RULE}\nNo record for <code>{target}</code>.",
                ui.inline([[ui.btn("← Back", "adm:home")]]),
            )
        status = "Banned" if found["is_banned"] else "Active"
        text = (
            f"{ui.DIAMOND} <b>USER CARD</b>\n<i>ID {found['id']}</i>\n{ui.RULE}\n"
            f"{_row('ID', found['id'])}\n"
            f"{_row('Username', '@' + found['username'] if found['username'] else '—')}\n"
            f"{_row('Name', ui.clip(found['first_name'] or '—', 18))}\n"
            f"{_row('Joined', ui.ago(found['created_at']))}\n"
            f"{_row('Last seen', ui.ago(found['last_seen']))}\n"
            f"{_row('Texts styled', found['conversions'])}\n"
            f"{_row('Favorites', self.db.favorites_count(target))}\n"
            f"{_row('Status', status)}"
        )
        toggle = (
            ui.btn(f"{ui.STAR} Unban", f"adm:unban:{target}")
            if found["is_banned"]
            else ui.btn(f"{ui.MARK} Ban", f"adm:ban:{target}")
        )
        return text, ui.inline([[toggle, ui.btn("← Back", "adm:home")]])

    def inbox_view(self) -> tuple[str, dict[str, Any]]:
        tickets = self.db.pending_feedback(5)
        total = self.db.pending_feedback_count()
        if not tickets:
            return (
                f"{ui.MAIL} <b>SUPPORT INBOX</b>\n{ui.RULE}\nNo open tickets.",
                ui.inline([[ui.btn("↻ Refresh", "adm:inbox"), ui.btn("← Back", "adm:home")]]),
            )
        lines = [f"{ui.MAIL} <b>SUPPORT INBOX</b>\n<i>{total} open</i>\n{ui.RULE}"]
        for ticket in tickets:
            lines.append(
                f"{ui.DIAMOND} <b>#{ticket['id']}</b> · user <code>{ticket['user_id']}</code> · {ui.ago(ticket['created_at'])}\n"
                f"{ui.esc(ui.clip(ticket['text'], 90))}"
            )
        rows = [[ui.btn(f"Open #{ticket['id']}", f"adm:fb:{ticket['id']}")] for ticket in tickets]
        rows.append([ui.btn("↻ Refresh", "adm:inbox"), ui.btn("← Back", "adm:home")])
        return "\n\n".join(lines), ui.inline(rows)

    def ticket_view(self, ticket_id: int) -> tuple[str, dict[str, Any]]:
        ticket = self.db.get_feedback(ticket_id)
        if not ticket:
            return (
                f"{ui.DIAMOND} <b>TICKET #{ticket_id}</b>\n{ui.RULE}\nNot found.",
                ui.inline([[ui.btn("← Inbox", "adm:inbox")]]),
            )
        user = self.db.get_user(int(ticket["user_id"])) or {}
        handle = f"@{user['username']}" if user.get("username") else "—"
        text = (
            f"{ui.DIAMOND} <b>TICKET #{ticket_id}</b>\n<i>{ticket['status'].upper()}</i>\n{ui.RULE}\n"
            f"{_row('User', ticket['user_id'])}\n"
            f"{_row('Username', handle)}\n"
            f"{_row('Opened', ui.ago(ticket['created_at']))}\n\n"
            f"{ui.esc(ticket['text'])}"
        )
        rows = []
        if ticket["status"] == "open":
            rows.append(
                [
                    ui.btn("↩ Reply", f"adm:fr:{ticket_id}"),
                    ui.btn(f"{ui.STAR} Close", f"adm:fc:{ticket_id}"),
                ]
            )
        rows.append([ui.btn("← Inbox", "adm:inbox")])
        return text, ui.inline(rows)

    async def notify_feedback(self, feedback_id: int) -> None:
        ticket = self.db.get_feedback(feedback_id)
        if not ticket:
            return
        user = self.db.get_user(int(ticket["user_id"])) or {}
        handle = f"@{user['username']}" if user.get("username") else str(ticket["user_id"])
        body = (
            f"{ui.FLAIR} <b>NEW SUPPORT TICKET</b>\n<i>#{feedback_id} · {ui.esc(handle)}</i>\n{ui.RULE}\n"
            f"{ui.esc(ui.clip(ticket['text'], 900))}"
        )
        for admin_id in self.cfg.admin_ids:
            try:
                await self.api.send_message(
                    admin_id,
                    body,
                    ui.inline([[ui.btn(f"{ui.DIAMOND} Open #{feedback_id}", f"adm:fb:{feedback_id}")]]),
                )
            except TelegramError as exc:
                log.warning("admin notify %s failed: %s", admin_id, exc)
