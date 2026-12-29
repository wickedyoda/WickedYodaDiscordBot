"""Generic wiki game databases: template parsing, ingest, queries, rendering."""

from __future__ import annotations

import json
import time

import pytest

import app.wikigame as wg
from app.wikigame import (
    ARKSA,
    ARKSE,
    CIV6,
    DATABASE_SPECS,
    GAME_SPECS,
    GTAV,
    R6S,
    REPO,
    SHARED_SPECS,
    SKYRIM,
    GameSpec,
    KindSpec,
    WikiGameDatabase,
    build_databases,
    expand_shorthand,
    format_entity,
    format_info,
    format_search,
    format_stats,
    parse_template,
)

HERO = """{{Infobox/Hero
|title        = Nyx
|image        = [[File:Nyx.png|25px|link=Heroes]]
|role         = Support
|difficulty   = 2
|health       = 175
}}
Nyx is a support hero who keeps the team alive through the longest fights on the roster.
"""

WEAPON = """{{Infobox weapon|name=Longshot|damage=42|fire_rate=0.8|magazine=6|class=Sniper}}
The Longshot is a bolt-action sniper rifle with a punishing headshot multiplier.
"""

QUEST = """{{Infobox quest
|level = 12
|reward = 500 gold
}}
The Broken Blade sends the player into the old mine to recover a family heirloom.
"""


def _spec() -> GameSpec:
    return GameSpec(
        key="demo",
        label="Demo Game",
        emoji="🧪",
        api_url="https://example.invalid/api.php",
        page_base="https://example.invalid/wiki/",
        attribution="Data: [Demo Wiki](https://example.invalid), CC BY-SA",
        kinds=(
            KindSpec("hero", "Hero", "Heroes", "🦸", categories=("Heroes",), templates=("infobox/hero",)),
            KindSpec("weapon", "Weapon", "Weapons", "🔫", categories=("Weapons",), templates=("infobox weapon",)),
            KindSpec(
                "quest",
                "Quest",
                "Quests",
                "📜",
                templates=("infobox quest",),
                links_from=("Template:Demo quests",),
                require_categories=("Quests",),
            ),
        ),
        suffix=" (Demo)",
    )


class FakeClient:
    def __init__(self, categories: dict[str, list[str]], pages: dict[str, str], marker: str = "2026-01-01T00:00:00Z") -> None:
        self.categories = categories
        self.wikitext = pages
        self.marker = marker
        self.fail = False

    def paginate(self, params: dict, list_key: str, field: str = "title", cap: int = 6000) -> list[str]:
        if params.get("cmtype") == "subcat":
            return []
        category = str(params.get("cmtitle", "")).replace("Category:", "")
        return list(self.categories.get(category, []))[:cap]

    def pages(self, titles: list[str]) -> dict[str, dict]:
        if self.fail:
            raise RuntimeError("wiki down")
        out: dict[str, dict] = {}
        for title in titles:
            text = self.wikitext.get(title)
            if text is not None:
                out[title] = {"wikitext": text, "revision": "2026-01-01T00:00:00Z"}
        return out

    def upstream_marker(self) -> str:
        return self.marker


def _client() -> FakeClient:
    return FakeClient(
        categories={
            "Heroes": ["Nyx (Demo)", "List of heroes", "Old Hero (Demo)"],
            "Weapons": ["Longshot (Demo)"],
            "Quests": ["The Broken Blade (Demo)", "Cut Quest (Demo)"],
        },
        pages={
            "Nyx (Demo)": HERO,
            "Old Hero (Demo)": "Old Hero is a retired hero who no longer appears in the roster at all.",
            "List of heroes": "List of heroes is an index page and must not become a record.",
            "Longshot (Demo)": WEAPON,
            "The Broken Blade (Demo)": QUEST,
            "Cut Quest (Demo)": QUEST,
            "Template:Demo quests": "{| class=navbox\n| [[The Broken Blade (Demo)]] || [[Cut Quest (Demo)]] || [[Heroes]]\n|}",
        },
    )


def _db(tmp_path, client: FakeClient | None = None) -> WikiGameDatabase:
    spec = _spec()
    return WikiGameDatabase(
        spec,
        str(tmp_path / "demo.db"),
        cache_dir=str(tmp_path / "demo_raw"),
        client=client or _client(),
    )


# --------------------------------------------------------------------- templates


def test_parse_template_handles_slash_names_and_image_params() -> None:
    name, fields = parse_template(HERO, ("infobox/hero",))
    assert name == "infobox/hero"
    assert fields["role"] == "Support"
    assert fields["health"] == "175"
    assert "image" not in fields  # the File: embed strips to nothing, so the key is dropped


def test_parse_template_handles_compact_single_line_templates() -> None:
    _, fields = parse_template(WEAPON, ("infobox weapon",))
    assert fields == {"name": "Longshot", "damage": "42", "fire rate": "0.8", "magazine": "6", "class": "Sniper"}


