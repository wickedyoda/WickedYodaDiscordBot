"""Once Human wiki ingest: parsing, indexing, lookup, rendering, resilience."""

from __future__ import annotations

import json
import time

import pytest

from app.oncehuman import (
    ATTRIBUTION,
    INFO_TOPICS,
    MediaWikiClient,
    OnceHumanDatabase,
    extract_summary,
    format_entity,
    format_info,
    format_search,
    format_stats,
    normalize_name,
    parse_infobox,
    strip_markup,
)

DEVIA = """{{Infobox deviation
| quote = A pot that sweats ice.
| type = Crafting
| utility = Tactical Item
| item = Sticky Ice Crystal
| env_electricity = 1
| pve_only = 1
}}
== Summary ==
'''Ice Pot''' is a Crafting [[Deviation]] that generates Sticky Ice Crystal for tactical items.

{{SomeTemplate|a=1}}
== How To Obtain ==
Found in cold biomes.
"""

WEAPON = """{{Infobox weapon
| weapon_type = Ranged
| rarity = Legendary
| style = Wanderer
| dmg = 36x5
| fire_rate = 720
| magazine_capacity = 40
| crit_rate = 10
| crit_dmg = 25
| weapon_features = * Hits apply Power Surge. * Second line here.
}}
== Overview ==
The is a Legendary rarity, ???-styled assault rifle placeholder sentence that must be rejected.
This rifle fires fast and shreds weakspots on meta-humans while keeping good vertical recoil control.
"""

ARMOR = """{{Infobox armor
| name = Agent Helmet
| armor_type = Helmet
| rarity = Epic
| style = Wanderer
| hp = 54-531
| pollution_resist = 9-21
| psi_intensity = 14-83
| armor_features = *1 - Head DMG Reduction +10%.
}}
The armor set grants effects (perks) to the player character depending on how many pieces are equipped.
"""

NPC = """{{Infobox npc
| type = Story
| location = Deadsville
| coordinates = 6017,-5514
}}
Claire is a well-connected, well-travelled NPC; early game players rely on her for direction and story beats.
"""

LOCATION = """{{Infobox location
| type = Settlement
| region = Vena Fjord
| coordinates = -68, 6587
}}
A ruined farmstead on the frozen edge of Vena Fjord, patrolled by scavengers and worth a quick loot sweep.
"""

ITEM = """{{Infobox item
| type = Food
| category = Consumables
| rarity = Rare
| stack_size = 100
| weight = 0.010
| status_energy = +5
}}
For further information on animal foraging, refer to Animals#Foraging.
"""

PAGES = {
    "Ice Pot": DEVIA,
    "AUG - Electron Cloud": WEAPON,
    "Agent Set": ARMOR,
    "Claire": NPC,
    "Abandoned Farm": LOCATION,
    "Acorn": ITEM,
}
TAGS = {
    "Ice Pot": ["Deviation"],
    "AUG - Electron Cloud": ["Weapon"],
    "Agent Set": ["Armor"],
    "Claire": ["NPC"],
    "Abandoned Farm": ["Location"],
    "Acorn": ["Food", "Materials"],
}


def _payload() -> dict:
    return {
        "collected_at": 1_770_000_000,
        "pages": {
            title: {"wikitext": text, "revision": f"2026-01-0{index}T00:00:00Z", "pageid": index, "tags": TAGS[title]}
            for index, (title, text) in enumerate(PAGES.items(), start=1)
        },
    }


@pytest.fixture()
def db(tmp_path) -> OnceHumanDatabase:
    store = OnceHumanDatabase(str(tmp_path / "oh.db"), cache_dir=str(tmp_path / "raw"))
    store.build(_payload())
    return store


def test_normalize_and_markup_stripping() -> None:
    assert normalize_name("  Agent's  Set!! ") == "agents set"
    assert strip_markup("See [[Deviation/Crafting List|Crafting Deviation]] and {{wip}} too.") == "See Crafting Deviation and too."
    assert "<ref" not in strip_markup("Fact<ref name=x>note</ref> here that survives the sentence length check.")


def test_parse_infobox_reads_parameters() -> None:
    kind, fields = parse_infobox(DEVIA)
    assert kind == "deviation"
    assert fields["type"] == "Crafting"
    assert fields["item"] == "Sticky Ice Crystal"
    assert fields["env_electricity"] == "1"


def test_extract_summary_skips_low_quality() -> None:
    assert "Ice Pot" in extract_summary(DEVIA)
    weapon_summary = extract_summary(WEAPON)
    assert "placeholder" not in weapon_summary  # 'The is a ... ???' line rejected
    assert "shreds weakspots" in weapon_summary
    assert extract_summary(ITEM) == ""  # only a 'For further information' pointer


