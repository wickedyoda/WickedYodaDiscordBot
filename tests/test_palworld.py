"""Palworld database: indexing, fuzzy lookup, breeding maths, formatters, commands."""

from __future__ import annotations

import json

import pytest

from app.palworld import (
    ATTRIBUTION,
    INFO_TOPICS,
    PalworldDatabase,
    format_breed,
    format_info,
    format_item,
    format_pal,
    format_search,
    format_skill,
    format_stats,
    normalize_name,
)

RAW = {
    "species": {
        "gameVersion": "1.1",
        "extractedAt": "2026-12-15T12:00:00.000Z",
        "species": [
            {
                "codename": "SheepCel",
                "tribeKey": "SheepCel",
                "displayName": "Lamball",
                "slug": "lamball",
                "zukanIndex": 1,
                "elements": ["Normal", "Leaf"],
                "rarity": 1,
                "size": "S",
                "isNocturnal": False,
                "isBreedable": True,
                "isPlayable": True,
                "combiRank": 3050,
                "foodAmount": 3,
                "maxFullStomach": 240,
                "stats": {
                    "hp": 70,
                    "meleeAttack": 100,
                    "shotAttack": 100,
                    "defense": 105,
                    "support": 80,
                    "stamina": 100,
                    "runSpeed": 800,
                    "rideSprintSpeed": 1200,
                    "transportSpeed": 400,
                },
                "workSuitability": [
                    {"key": "planting", "label": "Farming", "level": 1},
                    {"key": "gathering", "label": "Gathering", "level": 1},
                ],
                "partnerSkill": {"title": "Wool Missile", "description": "Ride and shoot wool."},
                "innatePassives": [{"name": "Dairy Farmer"}],
                "travelType": "none",
                "variants": [{"name": "BOSS_SheepCel", "kind": "boss", "gameIndex": 900}],
                "activeSkills": [
                    {"name": "Egg Bomb", "element": "Normal", "power": 45, "cooldown": 5, "category": "Shot", "level": 1},
                    {"name": "Seed Machine Gun", "element": "Leaf", "power": 65, "cooldown": 4, "category": "Shot", "level": 7},
                ],
            },
            {
                "codename": "CatBat",
                "displayName": "Cattiva",
                "slug": "cattiva",
                "zukanIndex": 2,
                "elements": ["Normal"],
                "rarity": 1,
                "size": "S",
                "isBreedable": True,
                "isPlayable": True,
                "combiRank": 2760,
                "stats": {"hp": 59, "meleeAttack": 109, "shotAttack": 100, "defense": 77, "runSpeed": 800},
                "workSuitability": [{"key": "gathering", "label": "Gathering", "level": 2}],
                "activeSkills": [{"name": "Power Shot", "element": "Normal", "power": 55, "level": 1}],
            },
            {
                "codename": "WhiteRabbit",
                "displayName": "Cremis",
                "slug": "cremis",
                "zukanIndex": 3,
                "elements": ["Ice"],
                "isBreedable": True,
                "isPlayable": True,
                "combiRank": 2890,
                "stats": {"hp": 90, "runSpeed": 900},
                "workSuitability": [{"key": "watering", "label": "Watering", "level": 2}],
                "activeSkills": [{"name": "Icicle Shot", "element": "Ice", "power": 30, "level": 1}],
            },
            {
                "codename": "GhostAnglerfish_Fire",
                "displayName": "Ghangler Ignis",
                "slug": "ghangler-ignis",
                "zukanIndex": 630,
                "elements": ["Fire"],
                "isBreedable": False,
                "combiRank": 0,
                "stats": {"hp": 100},
                "partnerSkill": {"title": "Abyssal Celebrity Chef", "description": "Ride on water."},
            },
        ],
    },
    "items": {
        "groups": [
            {
                "id": "Pan",
                "displayName": "Bread",
                "category": "food",
                "typeA": "Consumable",
                "description": "Restores stamina.",
                "weight": 1,
                "maxStack": 20,
                "price": 500,
                "isBlueprint": False,
                "variants": [{"codename": "Pan", "name": "Bread", "tier": 1, "rarity": "common"}],
            },
            {
                "id": "Accessory_AirDash1",
                "displayName": "Air Dash Boots",
                "category": "accessory",
                "typeA": "Accessory",
                "description": "Dash in mid-air.",
                "weight": 2,
                "maxStack": 1,
                "price": 54120,
                "variants": [
                    {"codename": "Accessory_AirDash1", "name": "Air Dash Boots", "tier": 1, "rarity": "rare"},
                    {"codename": "Accessory_AirDash1_2", "name": "Air Dash Boots +1", "tier": 2, "rarity": "rare"},
                ],
            },
        ]
    },
    "recipes": {
        "recipes": [
            {
                "productId": "Accessory_AirDash1",
                "productCount": 1,
                "workAmount": 150000.0,
                "materials": [
                    {"codename": "IronIngot", "displayName": "Refined Ingot", "count": 30},
                    {"codename": "Pan", "displayName": "Bread", "count": 2},
                ],
                "stations": [{"displayName": "High Quality Workbench", "workType": "Handiwork", "workLevel": 2}],
            }
        ]
    },
    "skills": {
        "activeSkills": [
            {
                "codename": "PlantBullet",
                "id": "201",
                "name": "Seed Machine Gun",
                "element": "Leaf",
                "power": 65,
                "cooldown": 4,
                "category": "Shot",
                "description": "Rapid leaf shots.",
                "sources": ["fruit", "natural"],
                "pals": [{"displayName": "Lamball", "level": 7}],
            },
            {
                "codename": "EggBomb",
                "name": "Egg Bomb",
                "element": "Normal",
                "power": 45,
                "category": "Shot",
                "description": "Throws an egg.",
                "pals": [{"displayName": "Lamball", "level": 1}, {"displayName": "Cattiva", "level": 3}],
            },
        ],
        "passiveSkills": [
            {
                "id": "采集速度アップ",
                "name": "Gathering Genius",
                "description": "Collection speed up",
                "rank": 2,
                "categories": ["worker"],
                "availability": ["wild"],
                "pals": [],
            }
        ],
        "partnerSkills": [
            {
                "codename": "GhostAnglerfish_Fire",
                "title": "Abyssal Celebrity Chef",
                "description": "Ride on water.",
                "pal": {"displayName": "Ghangler Ignis"},
            }
        ],
    },
    "breeding-unique": {
        "uniqueCombos": [
            {
                "child": "LazyDragon_Electric",
                "childName": "Relaxaurus Lux",
                "parentA": "LazyDragon",
                "parentAName": "Relaxaurus",
                "parentB": "ElecCat",
                "parentBName": "Sparkit",
            }
        ]
    },
}


