"""Atheris fuzz harness for the generic wiki game engine (app/wikigame.py).

The game wikis are third-party content: template parameters, nested braces and
table markup can be arbitrarily broken. A malformed infobox, an unclosed template
or a pathological link list must degrade gracefully — a crash here kills the
ingest task or a lookup command.

Run locally::

    python fuzz/fuzz_wikigame.py -max_total_time=60
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

for candidate in (Path(__file__).resolve().parent.parent, Path.cwd()):
    if (candidate / "app").is_dir():
        sys.path.insert(0, str(candidate))
        break

import atheris  # noqa: E402 - sys.path must be set before importing app/wikigame

with atheris.instrument_imports():
    from app import wikigame as wg


SPEC = wg.GameSpec(
    key="fuzz",
    label="Fuzz Game",
    emoji="🧪",
    api_url="https://example.invalid/api.php",
    page_base="https://example.invalid/wiki/",
    attribution="Data: [Fuzz Wiki](https://example.invalid), CC BY-SA",
    kinds=(
        wg.KindSpec("hero", "Hero", "Heroes", "🦸", categories=("Heroes",), templates=("infobox/hero",)),
        wg.KindSpec("item", "Item", "Items", "📦", categories=("Items",), templates=("infobox item",)),
    ),
    suffix=" (Fuzz)",
)

_DB: wg.WikiGameDatabase | None = None


def _database() -> wg.WikiGameDatabase:
    global _DB
    if _DB is None:
        directory = tempfile.mkdtemp(prefix="wikigame-fuzz-")
        _DB = wg.WikiGameDatabase(SPEC, str(Path(directory) / "fuzz.db"), cache_dir=str(Path(directory) / "raw"))
    return _DB


def TestOneInput(data: bytes) -> None:
    fdp = atheris.FuzzedDataProvider(data)
    text = fdp.ConsumeUnicodeNoSurrogates(fdp.ConsumeIntInRange(0, 2048))

    # Template parsing surface.
    wg.parse_template(text, ("infobox/hero", "infobox item"))
    wg.parse_template("{{Infobox/Hero|title=" + text + "|role=" + text[::-1] + "}}", ("infobox/hero",))
    wg.parse_template("{{Infobox item\n| name = " + text + "\n| image = [[File:" + text + "|25px]]\n}}\n" + text, ("infobox item",))

    # Renderers with hostile values.
    entity = {
        "name": text[:80],
        "kind": "hero",
        "summary": text,
        "fields": {"role": text[:40], "damage": text, "image": text},
        "url": "https://example.invalid/wiki/" + text[:60],
        "matched": "fuzzy",
    }
    wg.format_entity(entity, SPEC)
    wg.format_search({text[:16]: [(text[:24], text[:16])]}, text, SPEC)
    wg.format_stats({"ready": True, "entities": 1, "kinds": {text[:8]: 1}, "pages_seen": 2, "collected_at": 1}, SPEC)
    wg.format_info(SPEC, None)

    # Index build from a fully attacker-shaped payload.
    payload = {
        "collected_at": 1,
        "kinds": {"hero": [text[:64] or "x"], "item": ["Null"]},
        "pages": {
            text[:64] or "x": {
                "wikitext": "{{Infobox/Hero|title=" + text[:32] + "|role='" + text + "'}}\n" + text,
                "revision": text[:32],
            },
            "Null": {"wikitext": None, "revision": None},
        },
    }
    db = _database()
    db.build(payload)
    db.find(text)
    db.find(text, ("hero",))
    db.suggestions(text)
    db.search(text)
    db.random_entity("hero")
    db.by_kind("hero")
    db.kind_counts()
    db.stats()
    db.metadata()


def main() -> None:
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()


if __name__ == "__main__":
    main()
