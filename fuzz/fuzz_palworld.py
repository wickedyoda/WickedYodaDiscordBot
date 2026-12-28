"""Atheris fuzz harness for the Palworld data index and formatters.

``app.palworld`` parses third-party JSON (downloaded from palsphere.app) and then
answers arbitrary user-typed queries against it. Both halves run on
attacker-influenced input: a malformed dump could crash the sync task, and a
pathological query string could hang or throw inside lookup, breeding maths or
the Discord formatters. Any unhandled exception here is a real crash in the bot.

Run locally::

    python fuzz/fuzz_palworld.py -max_total_time=60

Run under ClusterFuzzLite: see ``.clusterfuzzlite/build.sh``.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

for candidate in (Path(__file__).resolve().parent.parent, Path.cwd()):
    if (candidate / "app").is_dir():
        sys.path.insert(0, str(candidate))
        break

import atheris  # noqa: E402 - sys.path must be set before importing app/palworld

with atheris.instrument_imports():
    from app import palworld as pw


def _payload(text: str) -> dict:
    """Build a syntactically valid but content-controlled dataset bundle."""
    return {
        "species": {
            "gameVersion": text[:8],
            "extractedAt": text[:24],
            "species": [
                {
                    "codename": text,
                    "displayName": text[:64],
                    "zukanIndex": 1,
                    "elements": [text[:16]],
                    "combiRank": len(text) % 5000,
                    "isBreedable": bool(len(text) % 2),
                    "stats": {"hp": len(text)},
                    "workSuitability": [{"key": text[:8], "label": text[:16], "level": 3}],
                    "partnerSkill": {"title": text[:32], "description": text},
                    "activeSkills": [{"name": text[:32], "element": text[:8], "power": 5, "level": 1}],
                    "variants": [{"name": text[:16], "kind": text[:8], "gameIndex": 1}],
                }
            ],
        },
        "items": {
            "groups": [
                {
                    "id": text,
                    "displayName": text[:64],
                    "category": text[:16],
                    "typeA": text[:16],
                    "description": text,
                    "weight": len(text),
                    "maxStack": 1,
                    "price": len(text),
                    "variants": [{"codename": text, "name": f"{text} +1", "tier": 1, "rarity": text[:8]}],
                }
            ]
        },
        "recipes": {
            "recipes": [
                {
                    "productId": text,
                    "productCount": 1,
                    "workAmount": float(len(text)),
                    "materials": [{"codename": text, "displayName": text[:32], "count": 2}],
                    "stations": [{"displayName": text[:32]}],
                }
            ]
        },
        "skills": {
            "activeSkills": [{"codename": text, "name": text[:32], "element": text[:8], "pals": [{"displayName": text}]}],
            "passiveSkills": [{"id": text, "name": text[:32], "description": text, "rank": 1}],
            "partnerSkills": [{"codename": text, "title": text[:32], "pal": {"displayName": text}}],
        },
        "breeding-unique": {
            "uniqueCombos": [
                {"child": text, "childName": text[:32], "parentA": text, "parentAName": text[:32], "parentB": "x", "parentBName": "Xx"}
            ]
        },
    }


_DB: pw.PalworldDatabase | None = None


def _database() -> pw.PalworldDatabase:
    global _DB
    if _DB is None:
        directory = tempfile.mkdtemp(prefix="palworld-fuzz-")
        _DB = pw.PalworldDatabase(str(Path(directory) / "palworld.db"), cache_dir=str(Path(directory) / "raw"))
    return _DB


def TestOneInput(data: bytes) -> None:
    fdp = atheris.FuzzedDataProvider(data)
    text = fdp.ConsumeUnicodeNoSurrogates(fdp.ConsumeIntInRange(0, 512))

    pw.normalize_name(text)
    for topic in pw.INFO_TOPICS:
        pw.format_info(topic, None)

    payload = _payload(text)
    if fdp.ConsumeBool():
        # Malformed structures must be skipped, not crash the sync task.
        payload["species"]["species"] = [fdp.ConsumeUnicodeNoSurrogates(64)]
        payload["items"]["groups"] = [{"displayName": None}]
        payload["skills"]["activeSkills"] = [json.dumps(text)[:64]]
    db = _database()
    db.build(payload)

    db.get_pal(text)
    db.get_item(text)
    db.get_skill(text)
    db.suggestions("pals", text, 5)
    db.search(text, 5)
    db.breed(text, fdp.ConsumeUnicodeNoSurrogates(32))
    db.element_counts()
    db.work_counts()
    db.stats()
    db.random_pal()

    pal = db.get_pal(text[:64]) or {"name": text, "elements": text}
    item = db.get_item(text[:64]) or {"name": text, "category": text}
    skill = db.get_skill(text[:64]) or {"name": text, "kind": "active"}
    pw.format_pal(pal, db.pal_skill_list(str(pal.get("name", "")), 5))
    pw.format_item(item, db.item_recipe(str(item.get("id", ""))), (db.item_usage(str(item.get("id", ""))) or [{}])[0])
    pw.format_skill(skill, *db.skill_pals(str(skill.get("key", ""))))
    pw.format_breed(db.breed(text, text[::-1]))
    pw.format_search(db.search(text), text)
    pw.format_stats(db.stats())


def main() -> None:
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()


if __name__ == "__main__":
    main()