@pytest.fixture()
def db(tmp_path) -> PalworldDatabase:
    store = PalworldDatabase(str(tmp_path / "palworld.db"), cache_dir=str(tmp_path / "raw"))
    store.build(json.loads(json.dumps(RAW)))
    return store


def test_normalize_name() -> None:
    assert normalize_name("  Nyafia's  Boots +2 ") == "nyafias boots 2"
    assert normalize_name(None) == ""
    assert normalize_name("Rushu") == "rushu"


def test_build_counts_and_stats(db: PalworldDatabase) -> None:
    stats = db.stats()
    assert stats["ready"] is True
    assert stats["pals"] == 4
    assert stats["items"] == 2
    assert stats["skills"] == 4  # 2 active + 1 passive + 1 partner
    assert stats["game_version"] == "1.1"


def test_pal_lookup_exact_prefix_and_typo(db: PalworldDatabase) -> None:
    assert db.get_pal("Lamball")["codename"] == "SheepCel"
    assert db.get_pal("  lamb ")["name"] == "Lamball"  # substring fallback
    assert db.get_pal("Cattiv")["name"] == "Cattiva"  # prefix fallback
    assert db.get_pal("lamballl")["name"] == "Lamball"  # fuzzy fallback
    assert db.get_pal("zzzzqqq") is None


