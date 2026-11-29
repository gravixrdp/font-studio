"""The utilities behind the Text Tools screen."""

from __future__ import annotations

import random

from .fonts import STYLES, apply_style
from .ui import DIAMOND, FACET, RULE, STAR, clip, esc

MORSE = {
    "a": ".-", "b": "-...", "c": "-.-.", "d": "-..", "e": ".", "f": "..-.", "g": "--.",
    "h": "....", "i": "..", "j": ".---", "k": "-.-", "l": ".-..", "m": "--", "n": "-.",
    "o": "---", "p": ".--.", "q": "--.-", "r": ".-.", "s": "...", "t": "-", "u": "..-",
    "v": "...-", "w": ".--", "x": "-..-", "y": "-.--", "z": "--..",
    "0": "-----", "1": ".----", "2": "..---", "3": "...--", "4": "....-", "5": ".....",
    "6": "-....", "7": "--...", "8": "---..", "9": "----.",
    ".": ".-.-.-", ",": "--..--", "?": "..--..", "!": "-.-.--", "-": "-....-",
    "/": "-..-.", "@": ".--.-.", ":": "---...", "'": ".----.", "(": "-.--.", ")": "-.--.-",
}

# name, opening, closing, style the inside in bold script?
FRAMES: list[tuple[str, str, str, bool]] = [
    ("Ornate", "꧁", "꧂", True),
    ("Facet", "⟡ ", " ⟡", False),
    ("Bracket", "「", "」", False),
    ("Hex", "⬢ ", " ⬢", False),
    ("Star", "✧ ", " ✧", False),
    ("Block", "▰ ", " ▰", False),
    ("Chevron", "❰ ", " ❱", False),
    ("Rune", "⫷ ", " ⫸", False),
]

FUSIONS: list[tuple[str, str]] = [
    ("Cursive × Airy", "script+spaced"),
    ("Gothic × Glitch", "fraktur+zalgo_light"),
    ("Bold × Ruled", "bold_sans+underline"),
    ("Facet × Script", "frame+bold_script"),
]


def to_morse(text: str) -> str:
    words = []
    for word in text.split():
        letters = [MORSE.get(ch.lower(), ch) for ch in word]
        words.append(" ".join(letters))
    return " / ".join(words)


def morse_body(text: str) -> str:
    return f"<code>{esc(to_morse(text))}</code>"


def flip_body(text: str) -> str:
    return f"<code>{esc(apply_style('upsidedown', text))}</code>"


def count_body(text: str) -> str:
    characters = len(text)
    compact = len(text.replace(" ", "").replace("\n", ""))
    words = len(text.split())
    lines = text.count("\n") + 1
    capacity = characters / 4096 * 100
    return (
        f"Characters          <b>{characters}</b>\n"
        f"Without spaces      <b>{compact}</b>\n"
        f"Words               <b>{words}</b>\n"
        f"Lines               <b>{lines}</b>\n"
        f"Telegram message    <b>{capacity:.1f}% of 4096</b>"
    )


def random_body(text: str) -> str:
    style = random.choice(STYLES)
    return f"<b>{esc(style.name)}</b>\n<code>{esc(clip(style.apply(text), 600))}</code>"


def simple_body(key: str, text: str) -> str:
    return f"<code>{esc(clip(apply_style(key, text), 600))}</code>"


def frames_body(text: str) -> str:
    blocks = []
    for name, left, right, script in FRAMES:
        inner = apply_style("bold_script", text) if script else text
        blocks.append(f"{FACET} <b>{name}</b>\n<code>{esc(left + inner + right)}</code>")
    return "\n\n".join(blocks)


def _card(label: str, body: str) -> str:
    return f"{DIAMOND} <b>{label}</b>\n<code>{esc(body)}</code>"


def card_body(name: str, handle: str | None = None) -> str:
    name = clip(name, 28) or "Your Name"
    handle_line = f"@{handle}" if handle else ""
    spaced = " ".join(name.upper().split())
    minimal = f"✦  {name}  ✦" + (f"\n{handle_line}" if handle_line else "")
    framed = "◈ ━━━━━━━━━━━━ ◈\n" f"    ✦ {name} ✦\n"
    if handle_line:
        framed += f"    {handle_line}\n"
    framed += "◈ ━━━━━━━━━━━━ ◈"
    luxe = f"꧁  {spaced}  ꧂" + (f"\n✦  {handle_line}  ✦" if handle_line else "")
    return "\n\n".join(
        [
            _card("Minimal", minimal),
            _card("Framed", framed),
            _card("Luxe", luxe),
        ]
    )


def card_text(name: str, handle: str | None = None) -> str:
    return (
        f"{DIAMOND} <b>NAME CARD</b>\n{RULE}\n{card_body(name, handle)}\n\n"
        f"<i>{STAR} Tap a card to copy it · send a name to the tool to make another.</i>"
    )


def _blend(recipe: str, text: str) -> str:
    if recipe == "frame+bold_script":
        return f"⟡ {apply_style('bold_script', text)} ⟡"
    first, second = recipe.split("+")
    return apply_style(second, apply_style(first, text))


def fusion_body(text: str) -> str:
    blocks = []
    for label, recipe in FUSIONS:
        blocks.append(f"{FACET} <b>{label}</b>\n<code>{esc(clip(_blend(recipe, text), 300))}</code>")
    return "\n\n".join(blocks)


def render(key: str, text: str, username: str | None = None) -> tuple[str, str]:
    """Return (title, html body) for a tool result."""
    titles = {
        "frames": "PREMIUM FRAMES",
        "card": "NAME CARD",
        "fusion": "STYLE FUSION",
        "invisible": "INVISIBLE TEXT",
        "zalgo": "GLITCH TEXT",
        "flip": "FLIPPED TEXT",
        "spaced": "SPACED LETTERS",
        "smallcaps": "SMALL CAPS",
        "leet": "HACKER TEXT",
        "morse": "MORSE CODE",
        "count": "CHARACTER COUNT",
        "random": "RANDOM STYLE",
    }
    title = titles.get(key, "TEXT TOOL")
    styled = {
        "invisible": "invisible",
        "zalgo": "zalgo_heavy",
        "spaced": "wide",
        "smallcaps": "small_caps",
        "leet": "leet",
    }.get(key)
    if key == "morse":
        body = morse_body(text)
    elif key == "count":
        body = count_body(text)
    elif key == "flip":
        body = flip_body(text)
    elif key == "frames":
        body = frames_body(text)
    elif key == "card":
        body = card_body(text, username)
    elif key == "fusion":
        body = fusion_body(text)
    elif key == "random":
        body = random_body(text)
    elif styled:
        body = simple_body(styled, text)
    else:
        body = simple_body("bold_sans", text)
    return title, body


def result_text(key: str, text: str, username: str | None = None) -> str:
    title, body = render(key, text, username)
    return f"{DIAMOND} <b>{title}</b>\n{RULE}\n{body}\n\n<i>{STAR} Tap the block above to copy it.</i>"