def test_parse_template_ignores_templates_that_are_not_accepted() -> None:
    text = "{{Stub}}\n{{Infobox quest|level=3}}\n"
    name, fields = parse_template(text, ("infobox hero",))
    assert name == ""
    assert fields == {}
    assert parse_template(text, ("infobox quest",))[1] == {"level": "3"}


def test_parse_template_tracks_nested_braces_and_links() -> None:
    text = """{{Infobox hero
|title = [[Nyx|The Nyx]] {{small|v2}}
|family = {{flag|Lore}}
|note = {{plain|a|b}}
}}
"""
    _, fields = parse_template(text, ("infobox hero",))
    assert fields["title"] == "The Nyx"  # {{small|v2}} is a template and strips out
    assert "note" not in fields  # purely templated values are dropped
    assert "family" not in fields


# ------------------------------------------------------------------------ ingest


def test_ingest_indexes_kinds_and_skips_list_pages(tmp_path) -> None:
    db = _db(tmp_path)
    result = db.refresh(force=True)
    assert result["status"] == "ok"
    assert result["counts"] == {"hero": 2, "weapon": 1, "quest": 2}
    assert result["ready"] is True
    names = {entity["name"] for entity in db.by_kind("hero", limit=10)}
    assert names == {"Nyx", "Old Hero"}  # "(Demo)" suffix stripped, index page dropped


def test_quest_kind_uses_navbox_links_restricted_to_category(tmp_path) -> None:
    client = _client()
    client.categories["Quests"] = ["The Broken Blade (Demo)"]  # Cut Quest is linked but not categorised
    db = _db(tmp_path, client)
    db.refresh(force=True)
    assert [entity["name"] for entity in db.by_kind("quest", limit=10)] == ["The Broken Blade"]


def test_refresh_uses_the_cache_and_reports_fresh(tmp_path) -> None:
    client = _client()
    db = _db(tmp_path, client)
    db.refresh(force=True)
    client.fail = True
    second = db.refresh()
    assert second["status"] == "fresh"
    assert second["entities"] == 5


def test_refresh_falls_back_to_last_good_dump_when_wiki_fails(tmp_path) -> None:
    client = _client()
    db = _db(tmp_path, client)
    db.refresh(force=True)
    client.fail = True
    result = db.refresh(force=True)
    assert result["status"] == "ok"  # rebuilt from the cached dump
    assert result["entities"] == 5


def test_refresh_error_is_reported_when_nothing_is_cached(tmp_path) -> None:
    client = _client()
    client.fail = True
    db = _db(tmp_path, client)
    result = db.refresh(force=True)
    assert result["status"] == "error"
    assert "wiki down" in result["error"]
    assert db.ready() is False


def test_upstream_marker_and_metadata_round_trip(tmp_path) -> None:
    db = _db(tmp_path)
    db.refresh(force=True)
    stats = db.stats()
    assert stats["upstream_marker"] == "2026-01-01T00:00:00Z"
    assert stats["pages_seen"] == 5  # four articles plus the navbox template page
    assert stats["game_version"] == "Demo Game"
    marker_db = _db(tmp_path, FakeClient({}, {}, marker="2026-02-02T00:00:00Z"))
    assert marker_db.upstream_marker() == "2026-02-02T00:00:00Z"


# ----------------------------------------------------------------------- queries


def test_find_exact_partial_and_fuzzy(tmp_path) -> None:
    db = _db(tmp_path)
    db.refresh(force=True)
    exact = db.find("nyx")
    assert exact["name"] == "Nyx" and exact["matched"] == "exact"
    partial = db.find("long")
    assert partial["name"] == "Longshot" and partial["matched"] in {"partial", "fuzzy"}
    fuzzy = db.find("longshott")
    assert fuzzy is not None and fuzzy["matched"] == "fuzzy"


def test_find_respects_kind_scope(tmp_path) -> None:
    db = _db(tmp_path)
    db.refresh(force=True)
    assert db.find("nyx", ("weapon",)) is None
    assert db.find("nyx", ("hero",))["name"] == "Nyx"


def test_suggestions_search_and_random(tmp_path) -> None:
    db = _db(tmp_path)
    db.refresh(force=True)
    assert "Longshot" in db.suggestions("long")
    assert db.suggestions("", ("hero",), limit=5) == ["Nyx", "Old Hero"]
    results = db.search("longshot")
    assert any(name == "Longshot" for items in results.values() for name, _ in items)
    picked = db.random_entity("weapon")
    assert picked is not None and picked["kind"] == "weapon"


def test_kind_counts(tmp_path) -> None:
    db = _db(tmp_path)
    db.refresh(force=True)
    assert db.kind_counts() == {"hero": 2, "quest": 2, "weapon": 1}


# --------------------------------------------------------------------- rendering


def test_format_entity_carries_fields_link_and_attribution(tmp_path) -> None:
    db = _db(tmp_path)
    db.refresh(force=True)
    text = format_entity(db.find("nyx"), _spec())
    assert "## 🦸 **Nyx**" in text and "\nHero" in text
    assert "Role: Support" in text
    assert "https://example.invalid/wiki/Nyx_" in text
    assert "Data: [Demo Wiki]" in text