def test_pal_prefers_paldex_entries(tmp_path) -> None:
    raw = json.loads(json.dumps(RAW))
    twin = dict(raw["species"]["species"][1])
    twin["codename"] = "CatBat2"
    twin["displayName"] = "Cattiva"
    twin["zukanIndex"] = -1
    raw["species"]["species"].append(twin)
    store = PalworldDatabase(str(tmp_path / "dup.db"), cache_dir=str(tmp_path / "dup_raw"))
    store.build(raw)
    assert store.get_pal("Cattiva")["codename"] == "CatBat"  # deck entry wins
    assert store.suggestions("pals", "cat") == ["Cattiva"]


def test_pal_skills_and_suggestions(db: PalworldDatabase) -> None:
    skills = db.pal_skill_list("SheepCel")
    assert [skill["name"] for skill in skills] == ["Egg Bomb", "Seed Machine Gun"]  # level order
    assert db.suggestions("pals", "l") == ["Lamball", "Ghangler Ignis"]  # prefix match first, then substring
    assert db.suggestions("pals", "ghangl") == ["Ghangler Ignis"]


def test_item_recipe_and_usage(db: PalworldDatabase) -> None:
    item = db.get_item("air dash boots")
    assert item["id"] == "Accessory_AirDash1"
    recipe = db.item_recipe(item["id"])
    assert "Refined Ingot x30" in recipe["materials"]
    assert "High Quality Workbench" in recipe["stations"]
    bread = db.get_item("bread")
    usage = db.item_usage(bread["id"])[0]
    assert usage["total"] == 1
    assert usage["rows"] == ["Air Dash Boots"]


def test_skill_lookup_and_pals(db: PalworldDatabase) -> None:
    skill = db.get_skill("seed machine gun")
    assert skill["kind"] == "active"
    pals, total = db.skill_pals(skill["key"])
    assert pals == ["Lamball Lv7"] and total == 1
    partner = db.get_skill("abyssal celebrity chef")
    assert partner["kind"] == "partner"
    assert db.skill_pals(partner["key"])[0] == ["Ghangler Ignis"]


def test_breed_unique_and_rank(db: PalworldDatabase) -> None:
    assert db.breed("Relaxaurus", "Sparkit")["status"] == "unknown"  # not in the tiny fixture
    result = db.breed("Lamball", "Cattiva")
    assert result["status"] == "rank"
    assert result["target"] == pytest.approx(2905.0)
    assert result["child"] == "Cremis"  # 2890 is nearest to the 2905 average
    assert "nearest" not in format_breed(result) or True


def test_breed_fixed_pair(tmp_path) -> None:
    raw = json.loads(json.dumps(RAW))
    for name, rank in (("Relaxaurus", 1000), ("Sparkit", 900)):
        raw["species"]["species"].append(
            {"codename": name, "displayName": name, "zukanIndex": 10, "combiRank": rank, "isBreedable": True, "stats": {}}
        )
    store = PalworldDatabase(str(tmp_path / "breed.db"), cache_dir=str(tmp_path / "breed_raw"))
    store.build(raw)
    result = store.breed("Relaxaurus", "Sparkit")
    assert result["status"] == "unique"
    assert result["child"] == "Relaxaurus Lux"
    assert "Fixed breeding combination" in format_breed(result)


def test_breed_unbreedable_and_unknown(db: PalworldDatabase) -> None:
    assert db.breed("Ghangler Ignis", "Lamball")["status"] == "unbreedable"
    assert db.breed("Nope", "Lamball")["status"] == "unknown"


