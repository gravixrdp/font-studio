"""Unicode style engine: every converter turns plain ASCII into a styled variant.

Converters never raise and never drop characters: anything they do not have a
glyph for is passed through unchanged, so partial maps stay readable.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Callable

Converter = Callable[[str], str]

_SUP = {
    "a": "ᵃ", "b": "ᵇ", "c": "ᶜ", "d": "ᵈ", "e": "ᵉ", "f": "ᶠ", "g": "ᵍ", "h": "ʰ",
    "i": "ⁱ", "j": "ʲ", "k": "ᵏ", "l": "ˡ", "m": "ᵐ", "n": "ⁿ", "o": "ᵒ", "p": "ᵖ",
    "r": "ʳ", "s": "ˢ", "t": "ᵗ", "u": "ᵘ", "v": "ᵛ", "w": "ʷ", "x": "ˣ", "y": "ʸ",
    "z": "ᶻ", "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶",
    "7": "⁷", "8": "⁸", "9": "⁹", "+": "⁺", "-": "⁻", "=": "⁼", "(": "⁽", ")": "⁾",
}

_SUB = {
    "a": "ₐ", "e": "ₑ", "h": "ₕ", "i": "ᵢ", "j": "ⱼ", "k": "ₖ", "l": "ₗ", "m": "ₘ",
    "n": "ₙ", "o": "ₒ", "p": "ₚ", "r": "ᵣ", "s": "ₛ", "t": "ₜ", "u": "ᵤ", "v": "ᵥ",
    "x": "ₓ", "0": "₀", "1": "₁", "2": "₂", "3": "₃", "4": "₄", "5": "₅", "6": "₆",
    "7": "₇", "8": "₈", "9": "₉",
}

_SMALL_CAPS = {
    "a": "ᴀ", "b": "ʙ", "c": "ᴄ", "d": "ᴅ", "e": "ᴇ", "f": "ꜰ", "g": "ɢ", "h": "ʜ",
    "i": "ɪ", "j": "ᴊ", "k": "ᴋ", "l": "ʟ", "m": "ᴍ", "n": "ɴ", "o": "ᴏ", "p": "ᴘ",
    "q": "ǫ", "r": "ʀ", "s": "ꜱ", "t": "ᴛ", "u": "ᴜ", "v": "ᴠ", "w": "ᴡ", "y": "ʏ",
    "z": "ᴢ",
}

_FLIP = {
    "a": "ɐ", "b": "q", "c": "ɔ", "d": "p", "e": "ǝ", "f": "ɟ", "g": "ƃ", "h": "ɥ",
    "i": "ᴉ", "j": "ɾ", "k": "ʞ", "l": "l", "m": "ɯ", "n": "u", "o": "o", "p": "d",
    "q": "b", "r": "ɹ", "s": "s", "t": "ʇ", "u": "n", "v": "ʌ", "w": "ʍ", "x": "x",
    "y": "ʎ", "z": "z",
    "A": "∀", "B": "ᗺ", "C": "Ɔ", "D": "ᗡ", "E": "Ǝ", "F": "Ⅎ", "G": "⅁", "H": "H",
    "I": "I", "J": "ſ", "K": "ʞ", "L": "˥", "M": "W", "N": "N", "O": "O", "P": "Ԁ",
    "Q": "Ό", "R": "ᴚ", "S": "S", "T": "┴", "U": "∩", "V": "Λ", "W": "M", "X": "X",
    "Y": "⅄", "Z": "Z",
    "0": "0", "1": "Ɩ", "2": "ᄅ", "3": "Ɛ", "4": "ㄣ", "5": "ϛ", "6": "9", "7": "ㄥ",
    "8": "8", "9": "6",
    ".": "˙", ",": "'", "!": "¡", "?": "¿", "(": ")", ")": "(", "[": "]", "]": "[",
    "{": "}", "}": "{", "&": "⅋", "_": "‾",
}

_MIRROR = {
    "a": "ɒ", "b": "d", "c": "ɔ", "d": "b", "e": "ɘ", "f": "ꟻ", "g": "ǫ", "h": "ʜ",
    "i": "i", "j": "ꞁ", "k": "ʞ", "l": "l", "m": "m", "n": "n", "o": "o", "p": "q",
    "q": "p", "r": "ɿ", "s": "ƨ", "t": "ƚ", "u": "u", "v": "v", "w": "w", "x": "x",
    "y": "γ", "z": "z",
    "A": "A", "B": "ᙠ", "C": "Ɔ", "D": "ᗡ", "E": "Ǝ", "F": "ꟻ", "G": "Ꭾ", "H": "H",
    "I": "I", "J": "Ⴑ", "K": "ʞ", "L": "⅃", "M": "M", "N": "И", "O": "O", "P": "ꟼ",
    "Q": "Ọ", "R": "Я", "S": "Ƨ", "T": "T", "U": "U", "V": "V", "W": "W", "X": "X",
    "Y": "Y", "Z": "S",
}

_LEET = {
    "a": "4", "b": "8", "e": "3", "g": "9", "i": "1", "l": "1", "o": "0", "s": "5",
    "t": "7", "z": "2",
    "A": "4", "B": "8", "E": "3", "G": "9", "I": "1", "L": "1", "O": "0", "S": "5",
    "T": "7", "Z": "2",
}

_CYRILLIC = {
    "A": "Д", "B": "Б", "C": "Ͼ", "D": "Д", "E": "Э", "F": "Ғ", "G": "Б", "H": "Н",
    "I": "И", "J": "Ј", "K": "К", "L": "Л", "M": "М", "N": "И", "O": "О", "P": "Р",
    "Q": "Ԛ", "R": "Я", "S": "Ѕ", "T": "Т", "U": "Ц", "V": "Ѵ", "W": "Ш", "X": "Х",
    "Y": "Ү", "Z": "З",
    "a": "д", "b": "б", "c": "ц", "d": "д", "e": "э", "f": "ғ", "g": "б", "h": "н",
    "i": "и", "j": "ј", "k": "к", "l": "л", "m": "м", "n": "и", "o": "о", "p": "р",
    "q": "ԛ", "r": "я", "s": "ѕ", "t": "т", "u": "ц", "v": "ѵ", "w": "ш", "x": "х",
    "y": "у", "z": "з",
}

_GREEK = {
    "A": "Α", "B": "Β", "E": "Ε", "Z": "Ζ", "H": "Η", "I": "Ι", "K": "Κ", "M": "Μ",
    "N": "Ν", "O": "Ο", "P": "Ρ", "T": "Τ", "Y": "Υ", "X": "Χ",
    "a": "α", "e": "ε", "i": "ι", "k": "κ", "n": "η", "o": "ο", "p": "ρ", "t": "τ",
    "u": "υ", "v": "ν", "x": "χ", "y": "γ",
}

_ZALGO_UP = [chr(c) for c in range(0x0300, 0x0315)]
_ZALGO_MID = [chr(c) for c in range(0x0316, 0x0334)]
_ZALGO_DOWN = [chr(c) for c in range(0x0334, 0x0339)]


def _math(
    upper: int,
    lower: int,
    digits: int | None = None,
    overrides: dict[str, str] | None = None,
) -> Converter:
    """Map A-Z / a-z / 0-9 onto a contiguous math-alphanumeric block."""
    holes = overrides or {}

    def convert(text: str) -> str:
        out: list[str] = []
        for ch in text:
            if ch in holes:
                out.append(holes[ch])
                continue
            code = ord(ch)
            if 65 <= code <= 90:
                out.append(chr(upper + code - 65))
            elif 97 <= code <= 122:
                out.append(chr(lower + code - 97))
            elif digits is not None and 48 <= code <= 57:
                out.append(chr(digits + code - 48))
            else:
                out.append(ch)
        return "".join(out)

    return convert


def _table(upper: int, lower: int, digits: str | None = None, space: str | None = None) -> Converter:
    """Map onto scattered single code points (circled, squared, regional, ...)."""

    def convert(text: str) -> str:
        out: list[str] = []
        for ch in text:
            if "A" <= ch <= "Z":
                out.append(chr(upper + ord(ch) - 65))
            elif "a" <= ch <= "z":
                out.append(chr(lower + ord(ch) - 97))
            elif digits and ch.isdigit():
                out.append(digits[int(ch)])
            elif space and ch == " ":
                out.append(space)
            else:
                out.append(ch)
        return "".join(out)

    return convert


def _mapping(table: dict[str, str], *, casefold: bool = True) -> Converter:
    def convert(text: str) -> str:
        out: list[str] = []
        for ch in text:
            key = ch if ch in table else (ch.lower() if casefold else ch)
            out.append(table.get(key, ch))
        return "".join(out)

    return convert


def _combine(mark: str) -> Converter:
    def convert(text: str) -> str:
        return "".join(ch if ch.isspace() else ch + mark for ch in text)

    return convert


def _reversed_mapping(table: dict[str, str]) -> Converter:
    def convert(text: str) -> str:
        return "".join(table.get(ch, ch) for ch in reversed(text))

    return convert


def _zalgo(intensity: int) -> Converter:
    def convert(text: str) -> str:
        out: list[str] = []
        for ch in text:
            out.append(ch)
            if ch.isspace():
                continue
            for _ in range(intensity):
                out.append(random.choice(_ZALGO_UP))
            if intensity > 2:
                out.append(random.choice(_ZALGO_MID))
                out.append(random.choice(_ZALGO_DOWN))
        return "".join(out)

    return convert


def _spaced(separator: str) -> Converter:
    def convert(text: str) -> str:
        return separator.join(text)

    return convert


def _bracketed(text: str) -> str:
    return "".join(" " if ch.isspace() else f"「{ch}」" for ch in text)


def _mocking(text: str) -> str:
    out: list[str] = []
    upper = False
    for ch in text:
        if ch.isalpha():
            out.append(ch.upper() if upper else ch.lower())
            upper = not upper
        else:
            out.append(ch)
    return "".join(out)


def _invisible(text: str) -> str:
    return "".join(ch if ch.isspace() else "\u2800" for ch in text)


FULLWIDTH = _math(0xFF21, 0xFF41, 0xFF10)


@dataclass(frozen=True)
class Style:
    key: str
    name: str
    apply: Converter
    note: str = ""


STYLES: list[Style] = [
    # classic serif and sans families
    Style("bold_serif", "Bold Serif", _math(0x1D400, 0x1D41A, 0x1D7CE)),
    Style("bold_sans", "Bold Sans", _math(0x1D5D4, 0x1D5EE, 0x1D7EC)),
    Style("italic_sans", "Italic Sans", _math(0x1D608, 0x1D622)),
    Style("bold_italic_sans", "Bold Italic", _math(0x1D63C, 0x1D656)),
    Style("italic_serif", "Italic Serif", _math(0x1D434, 0x1D44E, overrides={"h": "ℎ"})),
    Style("bold_italic_serif", "Bold Italic Serif", _math(0x1D468, 0x1D482)),
    Style("sans", "Clean Sans", _math(0x1D5A0, 0x1D5BA, 0x1D7E2)),
    Style("mono", "Monospace", _math(0x1D670, 0x1D68A, 0x1D7F6)),
    # calligraphic and gothic
    Style(
        "script",
        "Cursive",
        _math(
            0x1D49C,
            0x1D4B6,
            overrides={
                "B": "ℬ", "E": "ℰ", "F": "ℱ", "H": "ℋ", "I": "ℐ", "L": "ℒ",
                "M": "ℳ", "R": "ℛ", "e": "ℯ", "g": "ℊ", "o": "ℴ",
            },
        ),
    ),
    Style("bold_script", "Bold Cursive", _math(0x1D4D0, 0x1D4EA)),
    Style(
        "fraktur",
        "Gothic",
        _math(0x1D504, 0x1D51E, overrides={"C": "ℭ", "H": "ℌ", "I": "ℑ", "R": "ℜ", "Z": "ℨ"}),
    ),
    Style("bold_fraktur", "Bold Gothic", _math(0x1D56C, 0x1D586)),
    Style(
        "double_struck",
        "Outline",
        _math(
            0x1D538,
            0x1D552,
            0x1D7D8,
            overrides={"C": "ℂ", "H": "ℍ", "N": "ℕ", "P": "ℙ", "Q": "ℚ", "R": "ℝ", "Z": "ℤ"},
        ),
    ),
    # width and case
    Style("fullwidth", "Fullwidth", FULLWIDTH),
    Style("wide", "Wide", _spaced("　")),
    Style("small_caps", "Small Caps", _mapping(_SMALL_CAPS)),
    Style("spaced", "Spaced", _spaced(" ")),
    Style("dot_split", "Dot Split", _spaced("·")),
    Style("brackets", "Bracketed", _bracketed),
    # shapes
    Style("circled", "Bubble", _table(0x24B6, 0x24D0, "⓪①②③④⑤⑥⑦⑧⑨")),
    Style("circled_neg", "Bubble Dark", _table(0x1F150, 0x1F170, "⓿❶❷❸❹❺❻❼❽❾")),
    Style("squared", "Squared", _table(0x1F130, 0x1F130)),
    Style("squared_neg", "Squared Dark", _table(0x1F170, 0x1F170)),
    Style("parenthesized", "Parenthesized", _table(0x1F110, 0x249C)),
    Style("regional", "Flags", _table(0x1F1E6, 0x1F1E6)),
    # raised and lowered
    Style("superscript", "Superscript", _mapping(_SUP)),
    Style("subscript", "Subscript", _mapping(_SUB)),
    # decorated
    Style("strikethrough", "Strikethrough", _combine("\u0336")),
    Style("underline", "Underline", _combine("\u0332")),
    Style("dotted", "Dotted", _combine("\u0307")),
    Style("slashed", "Slashed", _combine("\u0338")),
    Style("sparkle", "Sparkle", _spaced("✦")),
    Style("hearts", "Hearts", _spaced("♡")),
    # playful transforms
    Style("upsidedown", "Upside Down", _reversed_mapping(_FLIP)),
    Style("mirror", "Mirror", _reversed_mapping(_MIRROR)),
    Style("mocking", "Mocking", _mocking),
    Style("leet", "Hacker", _mapping(_LEET, casefold=False)),
    Style("cyrillic", "Faux Cyrillic", _mapping(_CYRILLIC, casefold=False)),
    Style("greek", "Greek", _mapping(_GREEK, casefold=False)),
    Style("zalgo_light", "Glitch Light", _zalgo(1)),
    Style("zalgo_heavy", "Glitch Heavy", _zalgo(4)),
    Style("invisible", "Invisible", _invisible),
]

STYLE_BY_KEY: dict[str, Style] = {s.key: s for s in STYLES}
STYLE_COUNT = len(STYLES)


def style(key: str) -> Style | None:
    return STYLE_BY_KEY.get(key)


def apply_style(key: str, text: str) -> str:
    s = STYLE_BY_KEY.get(key)
    return s.apply(text) if s else text


def styled_all(text: str) -> list[tuple[Style, str]]:
    return [(s, s.apply(text)) for s in STYLES]


def page_count(per_page: int) -> int:
    return max(1, (STYLE_COUNT + per_page - 1) // per_page)


def style_slice(page: int, per_page: int) -> list[tuple[int, Style]]:
    start = page * per_page
    return [
        (start + offset + 1, STYLES[start + offset])
        for offset in range(per_page)
        if start + offset < STYLE_COUNT
    ]
