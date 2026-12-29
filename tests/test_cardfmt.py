"""Shared Discord card layout used by every game-data response."""

from __future__ import annotations

from app import cardfmt


def test_heading_puts_the_subtitle_on_its_own_line() -> None:
    assert cardfmt.heading("Vixy", "Paldex #6 · Normal", emoji="🐾") == "## 🐾 **Vixy**\nPaldex #6 · Normal"
    assert cardfmt.heading("Vixy") == "## **Vixy**"
    assert cardfmt.heading("Vixy", level=9).startswith("### ")  # clamped to H3


def test_chunked_packs_three_values_per_line() -> None:
    text = cardfmt.chunked(["HP 70", "Melee 70", "Shot 70", "Defense 70"])
    assert text.splitlines() == ["HP 70 · Melee 70 · Shot 70", "Defense 70"]
    assert cardfmt.chunked(["A", "B"], per_line=2, sep=" | ") == "A | B"
    assert cardfmt.chunked([]) == ""
    assert cardfmt.chunked(["HP 70", "", None]) == "HP 70"


def test_bullets_cap_the_list_and_mention_the_rest() -> None:
    text = cardfmt.bullets([f"skill {index}" for index in range(10)], limit=8, overflow_label="more skills")
    lines = text.splitlines()
    assert len(lines) == 9
    assert lines[0] == "• skill 0"
    assert lines[-1] == "-# …and 2 more skills"
    assert cardfmt.bullets(["only one"]) == "• only one"


def test_section_and_quote_and_footer() -> None:
    assert cardfmt.section("Stats", "HP 70") == "**Stats**\nHP 70"
    assert cardfmt.quote("Text") == "> Text"
    assert cardfmt.footer("Data: X") == "-# Data: X"


def test_compose_separates_blocks_with_a_blank_line() -> None:
    text = cardfmt.compose(["## Title", "**Stats**\nHP 70", "Line"], "Data: X", 1950)
    assert text == "## Title\n\n**Stats**\nHP 70\n\nLine\n\n-# Data: X"


def test_compose_never_truncates_the_footer() -> None:
    footer = "Data: [Wiki](<https://example.invalid>), CC BY-SA"
    body = ["## Big"] + ["x" * 200 for _ in range(30)]
    text = cardfmt.compose(body, footer, 600)
    assert len(text) <= 600
    assert text.endswith("-# " + footer)
    assert "…" in text


def test_clip_collapses_whitespace_and_adds_an_ellipsis() -> None:
    assert cardfmt.clip("  a   b\n c  ") == "a b c"
    assert cardfmt.clip("abcdef", 4) == "abc…"
    assert cardfmt.clip("", 10) == ""