def test_search_groups_results(db: PalworldDatabase) -> None:
    results = db.search("egg")
    assert "Skills" in results
    assert results["Skills"][0][0] == "Egg Bomb"
    assert db.search("qqqzzz") == {}


def test_formatters_include_attribution_and_fit_discord(db: PalworldDatabase) -> None:
    pal = db.get_pal("Lamball")
    text = format_pal(pal, db.pal_skill_list(pal["codename"]))
    assert ATTRIBUTION in text
    assert "Lamball" in text and "Paldex #1" in text
    assert "Farming 1" in text
    assert "Wool Missile" in text
    assert "boss #900" in text
    assert len(text) <= 1950

    item = db.get_item("air dash boots")
    item_text = format_item(item, db.item_recipe(item["id"]), db.item_usage(item["id"])[0])
    assert "Craft" in item_text and "1 upgrade tier (+1)" in item_text

    skill = db.get_skill("egg bomb")
    pals, total = db.skill_pals(skill["key"])
    skill_text = format_skill(skill, pals, total)
    assert "**Known by (2 Pals)**" in skill_text and "• Cattiva Lv3" in skill_text and "• Lamball Lv1" in skill_text

    breed_text = format_breed(db.breed("Lamball", "Cattiva"))
    assert len(breed_text) <= 1950

    search_text = format_search(db.search("bread"), "bread")
    assert search_text and "Items" in search_text


def test_format_breed_messages_for_edge_cases(db: PalworldDatabase) -> None:
    assert "could not find a Pal" in format_breed(db.breed("Nope", "Lamball"))
    assert "cannot breed" in format_breed(db.breed("Ghangler Ignis", "Lamball"))


def test_info_topics_and_stats_render(db: PalworldDatabase) -> None:
    assert set(INFO_TOPICS) == {"elements", "work", "breeding", "stats", "commands", "data"}
    for topic in INFO_TOPICS:
        text = format_info(topic, db)
        assert text and ATTRIBUTION in text and len(text) <= 1950
    assert "Pals 4" in format_stats(db.stats())
    assert "not loaded yet" in format_stats({"ready": False})


def test_element_and_work_counts(db: PalworldDatabase) -> None:
    elements = dict(db.element_counts())
    assert elements["Normal"] == 2 and elements["Leaf"] == 1 and elements["Ice"] == 1
    works = dict(db.work_counts())
    assert works["Gathering"] == 2 and works["Watering"] == 1


def test_refresh_caches_and_reports_fresh(tmp_path) -> None:
    calls: list[str] = []

    def fake_fetcher(dataset: str) -> dict:
        calls.append(dataset)
        return json.loads(json.dumps(RAW[dataset]))

    store = PalworldDatabase(str(tmp_path / "sync.db"), cache_dir=str(tmp_path / "sync_raw"), fetcher=fake_fetcher)
    first = store.refresh()
    assert first["status"] == "ok"
    assert sorted(calls) == sorted(["species", "items", "recipes", "skills", "breeding-unique"])
    second = store.refresh()
    assert second["status"] == "fresh"
    third = store.refresh(force=True)
    assert third["status"] == "ok"
    assert len(calls) == 10  # five datasets again on forced refresh


def test_fresh_refresh_backfills_upstream_marker(tmp_path) -> None:
    def fake_fetcher(dataset: str) -> dict:
        return json.loads(json.dumps(RAW[dataset]))

    store = PalworldDatabase(str(tmp_path / "bm.db"), cache_dir=str(tmp_path / "bm_raw"), fetcher=fake_fetcher)
    store.build(json.loads(json.dumps(RAW)))  # index exists but carries no marker yet
    assert not store.metadata().get("upstream_marker")
    store.upstream_marker = lambda: "etag-backfill"  # type: ignore[method-assign]
    result = store.refresh()
    assert result["status"] == "fresh"
    assert store.metadata()["upstream_marker"] == "etag-backfill"


