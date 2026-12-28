"""Atheris fuzz harness for the Once Human wiki parser and index.

Every byte this module consumes is third-party content: wikitext downloaded from
the community wiki, then parsed into SQLite and rendered into Discord messages.
A malformed infobox, an unclosed template or a pathological table must degrade
gracefully — a crash here kills the sync task or the lookup command.

Run locally::

    python fuzz/fuzz_oncehuman.py -max_total_time=60

Run under ClusterFuzzLite: see ``.clusterfuzzlite/build.sh``.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

for candidate in (Path(__file__).resolve().parent.parent, Path.cwd()):
    if (candidate / "app").is_dir():
        sys.path.insert(0, str(candidate))
        break

import atheris  # noqa: E402 - sys.path must be set before importing app/oncehuman

with atheris.instrument_imports():
    from app import oncehuman as oh


_DB: oh.OnceHumanDatabase | None = None


def _database() -> oh.OnceHumanDatabase:
    global _DB
    if _DB is None:
        directory = tempfile.mkdtemp(prefix="oncehuman-fuzz-")
        _DB = oh.OnceHumanDatabase(str(Path(directory) / "oh.db"), cache_dir=str(Path(directory) / "raw"))
    return _DB


def TestOneInput(data: bytes) -> None:
    fdp = atheris.FuzzedDataProvider(data)
    text = fdp.ConsumeUnicodeNoSurrogates(fdp.ConsumeIntInRange(0, 2048))

    # Parser surface.
    oh.normalize_name(text)
    oh.strip_markup(text)
    oh.extract_summary(text)
    oh.parse_infobox(text)
    oh.parse_infobox("{{Infobox deviation\n| type = " + text + "\n| item = " + text[::-1] + "\n}}")
    oh.extract_summary("{{Infobox weapon\n| dmg = " + text + "\n}}\n" + text)

    # Renderer surface on hostile field values.
    fields = {"type": text, "rarity": text[:40], "weapon_features": text, "env_electricity": text[:8]}
    entity = {
        "name": text[:80],
        "alias": text[80:140],
        "kind": fdp.ConsumeUnicodeNoSurrogates(12) or "item",
        "type": text[:30],
        "summary": text,
        "url": text[:200],
        "fields": fields,
        "tag_list": [text[:24]],
        "matched": "fuzzy",
    }
    oh.format_entity(entity)
    oh.format_search({text[:16]: [(text[:24], text[:16])]}, text)
    oh.format_stats(
        {"ready": True, "entities": 1, "kinds": {text[:8]: 1}, "pages_seen": 2, "collected_at": 1, "latest_revision": text[:24]}
    )
    for topic in oh.INFO_TOPICS:
        oh.format_info(topic, None)

    # Index build from a fully attacker-shaped payload.
    payload = {
        "collected_at": 1,
        "pages": {
            text[:64] or "x": {
                "wikitext": "{{Infobox " + text[:16] + "\n| type = " + text[:32] + "\n| rarity = " + text[:16] + "\n}}\n" + text,
                "revision": text[:32],
                "pageid": 1,
                "tags": [text[:16]],
            },
            "Null": {"wikitext": None, "revision": None, "tags": None},
        },
    }
    db = _database()
    db.build(payload)
    db.find(text)
    db.find(text, (text[:8],))
    db.suggestions(text)
    db.suggestions(text[:6], ("weapon", "item"))
    db.search(text)
    db.random_entity(text[:6] or None)
    db.by_kind(text[:6])
    db.kind_counts()
    db.stats()
    db.metadata()


def main() -> None:
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()


if __name__ == "__main__":
    main()
