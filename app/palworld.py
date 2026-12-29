"""Palworld game database: fetch, index and query Palworld data for slash commands.

Data source: PalSphere structured dumps (https://palsphere.app), contract
``sphere-data/v1``. The dataset license allows non-commercial use with
attribution, so ``ATTRIBUTION`` is appended to every generated response and the
raw dumps are cached outside the repository rather than redistributed.

This module is pure stdlib (no Discord imports) so it can be unit-tested and
reused by both slash commands and the web UI.
"""

from __future__ import annotations

import difflib
import json
import os
import re
import sqlite3
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

from app import cardfmt

DATASETS = ("species", "items", "recipes", "skills", "breeding-unique")
SOURCE_URLS: tuple[str, ...] = (
    "https://palsphere.app/data/v1/{dataset}.json",
    "https://raw.githubusercontent.com/palsphere/palsphere-data/main/data/{dataset}.json",
)
ATTRIBUTION = "Data: [PalSphere](<https://palsphere.app>) (unofficial; Palworld © Pocketpair)"
CACHE_TTL_SECONDS = 7 * 24 * 60 * 60
MAX_RESPONSE_CHARS = 1950
HTTP_TIMEOUT_SECONDS = 45
USER_AGENT = "WickedYodaBot/1.0 (+https://github.com/wickedyoda/WickedYodaDiscordBot)"

StatPair = tuple[str, int | float]


def normalize_name(text: str | None) -> str:
    """Lower-case, strip punctuation/diacritics-ish noise, collapse whitespace."""
    if not text:
        return ""
    value = str(text).casefold()
    value = value.replace("&", " and ")
    value = re.sub(r"['’]", "", value)
    value = re.sub(r"[^0-9a-z ]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def _int(value: Any) -> int | None:
    """Coerce a JSON scalar to int, or None when it is missing or unusable."""
    if value is None or isinstance(value, bool) or isinstance(value, (dict, list)):
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _float(value: Any) -> float | None:
    """Coerce a JSON scalar to float, or None when it is missing or unusable."""
    if value is None or isinstance(value, bool) or isinstance(value, (dict, list)):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _dict(value: Any) -> dict:
    """Return ``value`` when it is a mapping, otherwise an empty dict."""
    return value if isinstance(value, dict) else {}


def _records(value: Any) -> list[dict]:
    """Return the list of mapping records, dropping anything malformed."""
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def _dedupe(pairs) -> list[tuple[str, str]]:
    """Keep the first blurb per display name."""
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for name, blurb in pairs:
        if name in seen:
            continue
        seen.add(name)
        out.append((name, blurb))
    return out


def _clip(text: str | None, limit: int = 240) -> str:
    clean = re.sub(r"\s*\n\s*", " ", str(text or "")).strip()
    if len(clean) <= limit:
        return clean
    return clean[: max(0, limit - 1)].rstrip() + "…"


def _number(value: Any) -> str:
    if value is None:
        return "—"
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return str(value)


def source_urls() -> tuple[str, ...]:
    """Dataset URL templates, in priority order.

    ``PALWORLD_DATA_URL_TEMPLATE`` overrides the built-in mirrors (for a private
    mirror or a pinned snapshot); the template must contain ``{dataset}`` or end
    in a directory path that the module appends ``/{dataset}.json`` to.
    """
    custom = os.getenv("PALWORLD_DATA_URL_TEMPLATE", "").strip()
    if not custom:
        return SOURCE_URLS
    if "{dataset}" not in custom:
        custom = custom.rstrip("/") + "/{dataset}.json"
    return (custom, *SOURCE_URLS)


def fetch_dataset(dataset: str, *, timeout: int = HTTP_TIMEOUT_SECONDS) -> dict:
    """Download one dataset, trying each mirror in order."""
    last_error: Exception | None = None
    for template in source_urls():
        url = template.format(dataset=dataset)
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=timeout) as response:  # nosec B310
                payload = json.loads(response.read().decode("utf-8"))
            if isinstance(payload, dict):
                return payload
            last_error = ValueError(f"{url} returned {type(payload).__name__}, expected object")
        except (urllib.error.URLError, OSError, ValueError, json.JSONDecodeError) as exc:
            last_error = exc
    raise RuntimeError(f"Could not download Palworld dataset '{dataset}': {last_error}")