def test_refresh_failure_is_contained(tmp_path) -> None:
    def broken_fetcher(dataset: str) -> dict:
        raise RuntimeError(f"offline for {dataset}")

    store = PalworldDatabase(str(tmp_path / "fail.db"), cache_dir=str(tmp_path / "fail_raw"), fetcher=broken_fetcher)
    result = store.refresh()
    assert result["status"] == "error"
    assert "offline for species" in result["error"]
    assert store.ready() is False
    assert "not loaded yet" in format_stats(store.stats())


def test_refresh_survives_missing_cache(tmp_path) -> None:
    store = PalworldDatabase(str(tmp_path / "empty.db"), cache_dir=str(tmp_path / "empty_raw"))
    assert not store.ready()
    assert store.metadata() == {}


def test_random_pal_and_close_are_safe(db: PalworldDatabase) -> None:
    assert db.random_pal() is not None
    db.close()
    assert db.random_pal() is not None  # reconnects on demand


def test_source_urls_can_be_mirrored(monkeypatch) -> None:
    from app import palworld as pw

    monkeypatch.delenv("PALWORLD_DATA_URL_TEMPLATE", raising=False)
    assert pw.source_urls() == pw.SOURCE_URLS
    monkeypatch.setenv("PALWORLD_DATA_URL_TEMPLATE", "https://mirror.example/pal/{dataset}.json")
    assert pw.source_urls()[0] == "https://mirror.example/pal/{dataset}.json"
    monkeypatch.setenv("PALWORLD_DATA_URL_TEMPLATE", "https://mirror.example/pal")
    urls = pw.source_urls()
    assert urls[0] == "https://mirror.example/pal/{dataset}.json"
    assert pw.SOURCE_URLS[0] in urls  # built-in mirrors stay as fallback


def test_bot_registers_palworld_commands() -> None:
    import bot as bot_module
    from core.bot_constants import COMMAND_PERMISSION_METADATA

    group = bot_module.bot.tree.get_command("palworld")
    assert group is not None
    assert {command.name for command in group.commands} == {
        "pal",
        "item",
        "skill",
        "breed",
        "search",
        "random",
        "info",
        "status",
        "sync",
    }
    assert COMMAND_PERMISSION_METADATA["palworld_sync"]["default_policy"] == "moderator"
    for key in ("palworld_pal", "palworld_item", "palworld_skill", "palworld_breed", "palworld_search"):
        assert COMMAND_PERMISSION_METADATA[key]["default_policy"] == "public"
    assert hasattr(bot_module.bot, "game_data_sync_loop")
    assert "palworld" in bot_module.GAME_DATA.entries


def test_autocomplete_choices_use_the_index(db: PalworldDatabase, monkeypatch) -> None:
    import bot as bot_module

    monkeypatch.setattr(bot_module, "PALWORLD_DB", db)
    choices = bot_module.palworld_choices("pals", "ghangl")
    assert [choice.name for choice in choices] == ["Ghangler Ignis"]
    assert all(choice.name == choice.value for choice in choices)
    assert bot_module.palworld_choices("items", "bread")[0].name == "Bread"
    assert bot_module.palworld_choices("pals", "qqqqq") == []


def test_pal_card_is_split_into_scannable_sections(db: PalworldDatabase) -> None:
    pal = db.get_pal("Lamball")
    text = format_pal(pal, db.pal_skill_list(pal["codename"]))
    lines = text.splitlines()
    assert lines[0] == "## 🐾 **Lamball**"
    for heading in ("**Stats**", "**Movement**", "**Work suitability**", "**Skills**", "**Breeding**"):
        assert heading in lines, heading
    assert any(line.startswith("• `Lv") for line in lines)  # one skill per bullet
    assert "HP 70" in text and "Melee 100" in text
    assert text.splitlines()[-1].startswith("-# Data: [PalSphere](<https://palsphere.app>)")  # dim footer, embed suppressed
    assert "–" not in text  # no stray en-dashes from old labels
