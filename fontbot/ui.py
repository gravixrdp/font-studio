"""Every user-facing string and keyboard lives here, in English only."""

from __future__ import annotations

import html
import re
import time
from typing import Any

from .fonts import STYLE_COUNT, Style, page_count, style_slice, apply_style

RULE = "──────────"
MAX_BLOCK = 600

# reply keyboard labels — every main section sits in one place under the chat
BTN_STUDIO = "✨ Style Studio"
BTN_TOOLS = "🧰 Text Tools"
BTN_FAVORITES = "⭐ Favorites"
BTN_HISTORY = "🕘 History"
BTN_SETTINGS = "⚙️ Settings"
BTN_SUPPORT = "💬 Support"
BTN_HELP = "ℹ️ Help"
BTN_ADMIN = "🛡 Admin"

MENU_ROUTES = {
    BTN_STUDIO: "studio",
    BTN_TOOLS: "tools",
    BTN_FAVORITES: "favorites",
    BTN_HISTORY: "history",
    BTN_SETTINGS: "settings",
    BTN_SUPPORT: "support",
    BTN_HELP: "help",
    BTN_ADMIN: "admin",
}

# Typed aliases only for phrases nobody would want to style as text.
ALIAS_ROUTES = {
    "style studio": "studio",
    "text tools": "tools",
    "admin panel": "admin",
    "help": "help",
}


def route_for(text: str) -> str | None:
    stripped = text.strip()
    if stripped in MENU_ROUTES:
        return MENU_ROUTES[stripped]
    key = " ".join(re.sub(r"[^a-z ]+", " ", stripped.lower()).split())
    return ALIAS_ROUTES.get(key)

TOOLS: dict[str, tuple[str, str]] = {
    "invisible": ("👻 Invisible Text", "Send the text you want to make invisible."),
    "zalgo": ("🌪 Glitch Text", "Send the text you want to glitch."),
    "flip": ("🙃 Flip Text", "Send the text you want to turn upside down."),
    "spaced": ("🔠 Spaced Letters", "Send the text you want spaced out."),
    "smallcaps": ("🅰 Small Caps", "Send the text you want in small caps."),
    "leet": ("👾 Hacker Text", "Send the text you want in leetspeak."),
    "morse": ("📡 Morse Code", "Send the text you want in Morse code."),
    "count": ("🔢 Character Count", "Send the text you want counted."),
}


def esc(value: str) -> str:
    return html.escape(value, quote=False)


def clip(value: str, limit: int) -> str:
    value = value.replace("\n", " ").strip()
    return value if len(value) <= limit else value[: limit - 1] + "…"


def ago(timestamp: int) -> str:
    delta = max(0, int(time.time()) - int(timestamp))
    if delta < 60:
        return "just now"
    if delta < 3600:
        return f"{delta // 60} min ago"
    if delta < 86400:
        return f"{delta // 3600} h ago"
    return f"{delta // 86400} d ago"


def btn(text: str, data: str) -> dict[str, str]:
    if len(data.encode()) > 64:
        data = data[:64]
    return {"text": text, "callback_data": data}


def inline(rows: list[list[dict[str, str]]]) -> dict[str, Any]:
    return {"inline_keyboard": rows}


def main_keyboard(is_admin: bool) -> dict[str, Any]:
    rows = [
        [BTN_STUDIO, BTN_TOOLS],
        [BTN_FAVORITES, BTN_HISTORY],
        [BTN_SETTINGS, BTN_SUPPORT],
        [BTN_HELP],
    ]
    if is_admin:
        rows[3].append(BTN_ADMIN)
    return {
        "keyboard": [[{"text": label} for label in row] for row in rows],
        "resize_keyboard": True,
        "is_persistent": True,
    }


def header(title: str, subtitle: str | None = None) -> str:
    text = f"<b>{title}</b>"
    if subtitle:
        text += f"\n<i>{subtitle}</i>"
    return f"{text}\n{RULE}"


def start_text(name: str | None, is_admin: bool) -> str:
    hello = f", {esc(name)}" if name else ""
    admin_line = f"\n{BUTTON_HINT_ADMIN}" if is_admin else ""
    return (
        f"<b>FONT STUDIO</b>\n"
        f"<i>Premium text styling for Telegram</i>\n{RULE}\n"
        f"Welcome{hello}. Send a word, a name or a caption and I will rewrite it in "
        f"{STYLE_COUNT} designed fonts — cursive, gothic, circled, inverted and more.\n\n"
        f"<b>Three steps</b>\n"
        f"01  Send your text\n"
        f"02  Flip through the style pages\n"
        f"03  Tap a styled line to copy it\n\n"
        f"All {STYLE_COUNT} styles are unlocked. Commands: /help{admin_line}"
    )


