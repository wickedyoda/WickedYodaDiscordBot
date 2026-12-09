"""Unit conversion for translated messages and the /convert command.

Pure functions, no Discord imports: the translation handlers call
``conversion_note`` on the original text and append the result, and /convert
calls ``convert_query`` on whatever the member typed.

The scan is deliberately conservative. A false conversion is worse than a
missed one, so a unit must be adjacent to its number, must not be part of a
longer word, and every result is sanity-checked (no negative kelvin).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

MAX_NOTE_ITEMS = 5


@dataclass(frozen=True)
class Unit:
    key: str
    dimension: str
    system: str
    factor: float  # multiply to reach the dimension's base unit
    label: str


# Factors are exact where the definition is exact (international yard/pound).
UNITS: dict[str, Unit] = {
    # temperature — handled by convert_value, factors unused
    "c": Unit("c", "temperature", "metric", 1.0, "°C"),
    "f": Unit("f", "temperature", "imperial", 1.0, "°F"),
    "k": Unit("k", "temperature", "metric", 1.0, "K"),
    # length — base metre
    "mm": Unit("mm", "length", "metric", 0.001, "mm"),
    "cm": Unit("cm", "length", "metric", 0.01, "cm"),
    "m": Unit("m", "length", "metric", 1.0, "m"),
    "km": Unit("km", "length", "metric", 1000.0, "km"),
    "in": Unit("in", "length", "imperial", 0.0254, "in"),
    "ft": Unit("ft", "length", "imperial", 0.3048, "ft"),
    "yd": Unit("yd", "length", "imperial", 0.9144, "yd"),
    "mi": Unit("mi", "length", "imperial", 1609.344, "mi"),
    "nmi": Unit("nmi", "length", "imperial", 1852.0, "nmi"),
    # mass — base kilogram
    "mg": Unit("mg", "mass", "metric", 1e-06, "mg"),
    "g": Unit("g", "mass", "metric", 0.001, "g"),
    "kg": Unit("kg", "mass", "metric", 1.0, "kg"),
    "t": Unit("t", "mass", "metric", 1000.0, "t"),
    "oz": Unit("oz", "mass", "imperial", 0.028349523125, "oz"),
    "lb": Unit("lb", "mass", "imperial", 0.45359237, "lb"),
    "st": Unit("st", "mass", "imperial", 6.35029318, "st"),
    # volume — base litre
    "ml": Unit("ml", "volume", "metric", 0.001, "ml"),
    "l": Unit("l", "volume", "metric", 1.0, "l"),
    "floz": Unit("floz", "volume", "imperial", 0.0295735295625, "fl oz"),
    "cup": Unit("cup", "volume", "imperial", 0.2365882365, "cup"),
    "pt": Unit("pt", "volume", "imperial", 0.473176473, "pt"),
    "qt": Unit("qt", "volume", "imperial", 0.946352946, "qt"),
    "gal": Unit("gal", "volume", "imperial", 3.785411784, "gal"),
    # speed — base metre/second
    "mps": Unit("mps", "speed", "metric", 1.0, "m/s"),
    "kph": Unit("kph", "speed", "metric", 0.2777777777777778, "km/h"),
    "mph": Unit("mph", "speed", "imperial", 0.44704, "mph"),
    "kn": Unit("kn", "speed", "imperial", 0.5144444444444445, "kn"),
    # area — base square metre
    "m2": Unit("m2", "area", "metric", 1.0, "m²"),
    "ha": Unit("ha", "area", "metric", 10000.0, "ha"),
    "sqft": Unit("sqft", "area", "imperial", 0.09290304, "ft²"),
    "acre": Unit("acre", "area", "imperial", 4046.8564224, "acre"),
}

COUNTERPART: dict[str, str] = {
    "c": "f",
    "f": "c",
    "k": "c",
    "mm": "in",
    "cm": "in",
    "m": "ft",
    "km": "mi",
    "in": "cm",
    "ft": "m",
    "yd": "m",
    "mi": "km",
    "nmi": "km",
    "mg": "oz",
    "g": "oz",
    "kg": "lb",
    "t": "lb",
    "oz": "g",
    "lb": "kg",
    "st": "kg",
    "ml": "floz",
    "l": "gal",
    "floz": "ml",
    "cup": "ml",
    "pt": "ml",
    "qt": "l",
    "gal": "l",
    "mps": "kph",
    "kph": "mph",
    "mph": "kph",
    "kn": "kph",
    "m2": "sqft",
    "ha": "acre",
    "sqft": "m2",
    "acre": "ha",
}

# alias -> unit key. Word forms first; abbreviations are matched as whole words.
_ALIASES: dict[str, str] = {}


def _alias(unit_key: str, *names: str) -> None:
    for name in names:
        _ALIASES[name.lower()] = unit_key


_alias("c", "°c", "c", "celsius", "degree celsius", "degrees celsius", "centigrade")
_alias("f", "°f", "f", "fahrenheit", "degree fahrenheit", "degrees fahrenheit")
_alias("k", "°k", "k", "kelvin", "degrees kelvin")
_alias("mm", "mm", "millimeter", "millimeters", "millimetre", "millimetres")
_alias("cm", "cm", "centimeter", "centimeters", "centimetre", "centimetres")
_alias("m", "m", "meter", "meters", "metre", "metres")
_alias("km", "km", "kilometer", "kilometers", "kilometre", "kilometres")
_alias("in", "in", "inch", "inches", '"', "''")
_alias("ft", "ft", "foot", "feet", "'")
_alias("yd", "yd", "yard", "yards")
_alias("mi", "mi", "mile", "miles")
_alias("nmi", "nmi", "nautical mile", "nautical miles")
_alias("mg", "mg", "milligram", "milligrams")
_alias("g", "g", "gram", "grams", "gramme", "grammes")
_alias("kg", "kg", "kilogram", "kilograms", "kilo", "kilos")
_alias("t", "t", "tonne", "tonnes", "metric ton", "metric tons")
_alias("oz", "oz", "ounce", "ounces")
_alias("lb", "lb", "lbs", "pound", "pounds")
_alias("st", "st", "stone", "stones")
_alias("ml", "ml", "milliliter", "milliliters", "millilitre", "millilitres")
_alias("l", "l", "liter", "liters", "litre", "litres")
_alias("floz", "fl oz", "fl. oz", "fl. oz.", "fluid ounce", "fluid ounces")
_alias("cup", "cup", "cups")
_alias("pt", "pt", "pint", "pints")
_alias("qt", "qt", "quart", "quarts")
_alias("gal", "gal", "gallon", "gallons")
_alias("mps", "m/s", "meters per second", "metres per second")
_alias("kph", "km/h", "kmh", "kph", "kilometers per hour", "kilometres per hour")
_alias("mph", "mph", "miles per hour")
_alias("kn", "kn", "knot", "knots")
_alias("m2", "m2", "m²", "sq m", "square meter", "square meters", "square metre", "square metres")
_alias("ha", "ha", "hectare", "hectares")
_alias("sqft", "sq ft", "ft2", "ft²", "square foot", "square feet")
_alias("acre", "acre", "acres")

# Longest alias first so "kilometers per hour" wins over "kilometers".
_ALIAS_PATTERN = "|".join(re.escape(alias) for alias in sorted(_ALIASES, key=len, reverse=True))
_NUMBER = r"-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+,\d+|-?\d+(?:\.\d+)?"
_MEASUREMENT_RE = re.compile(
    rf"(?<![\w./-])(?P<value>{_NUMBER})\s*(?P<unit>{_ALIAS_PATTERN})(?![\w])",
    re.IGNORECASE,
)

# 5'11" and 6 ft 2 in, which no single-unit pattern can express.
_FEET_INCHES_RE = re.compile(
    r"(?<![\w./-])(?P<feet>\d+)'\s*(?:(?P<inches>\d{1,2})(?:\"|''))?(?![\w])",
)
_HEIGHT_CM_RE = re.compile(r"(?<![\w./-])(?P<cm>\d{2,3}(?:\.\d+)?)\s*cm(?![\w])", re.IGNORECASE)


def _as_number(raw: str) -> float:
    text = raw.strip()
    if re.fullmatch(r"-?\d{1,3}(?:,\d{3})+(?:\.\d+)?", text):
        return float(text.replace(",", ""))  # 1,000.5 → thousands separator
    return float(text.replace(",", "."))  # 72,5 → decimal comma


def _fmt(value: float, *, temperature: bool = False) -> str:
    magnitude = abs(value)
    if temperature:
        digits = 1
    elif magnitude >= 100:
        digits = 0
    elif magnitude >= 10:
        digits = 1
    else:
        digits = 2
    text = f"{value:.{digits}f}"
    if value != 0 and float(text) == 0.0:
        text = f"{value:.3g}"  # 100 mg → 0.0035 oz, not "0 oz"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in {"-0", ""} else text


def _source_number(value: float) -> str:
    """Render as the member wrote it: 180 stays 180, 151.9 stays 151.9."""
    return str(int(value)) if float(value).is_integer() else f"{value:g}"


def _feet_inches(cm: float) -> tuple[int, float]:
    total_inches = cm / 2.54
    feet = int(total_inches // 12)
    inches = total_inches - feet * 12
    nearest = round(inches)
    inches = float(nearest) if abs(inches - nearest) <= 0.15 else round(inches, 1)
    if inches >= 12:
        feet, inches = feet + 1, 0.0
    return feet, inches


def _with_label(number: str, unit_key: str) -> str:
    label = UNITS[unit_key].label
    if label == "cup" and number != "1":
        label = "cups"
    return f"{number}{label}" if label.startswith("°") else f"{number} {label}"


def convert_value(value: float, source: str, target: str) -> float:
    """Convert between any two units of the same dimension."""
    if source == target:
        return value
    source_unit = UNITS[source]
    target_unit = UNITS[target]
    if source_unit.dimension != target_unit.dimension:
        raise ValueError(f"cannot convert {source_unit.dimension} to {target_unit.dimension}")

    if source_unit.dimension == "temperature":
        celsius = {
            "c": value,
            "f": (value - 32.0) * 5.0 / 9.0,
            "k": value - 273.15,
        }[source]
        if celsius < -273.15:
            raise ValueError("below absolute zero")
        return {
            "c": celsius,
            "f": celsius * 9.0 / 5.0 + 32.0,
            "k": celsius + 273.15,
        }[target]

    return value * source_unit.factor / target_unit.factor


def convert_text(text: str, *, max_items: int = MAX_NOTE_ITEMS) -> list[dict]:
    """Find measurements in ``text`` and convert each to its counterpart system."""
    if not text:
        return []

    found: list[dict] = []
    consumed: list[tuple[int, int]] = []

    def overlaps(start: int, end: int) -> bool:
        return any(start < used_end and end > used_start for used_start, used_end in consumed)

    # Heights first: they contain a quote the general pattern would misread.
    for match in _FEET_INCHES_RE.finditer(text):
        if overlaps(match.start(), match.end()):
            continue
        feet = int(match.group("feet"))
        inches = int(match.group("inches") or 0)
        if feet > 8 or inches > 11:
            continue
        cm = (feet * 12 + inches) * 2.54
        found.append(
            {
                "raw": match.group(0).strip(),
                "text": f"{feet}'{inches}\" ≈ {_fmt(cm)} cm",
                "value": float(feet * 12 + inches),
                "source": "ft",
                "target": "cm",
            }
        )
        consumed.append((match.start(), match.end()))

    for match in _HEIGHT_CM_RE.finditer(text):
        if overlaps(match.start(), match.end()):
            continue
        cm = float(match.group("cm"))
        if not 100 <= cm <= 250:
            continue
        feet, inches = _feet_inches(cm)
        found.append(
            {
                "raw": match.group(0).strip(),
                "text": f"{_source_number(cm)} cm ≈ {feet}'{_fmt(inches)}\"",
                "value": float(cm),
                "source": "cm",
                "target": "ft",
            }
        )
        consumed.append((match.start(), match.end()))

    for match in _MEASUREMENT_RE.finditer(text):
        if overlaps(match.start(), match.end()):
            continue
        alias = match.group("unit").lower()
        unit_key = _ALIASES.get(alias)
        if unit_key is None:
            continue
        if alias == "in":
            following = text[match.end() : match.end() + 1]
            if following and following not in ".,;:!?)]":
                continue  # "12 in the box" is not twelve inches
        target_key = COUNTERPART.get(unit_key)
        if target_key is None:
            continue
        try:
            value = _as_number(match.group("value"))
            result = convert_value(value, unit_key, target_key)
        except (ValueError, KeyError):
            continue
        temperature = UNITS[unit_key].dimension == "temperature"
        if not temperature and value <= 0:
            continue  # no negative distances, weights or volumes
        if temperature and not -90.0 <= convert_value(result, target_key, "c") <= 800.0:
            continue
        found.append(
            {
                "raw": match.group(0).strip(),
                "text": f"{_with_label(_fmt(value, temperature=temperature), unit_key)} ≈ "
                f"{_with_label(_fmt(result, temperature=temperature), target_key)}",
                "value": value,
                "source": unit_key,
                "target": target_key,
            }
        )
        consumed.append((match.start(), match.end()))

    found.sort(key=lambda item: text.find(item["raw"]) if item["raw"] in text else 0)
    unique: list[dict] = []
    seen: set[str] = set()
    for item in found:
        if item["text"] in seen:
            continue
        seen.add(item["text"])
        unique.append(item)
        if len(unique) >= max_items:
            break
    return unique


def conversion_note(text: str, *, max_items: int = MAX_NOTE_ITEMS) -> str:
    """A one-line '≈' note for a message, or an empty string when nothing converts."""
    items = convert_text(text, max_items=max_items)
    if not items:
        return ""
    return "📐 " + " · ".join(item["text"] for item in items)


_EXPLICIT_RE = re.compile(
    rf"^(?P<value>{_NUMBER})\s*(?P<src>{_ALIAS_PATTERN})\s*(?:to|into|->|→|=|in)\s*(?P<dst>{_ALIAS_PATTERN})$",
    re.IGNORECASE,
)
_REQUESTED_RE = re.compile(
    rf"(?:to|into|->|→|=|\bin)\s+(?P<unit>{_ALIAS_PATTERN})\s*$",
    re.IGNORECASE,
)


def _requested_unit(text: str) -> str | None:
    match = _REQUESTED_RE.search(text)
    return _ALIASES.get(match.group("unit").lower()) if match else None


def _height_result(feet: int, inches: int, target: str | None) -> str | None:
    total_inches = feet * 12 + inches
    if target is None:
        return f"{feet}'{inches}\" ≈ {_fmt(total_inches * 2.54)} cm"
    unit = UNITS.get(target)
    if unit is None or unit.dimension != "length":
        return None
    if target == "ft":
        return f"{feet}'{inches}\" = {feet}'{inches}\""
    value = total_inches * 0.0254 / unit.factor
    return f"{feet}'{inches}\" = {_with_label(_fmt(value), target)}"


def convert_query(query: str) -> str | None:
    """Handle '/convert 72 F to C' style input. Returns a display string or None."""
    text = (query or "").strip()
    if not text:
        return None

    # Explicit conversions first: an explicit target outranks every default.
    explicit = _EXPLICIT_RE.match(text)
    if explicit:
        source = _ALIASES.get(explicit.group("src").lower())
        target = _ALIASES.get(explicit.group("dst").lower())
        if source is None or target is None or source == target:
            return None
        try:
            value = _as_number(explicit.group("value"))
            result = convert_value(value, source, target)
        except (ValueError, KeyError):
            return None
        temperature = UNITS[source].dimension == "temperature"
        if source == "cm" and target == "ft" and 100 <= value <= 250:
            feet, inches = _feet_inches(value)
            return f"{_fmt(value)} cm = {feet}'{_fmt(inches)}\""
        return f"{_with_label(_fmt(value, temperature=temperature), source)} = {_with_label(_fmt(result, temperature=temperature), target)}"

    # Heights, which no <number><unit> pattern can express.
    height = _FEET_INCHES_RE.search(text)
    if height:
        feet = int(height.group("feet"))
        inches = int(height.group("inches") or 0)
        if feet <= 8 and inches <= 11:
            return _height_result(feet, inches, _requested_unit(text))
        return None

    # Otherwise treat the query as a sentence and convert what is in it.
    found = convert_text(text, max_items=1)
    return found[0]["text"] if found else None
