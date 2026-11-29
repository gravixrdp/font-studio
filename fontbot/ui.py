"""Every user-facing string and keyboard lives here, in English only.

The visual language is typographic on purpose: geometric glyphs and heavy
rules instead of playful emoji, so every screen reads like a designed product.
"""

from __future__ import annotations

import html
import re
import time
from typing import Any

from .fonts import STYLE_COUNT, Style, apply_style, page_count, style_slice

# ---- design tokens -------------------------------------------------------
STAR = "✦"
STAR_OPEN = "✧"
DIAMOND = "◈"
GEM = "❖"
FACET = "⟡"
CLOCK = "◷"
GEAR = "⚙"
MAIL = "✉"
FLAIR = "❋"
CREST = "⚜"
HEX = "⬢"
BLOCK = "▰"
CIRCLE = "◎"
HASH = "⌗"
WAVE = "⌁"
COMMAND = "⌘"
ARROW = "→"
MARK = "✕"

RULE = f"{DIAMOND} ━━━━━━━━━━━━━━ {DIAMOND}"
MAX_BLOCK = 600

# reply keyboard labels — every main section sits in one place under the chat
BTN_STUDIO = f"{STAR} Style Studio"
BTN_TOOLS = f"{GEM} Text Tools"
BTN_FAVORITES = f"{DIAMOND} Favorites"
BTN_HISTORY = f"{CLOCK} History"
BTN_SETTINGS = f"{GEAR} Settings"
BTN_SUPPORT = f"{MAIL} Support"
BTN_HELP = f"{FLAIR} Help"
BTN_ADMIN = f"{CREST} Admin"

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
    "frames": (f"{FACET} Premium Frames", "Send the name or word you want framed."),
    "card": (f"{DIAMOND} Name Card", "Send the name you want printed on the card."),
    "fusion": (f"{STAR} Style Fusion", "Send the text you want two styles blended into."),
    "zalgo": (f"{WAVE} Glitch Text", "Send the text you want to glitch."),
    "invisible": (f"{CIRCLE} Invisible Text", "Send the text you want to make invisible."),
    "flip": (f"{HEX} Flip Text", "Send the text you want to turn upside down."),
    "smallcaps": (f"{BLOCK} Small Caps", "Send the text you want in small caps."),
    "spaced": (f"{HASH} Spaced Letters", "Send the text you want spaced out."),
    "leet": (f"{COMMAND} Hacker Text", "Send the text you want in leetspeak."),
    "morse": (f"{CLOCK} Morse Code", "Send the text you want in Morse code."),
    "count": (f"{GEM} Character Count", "Send the text you want counted."),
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
    text = f"{DIAMOND} <b>{title}</b>"
    if subtitle:
        text += f"\n<i>{subtitle}</i>"
    return f"{text}\n{RULE}"


def page_dots(page: int, pages: int) -> str:
    if pages <= 1:
        return ""
    shown = pages if pages <= 12 else 12
    return "".join("●" if index == page else "○" for index in range(shown))


def start_text(name: str | None, is_admin: bool) -> str:
    hello = f", {esc(name)}" if name else ""
    admin_line = f"\n{CREST} Admin panel — /admin" if is_admin else ""
    return (
        f"{STAR} <b>FONT STUDIO</b>\n"
        f"<i>Premium text design for Telegram</i>\n{RULE}\n"
        f"Welcome{hello}. Send a word, a name or a caption and it returns in "
        f"{STYLE_COUNT} designed fonts — cursive, gothic, circled, wide, glitch and more.\n\n"
        f"<b>THE COLLECTION</b>\n"
        f"{FACET}  {STYLE_COUNT} designed fonts, four per page\n"
        f"{GEM}  {len(TOOLS)} text tools — frames, name cards, fusion\n"
        f"{DIAMOND}  Favorites, history and one-tap export\n\n"
        f"<b>THREE STEPS</b>\n"
        f"01  Send your text\n"
        f"02  Flip through the style pages\n"
        f"03  Tap a styled line to copy it\n\n"
        f"<i>{STAR_OPEN} Every section sits in one keyboard below the chat · /help</i>"
        f"{admin_line}"
    )


def studio_prompt(max_input: int) -> str:
    return (
        header("STYLE STUDIO", f"Step 01 · up to {max_input} characters")
        + "\nSend the text you want designed. Emojis, numbers and punctuation "
        "stay exactly as they are.\n\n"
        f"{FACET}  Four styles per page\n"
        f"{GEM}  Tap any blocked line to copy it\n"
        f"{STAR}  Spotlight shows one random style in full size\n\n"
        "<i>Send /cancel to leave the studio.</i>"
    )