def test_format_entity_flags_fuzzy_matches(tmp_path) -> None:
    db = _db(tmp_path)
    db.refresh(force=True)
    text = format_entity(db.find("longshott"), _spec())
    assert text.startswith("-# 🔎 No exact match")


def test_format_stats_search_and_info(tmp_path) -> None:
    db = _db(tmp_path)
    db.refresh(force=True)
    stats = format_stats(db.stats(), _spec())
    assert "Demo Game" in stats and "5 records from 5 wiki pages" in stats
    found = format_search(db.search("longshot"), "longshot", _spec())
    assert found and "Longshot" in found and "Data: [Demo Wiki]" in found
    info = format_info(_spec(), db.stats())
    assert "/demo hero <name>" in info and "Heroes (2)" in info


def test_format_functions_survive_missing_data() -> None:
    assert "not indexed" in format_stats({"ready": False}, _spec()).lower()
    assert format_search({}, "nothing", _spec()) is None
    info = format_info(_spec())
    assert "/demo weapon" in info


# ------------------------------------------------------------------------ specs


@pytest.mark.parametrize("spec", [R6S, GTAV, SKYRIM, ARKSE, ARKSA, REPO, CIV6])
def test_every_game_spec_is_complete(spec: GameSpec) -> None:
    assert spec.key.islower() and " " not in spec.key
    assert spec.api_url.startswith("https://") and spec.page_base.startswith("https://")
    assert "CC BY" in spec.attribution
    assert spec.kinds, f"{spec.key} has no kinds"
    keys = [kind.key for kind in spec.kinds]
    assert len(keys) == len(set(keys))
    for kind in spec.kinds:
        assert kind.label and kind.plural and kind.emoji
        assert kind.categories or kind.links_from, f"{spec.key}/{kind.key} has no source"
        assert kind.templates, f"{spec.key}/{kind.key} accepts no infobox template"


def test_game_specs_registry_and_shared_ark_catalog() -> None:
    assert set(GAME_SPECS) == {"r6s", "gtav", "skyrim", "arkse", "arksa", "repo", "civ6"}
    assert SHARED_SPECS == {"arksa": "arkse"}
    assert ARKSA.kinds is ARKSE.kinds
    assert {spec.key for spec in DATABASE_SPECS} == {"r6s", "gtav", "skyrim", "arkse", "repo", "civ6"}


def test_build_databases_creates_one_index_per_spec(tmp_path) -> None:
    databases = build_databases(str(tmp_path))
    assert set(databases.databases) == {"r6s", "gtav", "skyrim", "arkse", "repo", "civ6"}
    for key, db in databases.databases.items():
        assert db.spec.key == key
        assert db.db_path.endswith(f"{key}.db")
        assert db.ready() is False


def test_stats_after_build_shape(tmp_path) -> None:
    db = _db(tmp_path)
    db.refresh(force=True)
    stats = db.stats()
    assert stats["kinds"] == json.loads(json.dumps({"hero": 2, "weapon": 1, "quest": 2}))
    assert int(stats["collected_at"]) <= int(time.time())


def test_expand_shorthand_replaces_game_templates_and_wikipedia_links() -> None:
    gtav = expand_shorthand("featured in {{V}} and {{O}}; see {{w|Grand Theft Auto Online|GTA Online}}.", GTAV)
    assert gtav == "featured in Grand Theft Auto V and Grand Theft Auto Online; see GTA Online."
    skyrim = expand_shorthand("appears in {{Skyrim}}.", SKYRIM)
    assert skyrim == "appears in Skyrim."
    civ6 = expand_shorthand("+1 {{Production6}} towards {{District6}}s.", CIV6)
    assert civ6 == "+1 Production towards Districts."
    assert expand_shorthand("keeps {{Unknown|arg}} alone", GTAV) == "keeps {{Unknown|arg}} alone"


def test_format_entity_never_truncates_the_attribution(tmp_path) -> None:
    db = _db(tmp_path)
    db.refresh(force=True)
    entity = db.find("nyx")
    entity["fields"] = {f"stat {index}": "x" * 240 for index in range(20)}
    text = format_entity(entity, _spec())
    assert len(text) <= 1950
    assert text.endswith(_spec().attribution)


def test_image_style_fields_are_dropped_from_rendering() -> None:
    lines = wg.field_lines({"front image": "Adder-GTAV-front.png", "rear image": "x.png", "price": "$1,000,000"})
    assert lines == ["Price: $1,000,000"]


def test_both_wiki_indexes_share_the_sqlite_store_base() -> None:
    from app.oncehuman import OnceHumanDatabase
    from app.wikiindex import WikiIndexStore

    assert issubclass(WikiGameDatabase, WikiIndexStore)
    assert issubclass(OnceHumanDatabase, WikiIndexStore)
    # the shared base owns the query plumbing; each index keeps its own hydrate/schema
    for name in ("_connect", "close", "ready", "metadata", "set_meta", "suggestions", "random_entity"):
        assert name in WikiIndexStore.__dict__, name
        assert name not in WikiGameDatabase.__dict__, name
        assert name not in OnceHumanDatabase.__dict__, name