def test_build_counts_by_kind(db: OnceHumanDatabase) -> None:
    stats = db.stats()
    assert stats["ready"] is True
    assert stats["entities"] == 6
    assert stats["kinds"]["deviation"] == 1 and stats["kinds"]["weapon"] == 1 and stats["kinds"]["item"] == 1


def test_lookup_scoped_by_kind_and_fuzzy(db: OnceHumanDatabase) -> None:
    assert db.find("ice pot", ("deviation",))["name"] == "Ice Pot"
    assert db.find("ice", ("deviation",))["name"] == "Ice Pot"
    assert db.find("ice pot", ("weapon",)) is None  # wrong catalog
    assert db.find("AUG - Electron")["matched"] == "partial"
    assert db.find("Ice Pott")["name"] == "Ice Pot"
    assert db.find("Ice Pott")["matched"] == "fuzzy"
    assert db.find("zzzzqqqwww") is None


def test_alias_and_tags(db: OnceHumanDatabase) -> None:
    armor = db.find("agent set", ("armor",))
    assert armor["name"] == "Agent Set"
    assert armor["alias"] == "Agent Helmet"
    assert "Also listed as: Agent Helmet" in format_entity(armor)
    assert armor["tag_list"] == ["Armor"]
    # the alias is still findable
    assert db.find("Agent Helmet")["name"] == "Agent Set"


def test_suggestions_and_search(db: OnceHumanDatabase) -> None:
    assert db.suggestions("aug", ("weapon",)) == ["AUG - Electron Cloud"]
    assert "Abandoned Farm" in db.suggestions("farm")
    assert db.suggestions("", ("deviation",)) == ["Ice Pot"]
    results = db.search("craft")
    assert "Deviation" in results or "Item" in results
    text = format_search(results, "craft")
    assert text and ATTRIBUTION in text
    assert db.search("qqqzzz") == {}
    assert format_search({}, "qqq") is None


def test_entity_rendering_is_capped_and_attributed(db: OnceHumanDatabase) -> None:
    for kind, name in [
        ("deviation", "ice pot"),
        ("weapon", "aug"),
        ("armor", "agent"),
        ("npc", "claire"),
        ("location", "farm"),
        ("item", "acorn"),
    ]:
        entity = db.find(name, (kind,))
        assert entity, (kind, name)
        text = format_entity(entity)
        assert ATTRIBUTION in text
        assert len(text) <= 1950
        assert "fandom.com/wiki/" in text
    weapon = format_entity(db.find("aug", ("weapon",)))
    assert "Fire rate: 720" in weapon and "Magazine: 40" in weapon
    assert "Ice Pot" in format_entity(db.find("ice pot", ("deviation",)))
    assert "Produces: Sticky Ice Crystal" in format_entity(db.find("ice pot", ("deviation",)))
    assert "Sell (Links)" not in format_entity(db.find("acorn", ("item",)))  # quote/flavour dropped


def test_random_and_kind_filters(db: OnceHumanDatabase) -> None:
    assert db.random_entity() is not None
    assert db.random_entity("deviation")["kind"] == "deviation"
    assert db.by_kind("weapon")[0]["name"] == "AUG - Electron Cloud"


def test_info_topics_render(db: OnceHumanDatabase) -> None:
    for topic in INFO_TOPICS:
        text = format_info(topic, db)
        assert text and ATTRIBUTION in text and len(text) <= 1950
    assert "🎮 **Once Human commands**" in format_info("commands", db)
    assert "not loaded yet" in format_stats({"ready": False})
    assert "Once Human database" in format_stats(db.stats())


class FakeClient:
    """MediaWiki-shaped responses: pages keyed by page id, like the real API."""

    def __init__(self, *, fail: bool = False) -> None:
        self.calls = 0
        self.fail = fail

    def paginate(self, params, list_key, field="title", cap=6000):  # noqa: ANN001, ARG002
        if self.fail:
            raise RuntimeError("network down")
        return list(PAGES.keys())

    def pages(self, titles):  # noqa: ANN001
        self.calls += 1
        if self.fail:
            raise RuntimeError("network down")
        return {
            title: {"wikitext": PAGES[title], "revision": "2026-01-01T00:00:00Z", "pageid": index}
            for index, title in enumerate(titles, start=1)
            if title in PAGES
        }

    def upstream_marker(self):  # noqa: ANN001
        return "2026-02-01T00:00:00Z"


def test_collect_and_refresh_pipeline(tmp_path) -> None:
    store = OnceHumanDatabase(str(tmp_path / "pipe.db"), cache_dir=str(tmp_path / "pipe_raw"), client=FakeClient())
    result = store.refresh()
    assert result["status"] == "ok"
    assert result["entities"] == 6
    assert result["upstream_marker"] == "2026-02-01T00:00:00Z"
    # cached dump is reused without touching the network again
    cached = store.refresh()
    assert cached["status"] == "fresh"
    forced = store.refresh(force=True)
    assert forced["status"] == "ok"
    dump = json.loads((tmp_path / "pipe_raw" / "wiki-dump.json").read_text())
    assert dump["page_count"] == 6


