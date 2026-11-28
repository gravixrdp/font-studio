from __future__ import annotations

import unicodedata

from fontbot import fonts


def test_library_has_at_least_thirty_styles() -> None:
    assert fonts.STYLE_COUNT >= 30
    assert fonts.STYLE_COUNT == len(fonts.STYLES)


def test_keys_and_names_are_unique() -> None:
    keys = [style.key for style in fonts.STYLES]
    names = [style.name for style in fonts.STYLES]
    assert len(set(keys)) == len(keys)
    assert len(set(names)) == len(names)


def test_every_style_produces_supported_glyphs() -> None:
    sample = "The quick brown fox jumps over 0123456789 Aa Bb Zz !?"
    for style in fonts.STYLES:
        output = style.apply(sample)
        assert output, style.key
        for char in output:
            assert unicodedata.category(char) != "Cn", (style.key, hex(ord(char)))
        assert output != sample, f"{style.key} did not change the text"


def test_math_families_map_every_letter() -> None:
    families = [
        "bold_serif",
        "bold_sans",
        "italic_sans",
        "bold_italic_sans",
        "script",
        "fraktur",
        "double_struck",
        "mono",
        "fullwidth",
    ]
    latin = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    for key in families:
        output = fonts.apply_style(key, latin)
        leftovers = [char for char in output if char in latin]
        assert not leftovers, (key, leftovers)


def test_combining_styles_keep_length_and_marks() -> None:
    text = "ab cd"
    assert len(fonts.apply_style("strikethrough", text)) == len(text) + 4
    assert fonts.apply_style("underline", text).count("\u0332") == 4
    assert fonts.apply_style("invisible", text).count("\u2800") == 4


def test_styles_are_deterministic() -> None:
    text = "Font Studio"
    for style in fonts.STYLES:
        if style.key.startswith("zalgo") or style.key == "random":
            continue
        assert style.apply(text) == style.apply(text), style.key


def test_reverse_styles_flip_the_string() -> None:
    flipped = fonts.apply_style("upsidedown", "abc")
    assert flipped == "ɔqɐ"
    mirrored = fonts.apply_style("mirror", "abc")
    assert mirrored == "ɔdɒ"


def test_newlines_and_emoji_pass_through() -> None:
    text = "hi\nthere 🔥"
    for style in fonts.STYLES:
        output = style.apply(text)
        if style.key == "invisible":  # destructive by design
            continue
        assert "🔥" in output, style.key
    assert "\n" in fonts.apply_style("bold_sans", text)


def test_pages_cover_every_style_once() -> None:
    per_page = 4
    seen: list[int] = []
    pages = fonts.page_count(per_page)
    for page in range(pages):
        for number, _ in fonts.style_slice(page, per_page):
            seen.append(number)
    assert seen == list(range(1, fonts.STYLE_COUNT + 1))
    assert pages == (fonts.STYLE_COUNT + per_page - 1) // per_page


def test_unknown_style_returns_input() -> None:
    assert fonts.apply_style("nope", "text") == "text"
    assert fonts.style("nope") is None