BUTTON_HINT_ADMIN = "Admin panel: /admin"


def studio_prompt(max_input: int) -> str:
    return (
        header("STYLE STUDIO", f"Send the text you want styled — up to {max_input} characters")
        + "\nEmojis, numbers and punctuation stay as they are.\n\n"
        "<i>Press any section below to leave the studio.</i>"
    )


def preview_text(source: str, page: int, per_page: int) -> str:
    pages = page_count(per_page)
    blocks = [f"<b>STYLE PREVIEW</b>\n<i>“{esc(clip(source, 60))}” · {len(source)} characters</i>\n{RULE}"]
    for number, style in style_slice(page, per_page):
        styled = style.apply(source)
        if len(styled) > MAX_BLOCK:
            styled = styled[:MAX_BLOCK] + "…"
        blocks.append(f"<b>{number:02d} · {style.name}</b>\n<code>{esc(styled)}</code>")
    blocks.append(f"<i>Page {page + 1} of {pages} · tap a styled line to copy it.</i>")
    return "\n\n".join(blocks)


def preview_keyboard(conversion_id: int, page: int, per_page: int) -> dict[str, Any]:
    pages = page_count(per_page)
    nav: list[dict[str, str]] = []
    if page > 0:
        nav.append(btn("◀ Prev", f"pg:{conversion_id}:{page - 1}"))
    nav.append(btn(f"{page + 1} / {pages}", "noop"))
    if page < pages - 1:
        nav.append(btn("Next ▶", f"pg:{conversion_id}:{page + 1}"))
    rows = [nav, [
        btn("⭐ Save page", f"sv:{conversion_id}:{page}"),
        btn("⬇ Export .txt", f"xp:{conversion_id}"),
    ]]
    return inline(rows)


def library_text(page: int, per_page: int) -> str:
    pages = page_count(per_page)
    blocks = [
        f"<b>FONT LIBRARY</b>\n<i>{STYLE_COUNT} styles · page {page + 1} of {pages}</i>\n{RULE}"
    ]
    for number, style in style_slice(page, per_page):
        blocks.append(f"<b>{number:02d} · {style.name}</b>\n<code>{esc(style.apply('Style Me'))}</code>")
    blocks.append("<i>Send any text to see it in these styles.</i>")
    return "\n\n".join(blocks)


def library_keyboard(page: int, per_page: int) -> dict[str, Any]:
    pages = page_count(per_page)
    nav: list[dict[str, str]] = []
    if page > 0:
        nav.append(btn("◀ Prev", f"lb:{page - 1}"))
    nav.append(btn(f"{page + 1} / {pages}", "noop"))
    if page < pages - 1:
        nav.append(btn("Next ▶", f"lb:{page + 1}"))
    return inline([nav, [btn("✏️ Try with my text", "th:studio")]])


def tools_text() -> str:
    return (
        header("TEXT TOOLS", "Single-purpose utilities for bios, names and captions")
        + "\nPick a tool, send your text, copy the result."
    )


def tools_keyboard() -> dict[str, Any]:
    labels = list(TOOLS.items())
    rows: list[list[dict[str, str]]] = []
    for index in range(0, len(labels), 2):
        rows.append([btn(label, f"tl:{key}") for key, (label, _) in labels[index : index + 2]])
    rows.append([btn("🎲 Random style", "tl:random")])
    return inline(rows)


def tool_prompt(key: str) -> str:
    label, prompt = TOOLS.get(key, ("Tool", "Send the text you want converted."))
    return header(label.upper(), prompt) + "\n<i>Result arrives as a tap-to-copy block.</i>"


def favorites_text(items: list[dict[str, Any]], page: int, total: int) -> str:
    if not items:
        return (
            header("FAVORITES", "Nothing saved yet")
            + "\nStyle a text, then press <b>Save page</b> to keep it here."
        )
    blocks = [f"<b>FAVORITES</b>\n<i>{total} saved · page {page + 1}</i>\n{RULE}"]
    for item in items:
        from .fonts import style as get_style

        s = get_style(item["style_key"])
        name = s.name if s else item["style_key"]
        styled = apply_style(item["style_key"], item["text"])
        if len(styled) > 200:
            styled = styled[:200] + "…"
        blocks.append(
            f"<b>{esc(name)}</b>\n<code>{esc(styled)}</code>\n"
            f"<i>{esc(clip(item['text'], 40))} · {ago(item['created_at'])}</i>"
        )
    return "\n\n".join(blocks)