def preview_text(source: str, page: int, per_page: int) -> str:
    pages = page_count(per_page)
    blocks = [
        header("STYLE PREVIEW", f"“{esc(clip(source, 60))}” · {len(source)} characters")
    ]
    for number, style in style_slice(page, per_page):
        styled = style.apply(source)
        if len(styled) > MAX_BLOCK:
            styled = styled[:MAX_BLOCK] + "…"
        blocks.append(f"{DIAMOND} <b>{number:02d} · {style.name}</b>\n<code>{esc(styled)}</code>")
    dots = page_dots(page, pages)
    blocks.append(
        f"<i>Page {page + 1} of {pages}</i>  {dots}\n"
        f"<i>{FACET} Tap a blocked line to copy it.</i>"
    )
    return "\n\n".join(blocks)


def preview_keyboard(conversion_id: int, page: int, per_page: int) -> dict[str, Any]:
    pages = page_count(per_page)
    nav: list[dict[str, str]] = []
    if page > 0:
        nav.append(btn("← Prev", f"pg:{conversion_id}:{page - 1}"))
    nav.append(btn(f"{page + 1} / {pages}", "noop"))
    if page < pages - 1:
        nav.append(btn("Next →", f"pg:{conversion_id}:{page + 1}"))
    rows = [
        nav,
        [
            btn(f"{DIAMOND} Save page", f"sv:{conversion_id}:{page}"),
            btn("↓ Export .txt", f"xp:{conversion_id}"),
        ],
        [btn(f"{STAR} Spotlight", f"sp:{conversion_id}:{page}")],
    ]
    return inline(rows)


def library_text(page: int, per_page: int) -> str:
    pages = page_count(per_page)
    blocks = [header("FONT LIBRARY", f"{STYLE_COUNT} styles · page {page + 1} of {pages}")]
    for number, style in style_slice(page, per_page):
        blocks.append(
            f"{DIAMOND} <b>{number:02d} · {style.name}</b>\n<code>{esc(style.apply('Style Me'))}</code>"
        )
    blocks.append(f"<i>{page_dots(page, pages)}  send any text to see it in your words.</i>")
    return "\n\n".join(blocks)


def library_keyboard(page: int, per_page: int) -> dict[str, Any]:
    pages = page_count(per_page)
    nav: list[dict[str, str]] = []
    if page > 0:
        nav.append(btn("← Prev", f"lb:{page - 1}"))
    nav.append(btn(f"{page + 1} / {pages}", "noop"))
    if page < pages - 1:
        nav.append(btn("Next →", f"lb:{page + 1}"))
    return inline([nav, [btn(f"{STAR} Try with my text", "th:studio")]])


def tools_text() -> str:
    return (
        header("TEXT TOOLS", f"{len(TOOLS)} instruments for names, bios and captions")
        + f"\n{FACET}  Premium Frames — eight luxury borders\n"
        f"{DIAMOND}  Name Card — a designed card for your profile\n"
        f"{STAR}  Style Fusion — two fonts blended into one\n\n"
        f"<i>Pick a tool, send your text, copy the result.</i>"
    )


def tools_keyboard() -> dict[str, Any]:
    labels = list(TOOLS.items())
    rows: list[list[dict[str, str]]] = []
    for index in range(0, len(labels), 2):
        rows.append([btn(label, f"tl:{key}") for key, (label, _) in labels[index : index + 2]])
    rows.append([btn(f"{STAR_OPEN} Random style", "tl:random")])
    return inline(rows)


def tool_prompt(key: str) -> str:
    label, prompt = TOOLS.get(key, ("Tool", "Send the text you want converted."))
    return (
        header(label.upper(), prompt)
        + f"\n<i>{STAR} The result arrives as a tap-to-copy block.</i>"
    )


def spotlight_text(source: str, style: Style) -> str:
    styled = style.apply(source)
    if len(styled) > MAX_BLOCK:
        styled = styled[:MAX_BLOCK] + "…"
    return (
        header("SPOTLIGHT", f"Random pick · {style.name}")
        + f"\n<code>{esc(styled)}</code>\n\n"
        f"<i>{STAR} Tap the block to copy it · {len(source)} characters styled</i>"
    )


def spotlight_keyboard(conversion_id: int, style_key: str, page: int) -> dict[str, Any]:
    return inline(
        [
            [btn(f"{DIAMOND} Save this style", f"fs:{conversion_id}:{style_key}")],
            [
                btn(f"{STAR} Another", f"sp:{conversion_id}:{page}"),
                btn("← Back", f"pg:{conversion_id}:{page}"),
            ],
        ]
    )


def favorites_text(items: list[dict[str, Any]], page: int, total: int) -> str:
    if not items:
        return (
            header("FAVORITES", "Nothing saved yet")
            + "\nStyle a text, then press <b>Save page</b> to keep it here."
        )
    blocks = [header("FAVORITES", f"{total} saved · page {page + 1}")]
    for item in items:
        name = _style_name(item["style_key"])
        styled = apply_style(item["style_key"], item["text"])
        if len(styled) > 200:
            styled = styled[:200] + "…"
        blocks.append(
            f"{DIAMOND} <b>{esc(name)}</b>\n<code>{esc(styled)}</code>\n"
            f"<i>{esc(clip(item['text'], 40))} · {ago(item['created_at'])}</i>"
        )
    return "\n\n".join(blocks)


