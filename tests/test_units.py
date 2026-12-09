"""Unit conversion tests: the engine, the note appended to translations, /convert."""

import pytest

from app.units import (
    conversion_note,
    convert_query,
    convert_text,
    convert_value,
)


@pytest.mark.parametrize(
    ("value", "source", "target", "expected"),
    [
        (72.0, "f", "c", 22.222222),
        (0.0, "c", "f", 32.0),
        (-40.0, "f", "c", -40.0),
        (100.0, "c", "f", 212.0),
        (0.0, "c", "k", 273.15),
        (273.15, "k", "c", 0.0),
        (1.0, "mi", "km", 1.609344),
        (1.0, "km", "mi", 0.621371),
        (1.0, "kg", "lb", 2.204622),
        (1.0, "lb", "kg", 0.453592),
        (1.0, "gal", "l", 3.785412),
        (1.0, "ha", "acre", 2.471054),
        (1.0, "mps", "kph", 3.6),
        (100.0, "kph", "mph", 62.137119),
    ],
)
def test_convert_value(value: float, source: str, target: str, expected: float) -> None:
    assert convert_value(value, source, target) == pytest.approx(expected, rel=1e-6)


def test_cross_dimension_conversion_is_refused() -> None:
    with pytest.raises(ValueError):
        convert_value(1.0, "kg", "km")


def test_below_absolute_zero_is_refused() -> None:
    with pytest.raises(ValueError):
        convert_value(-500.0, "c", "f")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("It is 72°F outside", "📐 72°F ≈ 22.2°C"),
        ("Es sind 22°C", "📐 22°C ≈ 71.6°F"),
        ("Wind at 25 mph", "📐 25 mph ≈ 40.2 km/h"),
        ("The lake is 10 miles away", "📐 10 mi ≈ 16.1 km"),
        ("100 kg of feed", "📐 100 kg ≈ 220 lb"),
        ("15 gal of fuel", "📐 15 gal ≈ 56.8 l"),
        ("Room temperature 20 C", "📐 20°C ≈ 68°F"),
        ("5F below", "📐 5°F ≈ -15°C"),
    ],
)
def test_note_converts_measurements(text: str, expected: str) -> None:
    assert conversion_note(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "Meet at 5 pm",
        "Room 101",
        "It costs $5",
        "12 in the box",
        "5 k",
        "The score was 3 to 2",
        "no numbers here",
    ],
)
def test_no_false_positives(text: str) -> None:
    assert conversion_note(text) == ""


def test_heights_convert_both_ways() -> None:
    assert conversion_note("He is 5'11\" tall") == "📐 5'11\" ≈ 180 cm"
    assert conversion_note("She is 180 cm tall") == "📐 180 cm ≈ 5'11\""


def test_multiple_measurements_are_listed_in_order() -> None:
    note = conversion_note("2 cups of flour, 500 g of sugar, baked at 350°F")
    assert "2 cups ≈ 473 ml" in note
    assert "500 g ≈ 17.6 oz" in note
    assert "350°F ≈ 176.7°C" in note
    assert note.index("cups") < note.index("500 g") < note.index("350°F")


def test_note_is_capped(monkeypatch) -> None:
    text = "1 mi 2 lb 3 gal 4 ft 5 oz 6 qt"
    assert len(convert_text(text, max_items=2)) == 2


def test_duplicate_measurements_are_collapsed() -> None:
    items = convert_text("72 F and again 72 F")
    assert len(items) == 1


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("72 F to C", "72°F = 22.2°C"),
        ("22C in F", "22°C = 71.6°F"),
        ("10 miles to km", "10 mi = 16.1 km"),
        ("100 kg to lb", "100 kg = 220 lb"),
        ("1.5 l to cups", "1.5 l = 6.34 cups"),
        ("5'11\" to cm", "5'11\" ≈ 180 cm"),
        ("180 cm in ft", "180 cm ≈ 5'11\""),
        ("72F", "72°F ≈ 22.2°C"),
    ],
)
def test_convert_query(query: str, expected: str) -> None:
    assert convert_query(query) == expected


@pytest.mark.parametrize("query", ["", "hello", "5 kg to km", "nan"])
def test_convert_query_rejects_nonsense(query: str) -> None:
    assert convert_query(query) is None


def test_bot_registers_the_convert_command_and_permission() -> None:
    import bot as bot_module
    from core.bot_constants import COMMAND_PERMISSION_METADATA

    assert bot_module.bot.tree.get_command("convert") is not None
    assert COMMAND_PERMISSION_METADATA["convert"]["default_policy"] == "public"


def test_decimal_comma_and_thousands_separator() -> None:
    assert conversion_note("72,5°C") == "📐 72.5°C ≈ 162.5°F"
    assert conversion_note("1,000 m") == "📐 1000 m ≈ 3281 ft"