def favorites_keyboard(items: list[dict[str, Any]], page: int, per_page: int, total: int) -> dict[str, Any]:
    rows: list[list[dict[str, str]]] = []
    for item in items:
        rows.append(
            [
                btn("↻ Style again", f"fu:{item['id']}"),
                btn("🗑 Delete", f"fd:{item['id']}"),
            ]
        )
    pages = max(1, (total + per_page - 1) // per_page)
    if pages > 1:
        nav: list[dict[str, str]] = []
        if page > 0:
            nav.append(btn("◀ Prev", f"fl:{page - 1}"))
        nav.append(btn(f"{page + 1} / {pages}", "noop"))
        if page < pages - 1:
            nav.append(btn("Next ▶", f"fl:{page + 1}"))
        rows.append(nav)
    if not items:
        rows.append([btn("✨ Open Style Studio", "th:studio")])
    return inline(rows)


def history_text(items: list[dict[str, Any]], enabled: bool) -> str:
    if not enabled:
        return (
            header("HISTORY", "History is off")
            + "\nTurn on <b>Keep history</b> in Settings to reuse your last texts."
        )
    if not items:
        return header("HISTORY", "Nothing here yet") + "\nYour last ten styled texts will appear here."
    blocks = [f"<b>HISTORY</b>\n<i>Last {len(items)} texts</i>\n{RULE}"]
    for index, item in enumerate(items, start=1):
        blocks.append(
            f"{index:02d} · {esc(clip(item['text'], 48))}\n<i>{ago(item['created_at'])}</i>"
        )
    blocks.append("<i>Tap a text below to style it again.</i>")
    return "\n\n".join(blocks)


def history_keyboard(items: list[dict[str, Any]]) -> dict[str, Any]:
    rows = [[btn(f"↻ {clip(item['text'], 28)}", f"hg:{item['id']}")] for item in items]
    return inline(rows) if rows else inline([[btn("✨ Open Style Studio", "th:studio")]])


def settings_text(user: dict[str, Any], per_page: int) -> str:
    auto = "ON" if user.get("auto_convert") else "OFF"
    hist = "ON" if user.get("save_history") else "OFF"
    return (
        f"<b>SETTINGS</b>\n<i>Account {user['id']}</i>\n{RULE}\n"
        f"Automatic styling    <b>{auto}</b>\n"
        f"Keep history         <b>{hist}</b>\n"
        f"Styles per page      <b>{per_page}</b>\n"
        f"Font library         <b>{STYLE_COUNT} styles</b>\n"
        f"Member since         <b>{ago(user['created_at'])}</b>\n"
        f"Texts styled         <b>{user.get('conversions', 0)}</b>\n{RULE}\n"
        "<i>Automatic styling turns every plain message into a preview.</i>"
    )


def settings_keyboard(user: dict[str, Any]) -> dict[str, Any]:
    auto = "🟢 Auto-style: ON" if user.get("auto_convert") else "⚪️ Auto-style: OFF"
    hist = "🟢 History: ON" if user.get("save_history") else "⚪️ History: OFF"
    return inline(
        [
            [btn(auto, "st:auto"), btn(hist, "st:history")],
            [btn("🗑 Delete my data", "del:ask")],
        ]
    )


def support_text() -> str:
    return (
        header("SUPPORT", "Talk to the studio owner")
        + "\nWrite your question, bug report or idea and send it here. "
        "It reaches the owner directly and the reply arrives in this chat.\n\n"
        "<i>Send /cancel to leave without sending.</i>"
    )


def support_sent_text(ticket: int) -> str:
    return (
        header("MESSAGE SENT", f"Ticket #{ticket}")
        + "\nThanks — the owner has your message. Replies show up here as normal chat messages."
    )


def help_text(is_admin: bool) -> str:
    admin = "\n/admin — open the admin panel" if is_admin else ""
    return (
        f"<b>HELP</b>\n<i>Everything the studio can do</i>\n{RULE}\n"
        "<b>Styling</b>\n"
        f"Send any text and you get {STYLE_COUNT} styles, four per page. "
        "Tap a styled line to copy it.\n\n"
        "<b>Commands</b>\n"
        "/studio — open the style studio\n"
        "/font &lt;text&gt; — style a text in one command\n"
        "/styles — browse the full font library\n"
        "/favorites — your saved styles\n"
        "/history — your last ten texts\n"
        "/tools — extra text utilities\n"
        "/settings — preferences and data\n"
        "/support — message the owner\n"
        "/id — show your Telegram ID\n"
        "/cancel — cancel the current step\n"
        f"/help — this list{admin}\n\n"
        "<b>Good to know</b>\n"
        f"• Texts are capped at 280 characters.\n"
        "• Glitch styles add combining marks; some apps render them differently.\n"
        "• Every button sits in one keyboard below the chat."
    )


def error_text() -> str:
    return "Something went wrong on my side. Please try again in a moment."


def banned_text() -> str:
    return "This account is restricted and cannot use the studio. Contact the owner through /support."


def rate_text() -> str:
    return "Slow down a little — you are sending texts faster than I can style them."
