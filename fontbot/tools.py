"""The utilities behind the Text Tools screen."""

from __future__ import annotations

import random

from .fonts import STYLES, apply_style
from .ui import RULE, clip, esc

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


def render(key: str, text: str) -> tuple[str, str]:
    """Return (title, html body) for a tool result."""
    titles = {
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
    elif key == "random":
        body = random_body(text)
    elif styled:
        body = simple_body(styled, text)
    else:
        body = simple_body("bold_sans", text)
    return title, body


def result_text(key: str, text: str) -> str:
    title, body = render(key, text)
    return f"<b>{title}</b>\n{RULE}\n{body}\n\n<i>Tap the block above to copy it.</i>"