class PalworldDatabase:
    """SQLite index over the Palworld catalogs with fuzzy lookup helpers."""

    def __init__(self, db_path: str, *, cache_dir: str | None = None, fetcher: Callable[[str], dict] | None = None) -> None:
        self.db_path = str(db_path)
        self.cache_dir = str(cache_dir) if cache_dir else os.path.join(os.path.dirname(self.db_path), "palworld_raw")
        self._fetcher = fetcher or fetch_dataset
        self._lock = threading.RLock()
        self._conn: sqlite3.Connection | None = None
        self._status = "pending"
        self._status_detail = ""
        os.makedirs(os.path.dirname(self.db_path) or ".", exist_ok=True)

    # ------------------------------------------------------------------ lifecycle

    def _connect(self) -> sqlite3.Connection:
        with self._lock:
            if self._conn is None:
                self._conn = sqlite3.connect(self.db_path, timeout=30, check_same_thread=False)
                self._conn.row_factory = sqlite3.Row
            return self._conn

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None

    @property
    def status(self) -> str:
        return self._status

    @property
    def status_detail(self) -> str:
        return self._status_detail

    def ready(self) -> bool:
        try:
            conn = self._connect()
        except sqlite3.Error:
            return False
        with self._lock:
            row = conn.execute("SELECT COUNT(*) AS total FROM sqlite_master WHERE type='table' AND name='pals'").fetchone()
            if not row or not row["total"]:
                self._status = "empty"
                return False
            count = conn.execute("SELECT COUNT(*) AS total FROM pals").fetchone()["total"]
        if not count:
            self._status = "empty"
            return False
        return True

    def refresh(self, *, force: bool = False, max_age: int = CACHE_TTL_SECONDS) -> dict:
        """Build or rebuild the index. Cached raw dumps are reused unless ``force``."""
        existing = self.metadata()
        if existing and not force:
            age = time.time() - float(existing.get("synced_at") or 0)
            if age < max_age:
                self._status = "ready"
                if not existing.get("upstream_marker"):
                    marker = self.upstream_marker()
                    if marker:
                        self.set_meta("upstream_marker", marker)
                        existing["upstream_marker"] = marker
                return {"status": "fresh", "age_seconds": int(age), **existing}
        try:
            raw = {dataset: self._load_dataset(dataset, force=force) for dataset in DATASETS}
            built = self.build(raw)
        except Exception as exc:  # network or data problems must never kill the bot
            self._status = "error"
            self._status_detail = _clip(str(exc), 200)
            return {"status": "error", "error": self._status_detail}
        self._status = "ready"
        self._status_detail = ""
        marker = self.upstream_marker()
        if marker:
            self.set_meta("upstream_marker", marker)
        return {"status": "ok", **self.stats(), "written": True, "game_version": built.get("game_version")}

    def _load_dataset(self, dataset: str, *, force: bool) -> dict:
        os.makedirs(self.cache_dir, exist_ok=True)
        path = os.path.join(self.cache_dir, f"{dataset}.json")
        if not force and os.path.exists(path) and os.path.getsize(path) > 1024:
            try:
                with open(path, encoding="utf-8") as handle:
                    payload = json.load(handle)
                if isinstance(payload, dict) and payload:
                    return payload
            except (OSError, json.JSONDecodeError):
                pass
        payload = self._fetcher(dataset)
        try:
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(payload, handle)
        except OSError:
            pass
        return payload

    # ------------------------------------------------------------------ schema

    def build(self, raw: dict[str, dict]) -> dict:
        """Create the SQLite index from downloaded dataset payloads."""
        conn = self._connect()
        with self._lock, conn:
            conn.executescript(
                """
                DROP TABLE IF EXISTS meta;
                DROP TABLE IF EXISTS pals;
                DROP TABLE IF EXISTS pal_variants;
                DROP TABLE IF EXISTS item_variants;
                DROP TABLE IF EXISTS pal_skills;
                DROP TABLE IF EXISTS items;
                DROP TABLE IF EXISTS recipes;
                DROP TABLE IF EXISTS recipe_usage;
                DROP TABLE IF EXISTS skills;
                DROP TABLE IF EXISTS skill_pals;
                DROP TABLE IF EXISTS breeding_unique;

                CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE pals (
                    codename TEXT PRIMARY KEY, name TEXT NOT NULL, name_norm TEXT NOT NULL,
                    slug TEXT, dex INTEGER, elements TEXT, rarity INTEGER, size TEXT,
                    nocturnal INTEGER, breedable INTEGER, playable INTEGER, combi_rank INTEGER,
                    food INTEGER, stomach INTEGER, hp INTEGER, melee INTEGER, shot INTEGER,
                    defense INTEGER, support INTEGER, stamina INTEGER, run_speed INTEGER,
                    ride_speed INTEGER, transport_speed INTEGER, work TEXT, partner_skill TEXT,
                    partner_desc TEXT, passives TEXT, travel TEXT, variant_note TEXT, searchable TEXT
                );
                CREATE TABLE pal_skills (
                    pal TEXT, name TEXT, element TEXT, power INTEGER, cooldown INTEGER,
                    category TEXT, level INTEGER, description TEXT
                );
                CREATE TABLE items (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, name_norm TEXT NOT NULL,
                    category TEXT, type_a TEXT, type_b TEXT, description TEXT, weight REAL,
                    max_stack INTEGER, price INTEGER, blueprint INTEGER, rarity TEXT,
                    variants TEXT, searchable TEXT
                );
                CREATE TABLE recipes (
                    product TEXT PRIMARY KEY, product_count INTEGER, work_amount REAL,
                    materials TEXT, stations TEXT
                );
                CREATE TABLE recipe_usage (material TEXT, product TEXT, product_name TEXT);
                CREATE TABLE skills (
                    key TEXT PRIMARY KEY, kind TEXT, name TEXT NOT NULL, name_norm TEXT NOT NULL,
                    codename TEXT, element TEXT, power INTEGER, cooldown INTEGER, category TEXT,
                    rank INTEGER, description TEXT, sources TEXT, searchable TEXT
                );
                CREATE TABLE skill_pals (skill TEXT, pal TEXT, level INTEGER, UNIQUE (skill, pal));
                CREATE TABLE breeding_unique (parent_a TEXT, parent_b TEXT, child TEXT, PRIMARY KEY (parent_a, parent_b));

                CREATE INDEX idx_pals_norm ON pals (name_norm);
                CREATE INDEX idx_items_norm ON items (name_norm);
                CREATE INDEX idx_skills_norm ON skills (name_norm);
                CREATE INDEX idx_pal_skills_pal ON pal_skills (pal);
                CREATE INDEX idx_skill_pals_skill ON skill_pals (skill);
                CREATE INDEX idx_recipe_usage ON recipe_usage (material);
                """
            )
            self._insert_pals(conn, raw.get("species") or {})
            self._insert_items(conn, raw.get("items") or {})
            self._insert_recipes(conn, raw.get("recipes") or {})
            self._insert_skills(conn, raw.get("skills") or {})
            self._insert_breeding(conn, raw.get("breeding-unique") or {})
            counts = {
                "pals": conn.execute("SELECT COUNT(*) AS n FROM pals").fetchone()["n"],
                "items": conn.execute("SELECT COUNT(*) AS n FROM items").fetchone()["n"],
                "recipes": conn.execute("SELECT COUNT(*) AS n FROM recipes").fetchone()["n"],
                "skills": conn.execute("SELECT COUNT(*) AS n FROM skills").fetchone()["n"],
                "breeding_unique": conn.execute("SELECT COUNT(*) AS n FROM breeding_unique").fetchone()["n"],
            }
            species_meta = raw.get("species") or {}
            counts["game_version"] = str(species_meta.get("gameVersion") or "unknown")
            conn.executemany(
                "INSERT INTO meta (key, value) VALUES (?, ?)",
                [
                    ("game_version", str(species_meta.get("gameVersion") or "unknown")),
                    ("extracted_at", str(species_meta.get("extractedAt") or "unknown")),
                    ("synced_at", str(int(time.time()))),
                    ("source", "palsphere.app"),
                    ("pal_count", str(counts["pals"])),
                ],
            )
        return counts

    @staticmethod
    def _insert_pals(conn: sqlite3.Connection, payload: dict) -> None:
        rows = []
        for entry in payload.get("species") or []:
            if not isinstance(entry, dict):
                continue
            name = str(entry.get("displayName") or entry.get("codename") or "").strip()
            if not name:
                continue
            stats = entry.get("stats") or {}
            partner = entry.get("partnerSkill") or {}
            work = " · ".join(
                f"{step.get('label', step.get('key', ''))} {step.get('level', '')}".strip()
                for step in entry.get("workSuitability") or []
                if isinstance(step, dict)
            )
            passives = ", ".join(
                str(item.get("name") or item) if isinstance(item, dict) else str(item) for item in entry.get("innatePassives") or []
            )
            variants = _records(entry.get("variants"))
            variant_note = ", ".join(f"{str(item.get('kind') or 'variant')} #{item.get('gameIndex')}" for item in variants[:6])
            if len(variants) > 6:
                variant_note += f" (+{len(variants) - 6} more)"
            codename = str(entry.get("codename") or entry.get("tribeKey") or name)
            rows.append(
                (
                    codename,
                    name,
                    normalize_name(name),
                    str(entry.get("slug") or ""),
                    _int(entry.get("zukanIndex")) if _int(entry.get("zukanIndex")) and _int(entry.get("zukanIndex")) > 0 else None,
                    ", ".join(str(e) for e in entry.get("elements") or []),
                    _int(entry.get("rarity")),
                    entry.get("size"),
                    1 if entry.get("isNocturnal") else 0,
                    1 if entry.get("isBreedable") else 0,
                    1 if entry.get("isPlayable") else 0,
                    _int(entry.get("combiRank")),
                    _int(entry.get("foodAmount")),
                    _int(entry.get("maxFullStomach")),
                    _int(stats.get("hp")),
                    _int(stats.get("meleeAttack")),
                    _int(stats.get("shotAttack")),
                    _int(stats.get("defense")),
                    _int(stats.get("support")),
                    _int(stats.get("stamina")),
                    _int(stats.get("runSpeed")),
                    _int(stats.get("rideSprintSpeed")),
                    _int(stats.get("transportSpeed")),
                    work,
                    str(partner.get("title") or ""),
                    _clip(partner.get("description"), 500),
                    passives,
                    str(entry.get("travelType") or "none"),
                    variant_note,
                    " ".join(
                        filter(
                            None,
                            [
                                normalize_name(name),
                                normalize_name(codename),
                                normalize_name(", ".join(str(e) for e in entry.get("elements") or [])),
                                normalize_name(work),
                            ],
                        )
                    ),
                )
            )
        conn.executemany(
            """
            INSERT OR REPLACE INTO pals (
                codename, name, name_norm, slug, dex, elements, rarity, size, nocturnal, breedable,
                playable, combi_rank, food, stomach, hp, melee, shot, defense, support, stamina,
                run_speed, ride_speed, transport_speed, work, partner_skill, partner_desc, passives,
                travel, variant_note, searchable
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        skill_rows = []
        for entry in _records(payload.get("species")):
            codename = str(entry.get("codename") or entry.get("tribeKey") or "")
            for skill in _records(entry.get("activeSkills")):
                skill_rows.append(
                    (
                        codename,
                        str(skill.get("name") or skill.get("id") or ""),
                        str(skill.get("element") or ""),
                        _int(skill.get("power")),
                        _int(skill.get("cooldown")),
                        str(skill.get("category") or ""),
                        _int(skill.get("level")),
                        _clip(skill.get("description"), 300),
                    )
                )
        if skill_rows:
            conn.executemany(
                "INSERT INTO pal_skills (pal, name, element, power, cooldown, category, level, description) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                skill_rows,
            )

    @staticmethod
    def _insert_items(conn: sqlite3.Connection, payload: dict) -> None:
        rows = []
        for entry in _records(payload.get("groups")):
            name = str(entry.get("displayName") or entry.get("id") or "").strip()
            if not name:
                continue
            item_id = str(entry.get("id") or name)
            variants = [item for item in entry.get("variants") or [] if isinstance(item, dict)]
            rarity = str(variants[0].get("rarity") or "") if len(variants) == 1 else ""
            upgrades = [
                re.sub(r"^.*?\+", "+", str(variant.get("name") or "")).strip()
                for variant in variants
                if "+" in str(variant.get("name") or "")
            ]
            if upgrades:
                label = "upgrade tier" if len(upgrades) == 1 else "upgrade tiers"
                variant_note = f"{len(upgrades)} {label} ({', '.join(upgrades[:4])})"
            else:
                variant_note = ""

            rows.append(
                (
                    item_id,
                    name,
                    normalize_name(name),
                    str(entry.get("category") or ""),
                    str(entry.get("typeA") or ""),
                    str(entry.get("typeB") or ""),
                    _clip(entry.get("description"), 500),
                    _float(entry.get("weight")),
                    _int(entry.get("maxStack")),
                    _int(entry.get("price")),
                    1 if entry.get("isBlueprint") else 0,
                    rarity,
                    variant_note,
                    " ".join(
                        filter(
                            None,
                            [
                                normalize_name(name),
                                normalize_name(str(entry.get("category") or "")),
                                normalize_name(str(entry.get("typeA") or "")),
                            ],
                        )
                    ),
                )
            )
        conn.executemany(
            """
            INSERT OR REPLACE INTO items (
                id, name, name_norm, category, type_a, type_b, description, weight, max_stack,
                price, blueprint, rarity, variants, searchable
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )

    @staticmethod
    def _insert_recipes(conn: sqlite3.Connection, payload: dict) -> None:
        recipe_rows = []
        usage_rows = []
        name_lookup = dict(conn.execute("SELECT id, name FROM items").fetchall())
        for entry in _records(payload.get("recipes")):
            product = str(entry.get("productId") or "")
            if not product:
                continue
            materials = _records(entry.get("materials"))
            stations = _records(entry.get("stations"))
            material_text = ", ".join(f"{item.get('displayName') or item.get('codename')} x{item.get('count', 1)}" for item in materials)
            station_text = ", ".join(str(item.get("displayName") or "") for item in stations)
            recipe_rows.append(
                (
                    product,
                    _int(entry.get("productCount")),
                    _float(entry.get("workAmount")),
                    material_text,
                    _clip(station_text, 300),
                )
            )
            product_name = name_lookup.get(product) or product
            for item in materials:
                usage_rows.append((str(item.get("codename") or ""), product, product_name))
        if recipe_rows:
            conn.executemany(
                "INSERT OR REPLACE INTO recipes (product, product_count, work_amount, materials, stations) VALUES (?, ?, ?, ?, ?)",
                recipe_rows,
            )
        if usage_rows:
            conn.executemany("INSERT INTO recipe_usage (material, product, product_name) VALUES (?, ?, ?)", usage_rows)

    @staticmethod
    def _insert_skills(conn: sqlite3.Connection, payload: dict) -> None:
        skill_rows = []
        link_rows: list[tuple[str, str, int | None]] = []
        for entry in _records(payload.get("activeSkills")):
            key = str(entry.get("codename") or entry.get("id") or entry.get("name") or "")
            name = str(entry.get("name") or key)
            skill_rows.append(
                (
                    f"A:{key}",
                    "active",
                    name,
                    normalize_name(name),
                    key,
                    str(entry.get("element") or ""),
                    _int(entry.get("power")),
                    _int(entry.get("cooldown")),
                    str(entry.get("category") or ""),
                    None,
                    _clip(entry.get("description"), 400),
                    ", ".join(str(s) for s in entry.get("sources") or []),
                    " ".join(filter(None, [normalize_name(name), normalize_name(str(entry.get("element") or ""))])),
                )
            )
            for pal in _records(entry.get("pals")):
                link_rows.append((f"A:{key}", str(pal.get("displayName") or pal.get("codename") or ""), pal.get("level")))
        for entry in _records(payload.get("passiveSkills")):
            key = str(entry.get("id") or entry.get("codename") or entry.get("name") or "")
            name = str(entry.get("name") or key)
            skill_rows.append(
                (
                    f"P:{key}",
                    "passive",
                    name,
                    normalize_name(name),
                    key,
                    "",
                    None,
                    None,
                    ", ".join(str(c) for c in entry.get("categories") or []),
                    _int(entry.get("rank")),
                    _clip(entry.get("description"), 400),
                    ", ".join(str(s) for s in entry.get("availability") or []),
                    " ".join(filter(None, [normalize_name(name), normalize_name(str(entry.get("description") or ""))])),
                )
            )
            for pal in entry.get("pals") or []:
                label = str(pal.get("displayName") or pal) if isinstance(pal, dict) else str(pal)
                link_rows.append((f"P:{key}", label, None))
        for entry in _records(payload.get("partnerSkills")):
            key = str(entry.get("codename") or entry.get("slug") or "")
            name = str(entry.get("title") or key)
            pal = _dict(entry.get("pal"))
            skill_rows.append(
                (
                    f"T:{key}",
                    "partner",
                    name,
                    normalize_name(name),
                    key,
                    "",
                    None,
                    None,
                    "Partner skill",
                    None,
                    _clip(entry.get("description"), 400),
                    "",
                    " ".join(
                        filter(None, [normalize_name(name), normalize_name(str(pal.get("displayName") if isinstance(pal, dict) else ""))])
                    ),
                )
            )
            if isinstance(pal, dict) and pal.get("displayName"):
                link_rows.append((f"T:{key}", str(pal["displayName"]), None))
        conn.executemany(
            """
            INSERT OR REPLACE INTO skills (
                key, kind, name, name_norm, codename, element, power, cooldown, category, rank,
                description, sources, searchable
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            skill_rows,
        )
        deduped = []
        seen = set()
        for row in link_rows:
            label = row[1].strip()
            if not label or row in seen:
                continue
            seen.add(row)
            deduped.append((row[0], label, row[2]))
        if deduped:
            conn.executemany("INSERT OR IGNORE INTO skill_pals (skill, pal, level) VALUES (?, ?, ?)", deduped)

    @staticmethod
    def _insert_breeding(conn: sqlite3.Connection, payload: dict) -> None:
        rows = []
        for entry in _records(payload.get("uniqueCombos")):
            parent_a = normalize_name(str(entry.get("parentAName") or entry.get("parentA") or ""))
            parent_b = normalize_name(str(entry.get("parentBName") or entry.get("parentB") or ""))
            child = str(entry.get("childName") or entry.get("child") or "")
            if not parent_a or not parent_b or not child:
                continue
            rows.append((parent_a, parent_b, child))
        if rows:
            conn.executemany("INSERT OR REPLACE INTO breeding_unique (parent_a, parent_b, child) VALUES (?, ?, ?)", rows)

    # ------------------------------------------------------------------ helpers

    def metadata(self) -> dict:
        try:
            conn = self._connect()
        except sqlite3.Error:
            return {}
        with self._lock:
            try:
                rows = conn.execute("SELECT key, value FROM meta").fetchall()
            except sqlite3.Error:
                return {}
        return {row["key"]: row["value"] for row in rows}

    def stats(self) -> dict:
        meta = self.metadata()
        if not meta:
            return {"ready": False, "status": self._status, "detail": self._status_detail}
        conn = self._connect()
        with self._lock:
            counts = {
                "pals": conn.execute("SELECT COUNT(*) AS n FROM pals").fetchone()["n"],
                "items": conn.execute("SELECT COUNT(*) AS n FROM items").fetchone()["n"],
                "recipes": conn.execute("SELECT COUNT(*) AS n FROM recipes").fetchone()["n"],
                "skills": conn.execute("SELECT COUNT(*) AS n FROM skills").fetchone()["n"],
            }
        return {
            "ready": True,
            "upstream_marker": meta.get("upstream_marker", ""),
            "game_version": meta.get("game_version", "unknown"),
            "extracted_at": meta.get("extracted_at", "unknown"),
            "synced_at": int(meta.get("synced_at") or 0),
            **counts,
        }

    _ORDER_BY = {
        "pals": "ORDER BY dex IS NULL, length(name_norm), rowid",
        "items": "ORDER BY length(name_norm), rowid",
        "skills": "ORDER BY length(name_norm), kind, rowid",
    }

    def _find_one(self, table: str, query: str) -> dict | None:
        conn = self._connect()
        norm = normalize_name(query)
        if not norm:
            return None
        order = self._ORDER_BY.get(table, "ORDER BY rowid")
        matched = "exact"
        with self._lock:
            row = conn.execute(f"SELECT * FROM {table} WHERE name_norm = ? {order} LIMIT 1", (norm,)).fetchone()
            if row is None:
                matched = "partial"
                row = conn.execute(f"SELECT * FROM {table} WHERE name_norm LIKE ? {order} LIMIT 1", (f"{norm}%",)).fetchone()
            if row is None:
                row = conn.execute(
                    f"SELECT * FROM {table} WHERE name_norm LIKE ? OR searchable LIKE ? {order} LIMIT 1",
                    (f"%{norm}%", f"%{norm}%"),
                ).fetchone()
            if row is None:
                candidates = [r["name_norm"] for r in conn.execute(f"SELECT DISTINCT name_norm FROM {table}").fetchall()]
                matches = difflib.get_close_matches(norm, candidates, n=1, cutoff=0.8)
                if not matches:
                    return None
                matched = "fuzzy"
                row = conn.execute(f"SELECT * FROM {table} WHERE name_norm = ? {order} LIMIT 1", (matches[0],)).fetchone()
        if row is None:
            return None
        entity = dict(row)
        entity["matched"] = matched
        return entity

    def suggestions(self, table: str, query: str, limit: int = 25) -> list[str]:
        """Autocomplete helper: unique names ranked by closeness."""
        conn = self._connect()
        norm = normalize_name(query)
        with self._lock:
            if not norm:
                rows = conn.execute(f"SELECT name FROM {table} GROUP BY name ORDER BY name LIMIT ?", (limit,)).fetchall()
                return [row["name"] for row in rows]
            names: list[str] = []
            for clause in (f"{norm}%", f"%{norm}%"):
                remaining = limit - len(names)
                if remaining <= 0:
                    break
                rows = conn.execute(
                    f"""
                    SELECT name, MIN(length(name_norm)) AS closeness FROM {table}
                    WHERE name_norm LIKE ? GROUP BY name ORDER BY closeness, name LIMIT ?
                    """,
                    (clause, remaining),
                ).fetchall()
                names.extend(row["name"] for row in rows if row["name"] not in names)
            if not names:
                lookup = {
                    row["name_norm"]: row["name"]
                    for row in conn.execute(f"SELECT name_norm, name FROM {table} GROUP BY name_norm").fetchall()
                }
                for match in difflib.get_close_matches(norm, list(lookup), n=limit, cutoff=0.6):
                    names.append(lookup[match])
        return names[:limit]

    # ------------------------------------------------------------------ queries

    def get_pal(self, query: str) -> dict | None:
        return self._find_one("pals", query)

    def get_item(self, query: str) -> dict | None:
        return self._find_one("items", query)

    def get_skill(self, query: str) -> dict | None:
        return self._find_one("skills", query)

    def pal_skill_list(self, codename: str, limit: int = 12) -> list[dict]:
        conn = self._connect()
        with self._lock:
            rows = conn.execute(
                "SELECT * FROM pal_skills WHERE pal = ? ORDER BY level ASC, name ASC LIMIT ?",
                (codename, limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def item_recipe(self, item_id: str) -> dict | None:
        conn = self._connect()
        with self._lock:
            row = conn.execute("SELECT * FROM recipes WHERE product = ?", (item_id,)).fetchone()
        return dict(row) if row else None

    def item_usage(self, item_id: str, limit: int = 6) -> list[dict]:
        conn = self._connect()
        with self._lock:
            rows = conn.execute(
                "SELECT product_name FROM recipe_usage WHERE material = ? ORDER BY product_name LIMIT ?",
                (item_id, limit),
            ).fetchall()
            total = conn.execute("SELECT COUNT(*) AS n FROM recipe_usage WHERE material = ?", (item_id,)).fetchone()["n"]
        return [{"rows": [row["product_name"] for row in rows], "total": total}]

    def skill_pals(self, skill_key: str, limit: int = 12) -> tuple[list[str], int]:
        conn = self._connect()
        with self._lock:
            rows = conn.execute(
                "SELECT pal, level FROM skill_pals WHERE skill = ? ORDER BY level DESC, pal ASC LIMIT ?",
                (skill_key, limit),
            ).fetchall()
            total = conn.execute("SELECT COUNT(*) AS n FROM skill_pals WHERE skill = ?", (skill_key,)).fetchone()["n"]
        labels = [f"{row['pal']}{' Lv' + str(row['level']) if row['level'] else ''}" for row in rows]
        return labels, total

    def set_meta(self, key: str, value: str) -> None:
        conn = self._connect()
        with self._lock, conn:
            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (str(key), str(value)))

    def upstream_marker(self) -> str:
        """Cheap freshness probe: ETag / Last-Modified of one dataset, no body download."""
        for template in source_urls():
            url = template.format(dataset="species")
            for method in ("HEAD", "GET"):
                try:
                    request = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT, "Range": "bytes=0-0"})
                    with urllib.request.urlopen(request, timeout=20) as response:  # nosec B310
                        marker = "|".join(
                            filter(None, [response.headers.get("ETag", "").strip(), response.headers.get("Last-Modified", "").strip()])
                        )
                    if marker:
                        return marker[:120]
                    break
                except urllib.error.HTTPError as exc:
                    if exc.code in (405, 501) and method == "HEAD":
                        continue
                    break
                except (urllib.error.URLError, OSError):
                    break
        return ""

    def random_pal(self) -> dict | None:
        conn = self._connect()
        with self._lock:
            row = conn.execute("SELECT * FROM pals ORDER BY RANDOM() LIMIT 1").fetchone()
        return dict(row) if row else None

    def element_counts(self) -> list[tuple[str, int]]:
        conn = self._connect()
        with self._lock:
            rows = conn.execute("SELECT elements FROM pals WHERE elements <> ''").fetchall()
        counts: dict[str, int] = {}
        for row in rows:
            for element in str(row["elements"]).split(","):
                element = element.strip()
                if element:
                    counts[element] = counts.get(element, 0) + 1
        return sorted(counts.items(), key=lambda item: (-item[1], item[0]))

    def work_counts(self) -> list[tuple[str, int]]:
        conn = self._connect()
        with self._lock:
            rows = conn.execute("SELECT work FROM pals WHERE work <> ''").fetchall()
        counts: dict[str, int] = {}
        for row in rows:
            for part in str(row["work"]).split("·"):
                label = re.sub(r"\s*\d+$", "", part).strip()
                if label:
                    counts[label] = counts.get(label, 0) + 1
        return sorted(counts.items(), key=lambda item: (-item[1], item[0]))

    def breed(self, first: str, second: str) -> dict:
        """Predict the offspring: fixed combinations win, otherwise nearest breeding power."""
        a = self._find_one("pals", first)
        b = self._find_one("pals", second)
        if a is None or b is None:
            missing = first if a is None else second
            return {"status": "unknown", "query": missing}
        conn = self._connect()
        norm_a, norm_b = a["name_norm"], b["name_norm"]
        with self._lock:
            fixed = conn.execute(
                "SELECT child FROM breeding_unique WHERE (parent_a = ? AND parent_b = ?) OR (parent_a = ? AND parent_b = ?)",
                (norm_a, norm_b, norm_b, norm_a),
            ).fetchone()
        if fixed:
            return {"status": "unique", "parents": [a["name"], b["name"]], "child": fixed["child"], "method": "fixed pair"}
        rank_a, rank_b = a.get("combi_rank"), b.get("combi_rank")
        if not rank_a or not rank_b:
            return {"status": "unbreedable", "parents": [a["name"], b["name"]]}
        target = (int(rank_a) + int(rank_b)) / 2
        with self._lock:
            candidates = conn.execute(
                "SELECT name, combi_rank FROM pals WHERE breedable = 1 AND codename NOT IN (?, ?) AND combi_rank IS NOT NULL",
                (a["codename"], b["codename"]),
            ).fetchall()
        if not candidates:
            return {"status": "unbreedable", "parents": [a["name"], b["name"]]}
        scored = sorted(
            ((abs(int(row["combi_rank"]) - target), int(row["combi_rank"]), row["name"]) for row in candidates),
            key=lambda item: (item[0], item[1], item[2]),
        )
        best = scored[0]
        ties = [row for row in scored if row[0] == best[0]]
        return {
            "status": "rank",
            "parents": [a["name"], b["name"]],
            "ranks": (int(rank_a), int(rank_b)),
            "target": target,
            "child": best[2],
            "child_rank": best[1],
            "method": "nearest breeding power",
            "ties": len(ties),
        }

    def search(self, query: str, limit: int = 6) -> dict[str, list[tuple[str, str]]]:
        """Cross-catalog search returning kind -> [(name, blurb)]."""
        conn = self._connect()
        norm = normalize_name(query)
        if not norm:
            return {}
        like = f"%{norm}%"
        results: dict[str, list[tuple[str, str]]] = {}
        with self._lock:
            pals = conn.execute(
                "SELECT name, elements, dex FROM pals WHERE name_norm LIKE ? OR searchable LIKE ? ORDER BY length(name_norm) LIMIT ?",
                (like, like, limit),
            ).fetchall()
            items = conn.execute(
                "SELECT name, category FROM items WHERE name_norm LIKE ? OR searchable LIKE ? ORDER BY length(name_norm) LIMIT ?",
                (like, like, limit),
            ).fetchall()
            skills = conn.execute(
                "SELECT name, kind, element FROM skills WHERE name_norm LIKE ? OR searchable LIKE ? ORDER BY length(name_norm) LIMIT ?",
                (like, like, limit),
            ).fetchall()
        if pals:
            results["Pals"] = _dedupe((row["name"], f"#{row['dex']} {row['elements']}".strip() if row["elements"] else "") for row in pals)
        if items:
            results["Items"] = _dedupe((row["name"], str(row["category"])) for row in items)
        if skills:
            results["Skills"] = _dedupe((row["name"], f"{row['kind']}{' · ' + row['element'] if row['element'] else ''}") for row in skills)
        return results


# ---------------------------------------------------------------------- formatters


def _footer_text(extra: str = "") -> str:
    return f"{ATTRIBUTION}{' · ' + extra if extra else ''}"


def _footer(extra: str = "") -> str:
    return cardfmt.footer(_footer_text(extra))


def _skill_line(skill: dict) -> str:
    level = f"`Lv{skill['level']}`" if skill.get("level") is not None else "`—`"
    return f"{level} **{skill.get('name')}** — {skill.get('element') or '—'} · {_number(skill.get('power') or 0)} pw"


def format_pal(pal: dict, skills: list[dict], limit: int = MAX_RESPONSE_CHARS) -> str:
    blocks: list[str] = []
    if pal.get("matched") == "fuzzy":
        blocks.append("-# 🔎 No exact match — showing the closest Pal.")
    facts: list[str] = []
    if pal.get("dex"):
        facts.append(f"Paldex #{pal['dex']}")
    if pal.get("elements"):
        facts.append(str(pal["elements"]))
    if pal.get("size"):
        facts.append(f"size {pal['size']}")
    if pal.get("rarity") is not None:
        facts.append(f"rarity {pal['rarity']}")
    traits: list[str] = []
    if pal.get("nocturnal"):
        traits.append("🌙 Nocturnal")
    if pal.get("breedable"):
        traits.append("🥚 Breedable")
    if pal.get("playable"):
        traits.append("🎮 Playable")
    if pal.get("travel") and pal.get("travel") != "none":
        traits.append(f"🚶 {pal['travel']}")
    subtitle = " · ".join([*facts, *traits])
    blocks.append(cardfmt.heading(str(pal["name"]), subtitle, emoji="🐾"))
    blocks.append(
        cardfmt.section(
            "Stats",
            cardfmt.chunked(
                [
                    f"HP {_number(pal.get('hp'))}",
                    f"Melee {_number(pal.get('melee'))}",
                    f"Shot {_number(pal.get('shot'))}",
                    f"Defense {_number(pal.get('defense'))}",
                    f"Support {_number(pal.get('support'))}",
                    f"Stamina {_number(pal.get('stamina'))}",
                ]
            ),
        )
    )
    blocks.append(
        cardfmt.section(
            "Movement",
            cardfmt.chunked(
                [
                    f"Run {_number(pal.get('run_speed'))}",
                    f"Ride {_number(pal.get('ride_speed'))}",
                    f"Transport {_number(pal.get('transport_speed'))}",
                    f"Food {_number(pal.get('food'))}",
                    f"Stomach {_number(pal.get('stomach'))}",
                ]
            ),
        )
    )
    if pal.get("work"):
        blocks.append(cardfmt.section("Work suitability", f"🛠️ {pal['work']}"))
    if pal.get("partner_skill"):
        partner_body = cardfmt.clip(pal.get("partner_desc") or "", 280) or "—"
        blocks.append(cardfmt.section(f"Partner skill — {pal['partner_skill']}", cardfmt.quote(partner_body)))
    if pal.get("passives"):
        blocks.append(cardfmt.section("Innate passives", str(pal["passives"])))
    if skills:
        blocks.append(
            cardfmt.section("Skills", cardfmt.bullets([_skill_line(skill) for skill in skills], limit=8, overflow_label="more skills"))
        )
    breeding: list[str] = []
    if pal.get("combi_rank"):
        breeding.append(f"Breeding power {pal['combi_rank']}")
    if pal.get("variant_note"):
        breeding.append(f"Variants: {pal['variant_note']}")
    if breeding:
        blocks.append(cardfmt.section("Breeding", cardfmt.chunked(breeding, per_line=2)))
    return cardfmt.compose(blocks, _footer_text(), limit)


def format_item(item: dict, recipe: dict | None, usage: dict | None) -> str:
    kind = item.get("type_a") or item.get("category") or "item"
    blocks: list[str] = []
    subtitle_parts: list[str] = [str(kind).title()]
    for value in (item.get("category"), item.get("rarity")):
        text = str(value or "")
        if text and text.lower() not in {part.lower() for part in subtitle_parts}:
            subtitle_parts.append(text)
    subtitle = " · ".join(subtitle_parts)
    blocks.append(cardfmt.heading(str(item["name"]), subtitle, emoji="📦"))
    if item.get("description"):
        blocks.append(cardfmt.quote(cardfmt.clip(item["description"], 360)))
    facts: list[str] = []
    if item.get("weight") is not None:
        facts.append(f"Weight {item['weight']}")
    if item.get("max_stack"):
        facts.append(f"Stack {_number(item['max_stack'])}")
    if item.get("price"):
        facts.append(f"Sell {_number(item['price'])}")
    if item.get("variants"):
        facts.append(f"Variants {item['variants']}")
    if facts:
        blocks.append(cardfmt.chunked(facts))
    if recipe:
        count = f" x{recipe['product_count']}" if recipe.get("product_count") not in (None, 1) else ""
        lines = [f"Yield{count}: {recipe['materials']}"]
        stations: list[str] = []
        if recipe.get("stations"):
            stations.append(f"At {recipe['stations']}")
        if recipe.get("work_amount"):
            stations.append(f"Work amount {int(float(recipe['work_amount'])):,}")
        if stations:
            lines.append(" · ".join(stations))
        blocks.append(cardfmt.section("Crafting", "\n".join(lines)))
    else:
        blocks.append(cardfmt.section("Crafting", "No crafting recipe — found in the world, bought, or dropped."))
    if usage and usage.get("total"):
        rows = usage["rows"][:5]
        body = "\n".join(f"• {name}" for name in rows)
        if usage["total"] > len(rows):
            body += f"\n-# …and {usage['total'] - len(rows)} more recipes"
        blocks.append(cardfmt.section(f"Used in ({usage['total']})", body))
    return cardfmt.compose(blocks, _footer_text(), MAX_RESPONSE_CHARS)


def format_skill(skill: dict, pals: list[str], total_pals: int) -> str:
    kind = str(skill.get("kind") or "skill")
    facts: list[str] = [f"{kind.title()} skill"]
    if skill.get("element"):
        facts.append(str(skill["element"]))
    if skill.get("power"):
        facts.append(f"Power {_number(skill['power'])}")
    if skill.get("cooldown"):
        facts.append(f"Cooldown {skill['cooldown']}s")
    if skill.get("category"):
        facts.append(str(skill["category"]))
    if skill.get("rank") is not None:
        facts.append(f"Rank {skill['rank']}")
    blocks: list[str] = [cardfmt.heading(str(skill["name"]), " · ".join(facts), emoji="✨")]
    if skill.get("description"):
        blocks.append(cardfmt.quote(cardfmt.clip(skill["description"], 360)))
    if skill.get("sources"):
        blocks.append(cardfmt.section("Sources", str(skill["sources"])))
    if pals:
        lead = "Belongs to" if kind == "partner" else "Known by"
        shown = pals[:10]
        body = "\n".join(f"• {item}" for item in shown)
        if total_pals > len(shown):
            body += f"\n-# …and {total_pals - len(shown)} more Pals"
        noun = "Pal" if total_pals == 1 else "Pals"
        blocks.append(cardfmt.section(f"{lead} ({total_pals} {noun})", body))
    return cardfmt.compose(blocks, _footer_text(), MAX_RESPONSE_CHARS)


def format_breed(result: dict) -> str:
    if result.get("status") == "unknown":
        return (
            f"🤷 I could not find a Pal named **{result.get('query', '')}** in the database. Check the spelling or use `/palworld search`."
        )
    if result.get("status") == "unbreedable":
        parents = " × ".join(result.get("parents", []))
        return _footer_block(
            f"## 🚫 **{parents}**",
            "cannot breed — one of them has no breeding power (legendary, boss-only or special Pals cannot breed).",
        )
    if result.get("status") == "unique":
        parents, child = result["parents"], result["child"]
        blocks = [
            cardfmt.heading(f"{parents[0]} × {parents[1]}", f"→ **{child}**", emoji="🥚"),
            "Fixed breeding combination in the game data.",
        ]
        return _footer_block(*blocks)
    if result.get("status") == "rank":
        parents, child = result["parents"], result["child"]
        rank_a, rank_b = result["ranks"]
        blocks = [
            cardfmt.heading(f"{parents[0]} × {parents[1]}", f"→ **{child}**", emoji="🥚"),
            f"Average breeding power: ({rank_a} + {rank_b}) / 2 = **{result['target']:.0f}**\n"
            f"Closest breedable Pal at that power: {child} ({result['child_rank']}).",
        ]
        if result.get("ties", 1) > 1:
            blocks.append(
                f"⚠️ {result['ties']} Pals tie at that distance — the game breaks ties by internal order, so treat this as a best guess."
            )
        return _footer_block(*blocks)
    return None


def _footer_block(*blocks: str) -> str:
    return cardfmt.compose(list(blocks), _footer_text(), MAX_RESPONSE_CHARS)


def format_search(results: dict[str, list[tuple[str, str]]], query: str) -> str | None:
    if not results:
        return None
    blocks: list[str] = [cardfmt.heading(f'Results for "{query}"', "Palworld catalog", emoji="🔎")]
    for kind, matches in results.items():
        lines = cardfmt.bullets(
            [f"**{name}**" + (f" — {blurb}" if blurb and blurb != name else "") for name, blurb in matches],
            limit=6,
        )
        blocks.append(cardfmt.section(kind, lines))
    blocks.append("-# Refine with `/palworld pal`, `/palworld item` or `/palworld skill`.")
    return cardfmt.compose(blocks, _footer_text(), MAX_RESPONSE_CHARS)


def format_stats(info: dict) -> str:
    if not info.get("ready"):
        return "🐾 Palworld database is not loaded yet — it builds in the background after start-up. Try again in a minute."
    synced = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(info.get("synced_at") or 0))
    blocks = [
        cardfmt.heading("Palworld database", f"Game version {info['game_version']} · extracted {info['extracted_at']}", emoji="🐾"),
        cardfmt.chunked(
            [
                f"Pals {info['pals']:,}",
                f"Items {info['items']:,}",
                f"Skills {info['skills']:,}",
                f"Recipes {info['recipes']:,}",
            ],
            per_line=2,
        ),
        f"Indexed {synced} · refreshed automatically in the background",
    ]
    return cardfmt.compose(blocks, _footer_text(), MAX_RESPONSE_CHARS)


INFO_TOPICS: dict[str, str] = {
    "elements": "Element types used by Pals and attacks, with counts from the database.",
    "work": "Work suitability slots Pals can fill at a base, each with a level from 1 to 4.",
    "breeding": "How offspring are decided from breeding power values and fixed pairs.",
    "stats": "What the base stats on a Pal mean (HP, melee, shot, defense, support, speed).",
    "commands": "Every Palworld slash command the bot provides.",
    "data": "Where this data comes from, its game version, and its license.",
}


def _info_card(title: str, emoji: str, blocks: list[str]) -> str:
    return cardfmt.compose([cardfmt.heading(title, emoji=emoji), *blocks], _footer_text(), MAX_RESPONSE_CHARS)


def format_info(topic: str, db: PalworldDatabase | None = None) -> str:
    info = (db.stats() if db else {}) or {}
    if topic == "elements":
        counts = db.element_counts() if db else []
        listing = cardfmt.chunked([f"{name} {count}" for name, count in counts], per_line=4) or "no data yet"
        return _info_card(
            "Palworld elements",
            "🔥",
            [
                "Every Pal and attack carries one or two elements; same-element attacks hit harder and some work slots are element-gated.",
                listing,
            ],
        )
    if topic == "work":
        counts = db.work_counts() if db else []
        listing = cardfmt.chunked([f"{name} {count}" for name, count in counts], per_line=4) or "no data yet"
        return _info_card(
            "Work suitability",
            "🛠️",
            [
                "Pals work at bases in slots such as Handiwork, Gathering, Mining and Watering; levels 1–4 set speed and unlock build tiers.",
                listing,
            ],
        )
    if topic == "breeding":
        return _info_card(
            "Breeding",
            "🥚",
            [
                cardfmt.bullets(
                    [
                        "Every breedable Pal has a breeding power value.",
                        "Fixed pairs listed in the game data always produce a specific child "
                        "(for example Relaxaurus + Sparkit → Relaxaurus Lux).",
                        "Otherwise the child is the breedable Pal whose breeding power is closest to the average of the two parents.",
                        "Pals inherit skills from parents and can be enriched for higher stats.",
                    ]
                ),
                "Check a pair with `/palworld breed`.",
            ],
        )
    if topic == "stats":
        return _info_card(
            "Base stats",
            "📊",
            [
                cardfmt.bullets(
                    [
                        "HP, melee attack, shot attack, defense, support and stamina are race values scaled around 100.",
                        "Run / ride / transport speed are movement values; food and stomach size set feeding intervals.",
                        "Work suitability and partner skills are usually the real reason to pick one Pal over another.",
                    ]
                ),
                "Look up any Pal with `/palworld pal`.",
            ],
        )
    if topic == "commands":
        return _info_card(
            "Palworld commands",
            "🎮",
            [
                cardfmt.bullets(
                    [
                        "`/palworld pal` — elements, stats, work suitability, partner skill, learned attacks, breeding power",
                        "`/palworld item` — item info plus its crafting recipe and where it is used",
                        "`/palworld skill` — active, passive and partner skill details and who learns them",
                        "`/palworld breed` — predicted offspring for two Pals",
                        "`/palworld search` — fuzzy search across Pals, items and skills",
                        "`/palworld random` — a random Pal",
                        "`/palworld info` — game mechanics explained",
                        "`/palworld status` — dataset version, record counts and sync state",
                    ],
                    limit=10,
                )
            ],
        )
    return _info_card(
        "About this database",
        "🗂️",
        [
            f"Game version {info.get('game_version', 'unknown')} · extracted {info.get('extracted_at', 'unknown')}",
            "Catalog: Pals, items, crafting recipes, active/passive/partner skills and fixed breeding pairs.",
            "Source: PalSphere community data dumps, extracted from the Palworld client data tables.",
            "Licensed for non-commercial use with attribution; Palworld and its names are © Pocketpair, Inc. "
            "Fetches are cached for a week and refreshed automatically, so the bot keeps working offline.",
        ],
    )