def test_refresh_falls_back_to_cached_dump(tmp_path) -> None:
    good = FakeClient()
    store = OnceHumanDatabase(str(tmp_path / "fb.db"), cache_dir=str(tmp_path / "fb_raw"), client=good)
    assert store.refresh()["status"] == "ok"
    broken = OnceHumanDatabase(str(tmp_path / "fb.db"), cache_dir=str(tmp_path / "fb_raw"), client=FakeClient(fail=True))
    result = broken.refresh(force=True)
    assert result["status"] == "ok"  # served from the last good dump
    assert broken.ready()


def test_refresh_error_when_nothing_cached(tmp_path) -> None:
    store = OnceHumanDatabase(str(tmp_path / "bad.db"), cache_dir=str(tmp_path / "bad_raw"), client=FakeClient(fail=True))
    result = store.refresh()
    assert result["status"] == "error"
    assert "network down" in result["error"]
    assert store.ready() is False
    assert "not loaded yet" in format_stats(store.stats())


def test_upstream_marker_uses_recentchanges() -> None:
    seen = {}

    def fetcher(params: dict) -> dict:
        seen.update(params)
        return {"query": {"recentchanges": [{"timestamp": "2026-03-04T05:06:07Z"}]}}

    client = MediaWikiClient(fetcher=fetcher)
    assert client.upstream_marker() == "2026-03-04T05:06:07Z"
    assert seen["list"] == "recentchanges"


def test_upstream_marker_failure_is_silent() -> None:
    def fetcher(params: dict) -> dict:  # noqa: ARG001
        raise RuntimeError("boom")

    assert MediaWikiClient(fetcher=fetcher).upstream_marker() == ""


def test_fresh_refresh_backfills_upstream_marker(tmp_path) -> None:
    client = FakeClient()
    store = OnceHumanDatabase(str(tmp_path / "bk.db"), cache_dir=str(tmp_path / "bk_raw"), client=client)
    payload = _payload()
    payload["collected_at"] = int(time.time())  # young index, so refresh() treats it as fresh
    store.build(payload)  # index exists but no marker stored yet
    assert not store.metadata().get("upstream_marker")
    result = store.refresh()
    assert result["status"] == "fresh"
    assert store.metadata()["upstream_marker"] == "2026-02-01T00:00:00Z"


def test_mediawiki_pages_maps_ids_to_titles() -> None:
    payload = {
        "query": {
            "pages": {
                "501": {
                    "pageid": 501,
                    "title": "Ice Pot",
                    "revisions": [{"timestamp": "2026-01-01T00:00:00Z", "slots": {"main": {"*": DEVIA}}}],
                },
                "502": {"pageid": 502, "title": "Ghost", "missing": True},
            },
            "redirects": [{"from": "Icepot", "to": "Ice Pot"}],
        }
    }
    client = MediaWikiClient(fetcher=lambda params: payload)
    out = client.pages(["Ice Pot", "Icepot", "Ghost", "Absent"])
    assert set(out) == {"Ice Pot"}
    assert out["Ice Pot"]["pageid"] == 501


def test_bot_registers_oncehuman_commands() -> None:
    import bot as bot_module
    from core.bot_constants import COMMAND_PERMISSION_METADATA

    group = bot_module.bot.tree.get_command("oncehuman")
    assert group is not None
    assert {command.name for command in group.commands} == {
        "deviation",
        "weapon",
        "armor",
        "item",
        "npc",
        "location",
        "search",
        "random",
        "info",
        "status",
        "sync",
    }
    assert COMMAND_PERMISSION_METADATA["oncehuman_sync"]["default_policy"] == "moderator"
    assert COMMAND_PERMISSION_METADATA["oncehuman_deviation"]["default_policy"] == "public"
    assert "oncehuman" in bot_module.GAME_DATA.entries


def test_autocomplete_uses_the_index(db: OnceHumanDatabase, monkeypatch) -> None:
    import bot as bot_module

    monkeypatch.setattr(bot_module, "ONCEHUMAN_DB", db)
    assert [choice.name for choice in bot_module.oncehuman_choices("weapon", "aug")] == ["AUG - Electron Cloud"]
    assert [choice.name for choice in bot_module.oncehuman_choices("npc", "")] == ["Claire"]
    assert bot_module.oncehuman_choices("deviation", "qqqq") == []


def test_attribution_pins_the_netease_game_identity() -> None:
    """Once Human is ambiguous; our data is the NetEase title (Starry Studio, 2024)."""
    assert "Starry Studio" in ATTRIBUTION
    assert "NetEase" in ATTRIBUTION
    assert "Starline" not in ATTRIBUTION