def _style_name(key: str) -> str:
    from .fonts import style as get_style

    found = get_style(key)
    return found.name if found else key


def favorites_keyboard(items: list[dict[str, Any]], page: int, per_page: int, total: int) -> dict[str, Any]:
    rows: list[list[dict[str, str]]] = []
    for item in items:
        rows.append(
            [
                btn("↻ Style again", f"fu:{item['id']}"),
                btn(f"{MARK} Delete", f"fd:{item['id']}"),
            ]
        )
    pages = max(1, (total + per_page - 1) // per_page)
    if pages > 1:
        nav: list[dict[str, str]] = []
        if page > 0:
            nav.append(btn("← Prev", f"fl:{page - 1}"))
        nav.append(btn(f"{page + 1} / {pages}", "noop"))
        if page < pages - 1:
            nav.append(btn("Next →", f"fl:{page + 1}"))
        rows.append(nav)
    if not items:
        rows.append([btn(f"{STAR} Open Style Studio", "th:studio")])
    return inline(rows)


def history_text(items: list[dict[str, Any]], enabled: bool) -> str:
    if not enabled:
        return (
            header("HISTORY", "History is off")
            + "\nTurn on <b>Keep history</b> in Settings to reuse your last texts."
        )
    if not items:
        return (
            header("HISTORY", "Nothing here yet")
            + "\nYour last ten styled texts will appear here."
        )
    blocks = [header("HISTORY", f"Last {len(items)} texts")]
    for index, item in enumerate(items, start=1):
        blocks.append(
            f"{DIAMOND} {index:02d} · {esc(clip(item['text'], 48))}\n<i>{ago(item['created_at'])}</i>"
        )
    blocks.append("<i>Tap a text below to style it again.</i>")
    return "\n\n".join(blocks)


def history_keyboard(items: list[dict[str, Any]]) -> dict[str, Any]:
    rows = [[btn(f"↻ {clip(item['text'], 28)}", f"hg:{item['id']}")] for item in items]
    return inline(rows) if rows else inline([[btn(f"{STAR} Open Style Studio", "th:studio")]])


def settings_text(user: dict[str, Any], per_page: int) -> str:
    auto = "ON" if user.get("auto_convert") else "OFF"
    hist = "ON" if user.get("save_history") else "OFF"
    return (
        header("SETTINGS", f"Account {user['id']}")
        + "\n"
        f"Automatic styling    <b>{auto}</b>\n"
        f"Keep history         <b>{hist}</b>\n"
        f"Styles per page      <b>{per_page}</b>\n"
        f"Font library         <b>{STYLE_COUNT} styles</b>\n"
        f"Text tools           <b>{len(TOOLS)}</b>\n"
        f"Member since         <b>{ago(user['created_at'])}</b>\n"
        f"Texts styled         <b>{user.get('conversions', 0)}</b>\n"
        f"{RULE}\n"
        "<i>Automatic styling turns every plain message into a preview.</i>"
    )


def settings_keyboard(user: dict[str, Any]) -> dict[str, Any]:
    auto = "◉ Auto-style: ON" if user.get("auto_convert") else "○ Auto-style: OFF"
    hist = "◉ History: ON" if user.get("save_history") else "○ History: OFF"
    return inline(
        [
            [btn(auto, "st:auto"), btn(hist, "st:history")],
            [btn(f"{MARK} Delete my data", "del:ask")],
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
        header("HELP", "Everything the studio can do")
        + "\n<b>Styling</b>\n"
        f"Send any text and you get {STYLE_COUNT} styles, four per page. "
        "Tap a styled line to copy it. Spotlight shows one random style in full size.\n\n"
        "<b>Commands</b>\n"
        "/studio — open the style studio\n"
        "/font &lt;text&gt; — style a text in one command\n"
        "/styles — browse the full font library\n"
        "/card — a designed name card from your profile\n"
        "/favorites — your saved styles\n"
        "/history — your last ten texts\n"
        "/tools — frames, name cards, fusion and more\n"
        "/settings — preferences and data\n"
        "/support — message the owner\n"
        "/id — show your Telegram ID\n"
        "/cancel — cancel the current step\n"
        f"/help — this list{admin}\n\n"
        "<b>Good to know</b>\n"
        f"{FACET}  Texts are capped at 280 characters.\n"
        f"{FACET}  Glitch styles add combining marks; some apps render them differently.\n"
        f"{FACET}  Every button sits in one keyboard below the chat."
    )


def error_text() -> str:
    return "Something went wrong on my side. Please try again in a moment."


def banned_text() -> str:
    return "This account is restricted and cannot use the studio. Contact the owner through /support."


def rate_text() -> str:
    return "Slow down a little — you are sending texts faster than I can style them."
