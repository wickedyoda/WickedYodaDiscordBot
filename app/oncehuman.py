"""Once Human game database: ingest the community wiki and index it for slash commands.

Source: the Once Human Fandom wiki (https://once-human.fandom.com) through its
MediaWiki API. Every page carries a structured ``{{Infobox …}}`` template
(deviation, weapon, armor, item, npc, location, task, buildable), so the ingest
reads wikitext rather than scraping rendered HTML, and stays inside what the
site's robots.txt permits (``api.php`` only, no ``/api/`` on third-party
database sites).

Content license: the wiki is CC BY-SA (Fandom default). The bot caches parsed
records outside the repository, never redistributes them in the image, keeps
extracts short, and every response carries the attribution plus a link to the
source page.

Pure stdlib: no Discord imports, so both the ingest and the queries are unit-testable.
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
import urllib.parse
import urllib.request
from typing import Any

from app import cardfmt
from app.wikitext import MediaWikiClient, _clip, extract_summary, normalize_name, parse_infobox
from app.wikitext import strip_markup as strip_markup  # re-exported for callers and tests

WIKI_API = "https://once-human.fandom.com/api.php"
WIKI_PAGE = "https://once-human.fandom.com/wiki/"
USER_AGENT = "WickedYodaBot/1.0 (+https://github.com/wickedyoda/WickedYodaDiscordBot)"
ATTRIBUTION = "Data: [Once Human Wiki](<https://once-human.fandom.com>), CC BY-SA (unofficial; Once Human © Starry Studio/NetEase Games)"
HTTP_TIMEOUT_SECONDS = 40
REQUEST_DELAY_SECONDS = 0.2
BATCH_TITLES = 50
MAX_RESPONSE_CHARS = 1950
CACHE_TTL_SECONDS = 7 * 24 * 60 * 60

# Category tags worth storing: they carry grouping the infoboxes do not (enemy vs. companion, etc.).
TAG_CATEGORIES = (
    "Deviation",
    "Weapon",
    "Armor",
    "Ammo",
    "Weapon Mod",
    "Food",
    "Materials",
    "Tools",
    "Furniture",
    "Livestock",
    "Animal",
    "NPC",
    "Enemy",
    "Location",
    "Task",
    "Item",
)

KIND_LABELS = {
    "deviation": "Deviation",
    "weapon": "Weapon",
    "armor": "Armor",
    "item": "Item",
    "npc": "NPC",
    "location": "Location",
    "task": "Task",
    "buildable": "Buildable",
    "generic": "Entry",
    "memetic": "Memetic",
}

# Friendly labels for infobox parameters, in display order per kind.
FIELD_LABELS: dict[str, str] = {
    "type": "Type",
    "weapon_type": "Class",
    "armor_type": "Slot",
    "category": "Category",
    "rarity": "Rarity",
    "style": "Blueprint style",
    "dmg": "Damage",
    "fire_rate": "Fire rate",
    "magazine_capacity": "Magazine",
    "weakspot_dmg": "Weakspot bonus",
    "crit_rate": "Crit rate",
    "crit_dmg": "Crit damage",
    "melee_attack_range": "Melee range",
    "hp": "HP",
    "pollution_resist": "Pollution resist",
    "psi_intensity": "Psi intensity",
    "utility": "Utility",
    "unlock": "Unlocks",
    "item": "Produces",
    "variants": "Variants",
    "weight": "Weight",
    "durability": "Durability",
    "durability_fridge": "Durability (fridge)",
    "stack_size": "Stack size",
    "tradeability": "Tradeability",
    "seasonal_inheritance": "Season transfer",
    "linked": "Linked to",
    "memetic": "Memetic",
    "mod_type": "Mod slot",
    "status_effects": "Status effect",
    "attribute_effects": "Attribute effects",
    "region": "Region",
    "location": "Location",
    "coordinates": "Coordinates",
    "shop_type": "Shop",
    "enemy_type": "Enemy type",
    "status_energy": "Energy",
    "status_hydration": "Hydration",
    "pricestardust": "Stardust price",
    "explore_wilderness": "Wilderness loot",
    "explore_settlements": "Settlement loot",
    "explore_strongholds": "Stronghold loot",
    "gathering": "Gathering",
    "kitchen": "Kitchen",
    "supplies_workbench": "Supplies workbench",
    "supplies_workbench_intermediate": "Intermediate workbench",
    "supplies_workbench_advanced": "Advanced workbench",
    "dungeons": "Dungeons",
    "env_crops": "Crops",
    "env_flowers": "Flowers",
    "env_electricity": "Electricity",
    "env_music": "Music",
    "env_toy": "Toy",
    "env_redlight": "Red light",
    "env_hightemp": "High temp",
    "env_watter": "Water",
    "env_water": "Water",
    "pve_only": "PvE only",
    "weapon_features": "Features",
    "armor_features": "Features",
    "build_features": "Features",
    "structure_frame_type": "Frame type",
    "reward": "Rewards",
    "pricesell_links": "Sell (Links)",
    "pricebuy_material_points": "Material points",
    "pricesell_astral": "Sell (Astral)",
    "unlock_level": "Unlock level",
    "capture_rate": "Capture rate",
    "diet": "Diet",
}

DROP_FIELDS = {
    "icon",
    "photo",
    "thumbnail",
    "thumbnail-caption",
    "image",
    "map_icon",
    "wip",
    "quote",
    "quote-speaker",
    "season",
    "name",
    "todo",
    "note",
}

class OnceHumanDatabase:
    """SQLite index over the Once Human wiki catalogs."""

    def __init__(
        self,
        db_path: str,
        *,
        cache_dir: str | None = None,
        client: MediaWikiClient | None = None,
        tag_categories: tuple[str, ...] = TAG_CATEGORIES,
    ) -> None:
        self.db_path = str(db_path)
        self.cache_dir = str(cache_dir) if cache_dir else os.path.join(os.path.dirname(self.db_path), "oncehuman_raw")
        self.client = client or MediaWikiClient(WIKI_API)
        self.tag_categories = tag_categories
        self._lock = threading.RLock()
        self._conn: sqlite3.Connection | None = None
        self._status = "pending"
        self._status_detail = ""
        os.makedirs(os.path.dirname(self.db_path) or ".", exist_ok=True)

    # ------------------------------------------------------------------ plumbing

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
            with self._lock:
                row = conn.execute("SELECT COUNT(*) AS n FROM entities").fetchone()
        except sqlite3.Error:
            return False
        return bool(row and row["n"])

    # ------------------------------------------------------------------ ingest

    def _cache_file(self) -> str:
        return os.path.join(self.cache_dir, "wiki-dump.json")

    def _cached_payload(self) -> dict | None:
        """Last good dump, used when the wiki is unreachable."""
        try:
            with open(self._cache_file(), encoding="utf-8") as handle:
                payload = json.load(handle)
        except (OSError, json.JSONDecodeError):
            return None
        return payload if isinstance(payload, dict) and payload.get("pages") else None

    def collect(self, *, force: bool = False) -> dict:
        """Fetch the wiki into a single raw payload (cached on disk)."""
        cache_file = self._cache_file()
        if not force and os.path.exists(cache_file) and os.path.getsize(cache_file) > 4096:
            try:
                with open(cache_file, encoding="utf-8") as handle:
                    payload = json.load(handle)
                if isinstance(payload, dict) and payload.get("pages"):
                    return payload
            except (OSError, json.JSONDecodeError):
                pass
        titles = self.client.paginate({"action": "query", "list": "allpages", "apnamespace": "0", "aplimit": "500"}, "allpages")
        tags: dict[str, list[str]] = {}
        for category in self.tag_categories:
            for title in self.client.paginate(
                {"action": "query", "list": "categorymembers", "cmtitle": f"Category:{category}", "cmlimit": "500", "cmtype": "page"},
                "categorymembers",
            ):
                tags.setdefault(title, []).append(category)
        pages: dict[str, dict] = {}
        errors: list[str] = []
        for start in range(0, len(titles), BATCH_TITLES):
            batch = titles[start : start + BATCH_TITLES]
            try:
                fetched = self.client.pages(batch)
            except RuntimeError as exc:
                errors.append(str(exc))
                continue
            for title, record in fetched.items():
                record["tags"] = tags.get(title, [])
                pages[title] = record
        if not pages and errors:
            raise RuntimeError(errors[0])
        payload = {
            "collected_at": int(time.time()),
            "source": WIKI_PAGE.rstrip("/"),
            "page_count": len(pages),
            "pages": pages,
        }
        try:
            os.makedirs(self.cache_dir, exist_ok=True)
            with open(cache_file, "w", encoding="utf-8") as handle:
                json.dump(payload, handle)
        except OSError:
            pass
        return payload

    def build(self, payload: dict) -> dict:
        """Index a collected payload into SQLite."""
        conn = self._connect()
        with self._lock, conn:
            conn.executescript(
                """
                DROP TABLE IF EXISTS entities;
                DROP TABLE IF EXISTS entity_tags;
                DROP TABLE IF EXISTS meta;
                CREATE TABLE entities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL, name TEXT NOT NULL, name_norm TEXT NOT NULL, alias TEXT,
                    kind TEXT NOT NULL, type TEXT, rarity TEXT, style TEXT, summary TEXT,
                    fields TEXT NOT NULL, url TEXT, updated_at TEXT, searchable TEXT,
                    UNIQUE (kind, name_norm, title)
                );
                CREATE TABLE entity_tags (entity INTEGER NOT NULL, tag TEXT NOT NULL, UNIQUE (entity, tag));
                CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE INDEX idx_entities_norm ON entities (name_norm);
                CREATE INDEX idx_entities_kind ON entities (kind, name_norm);
                CREATE INDEX idx_entity_tags ON entity_tags (tag);
                """
            )
            rows: list[tuple] = []
            tag_rows: list[tuple[int, str]] = []
            counts: dict[str, int] = {}
            latest = ""
            for title, record in (payload.get("pages") or {}).items():
                wikitext = str(record.get("wikitext") or "")
                kind, fields = parse_infobox(wikitext)
                if not kind or not fields:
                    continue
                summary = extract_summary(wikitext)
                name = re.sub(r"\s+", " ", str(title)).strip()
                if not name:
                    continue
                alias = _clip(str(fields.get("name") or ""), 120)
                if normalize_name(alias) == normalize_name(name):
                    alias = ""
                searchable = " ".join(
                    filter(
                        None,
                        [
                            normalize_name(name),
                            normalize_name(alias),
                            normalize_name(", ".join(str(v) for v in fields.values())[:600]),
                            normalize_name(" ".join(record.get("tags") or [])),
                        ],
                    )
                )
                rows.append(
                    (
                        str(title),
                        _clip(name, 120),
                        normalize_name(name),
                        alias,
                        kind,
                        _clip(fields.get("type") or fields.get("weapon_type") or fields.get("armor_type") or "", 60),
                        _clip(fields.get("rarity") or "", 40),
                        _clip(fields.get("style") or "", 40),
                        summary,
                        json.dumps(fields, ensure_ascii=False),
                        WIKI_PAGE + urllib.parse.quote(str(title).replace(" ", "_")),
                        str(record.get("revision") or ""),
                        searchable,
                    )
                )
                counts[kind] = counts.get(kind, 0) + 1
                latest = max(latest, str(record.get("revision") or ""))
                if record.get("tags"):
                    tag_rows.append((len(rows) - 1, json.dumps(record["tags"])))
            conn.executemany(
                """
                INSERT OR REPLACE INTO entities (
                    title, name, name_norm, alias, kind, type, rarity, style, summary, fields, url, updated_at, searchable
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            # Tags need the inserted id; resolve by title.
            id_by_title = {row["title"]: row["id"] for row in conn.execute("SELECT id, title FROM entities").fetchall()}
            tag_pairs: list[tuple[int, str]] = []
            for index, encoded in tag_rows:
                title = rows[index][0]
                entity_id = id_by_title.get(title)
                if entity_id is None:
                    continue
                for tag in json.loads(encoded):
                    tag_pairs.append((entity_id, str(tag)))
            if tag_pairs:
                conn.executemany("INSERT OR IGNORE INTO entity_tags (entity, tag) VALUES (?, ?)", tag_pairs)
            conn.executemany(
                "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
                [
                    ("source", WIKI_PAGE),
                    ("collected_at", str(int(payload.get("collected_at") or time.time()))),
                    ("latest_revision", latest),
                    ("page_count", str(len(payload.get("pages") or {}))),
                    ("indexed_count", str(len(rows))),
                    ("kinds", json.dumps(counts)),
                ],
            )
        self._status = "ready"
        return counts

    def refresh(self, *, force: bool = False, max_age: int = CACHE_TTL_SECONDS) -> dict:
        """Collect + index, honouring the cached dump unless forced or stale."""
        meta = self.metadata()
        if meta and not force:
            age = time.time() - int(meta.get("collected_at") or 0)
            if age < max_age:
                self._status = "ready"
                if not meta.get("upstream_marker"):
                    marker = self.upstream_marker()
                    if marker:
                        self.set_meta("upstream_marker", marker)
                return {"status": "fresh", "age_seconds": int(age), **self.stats()}
        try:
            try:
                payload = self.collect(force=force)
            except Exception as exc:  # noqa: BLE001 - fall back to the last good dump
                cached = self._cached_payload()
                if not cached:
                    raise
                payload = cached
                payload["reused_cache"] = _clip(str(exc), 160)
            if not payload.get("pages"):
                raise RuntimeError("wiki returned no pages")
            counts = self.build(payload)
        except Exception as exc:  # network/API trouble must not take the bot down
            self._status = "error"
            self._status_detail = _clip(str(exc), 200)
            return {"status": "error", "error": self._status_detail}
        self._status = "ready"
        self._status_detail = ""
        marker = self.upstream_marker()
        if marker:
            self.set_meta("upstream_marker", marker)
        return {"status": "ok", **self.stats(), "kinds": counts}

    def upstream_marker(self) -> str:
        """Delegate to the client; probe failures must never break a refresh."""
        probe = getattr(self.client, "upstream_marker", None)
        if not callable(probe):
            return ""
        try:
            return str(probe() or "")
        except Exception:  # noqa: BLE001 - probe failures are non-fatal
            return ""

    # ------------------------------------------------------------------ queries

    def set_meta(self, key: str, value: str) -> None:
        conn = self._connect()
        with self._lock, conn:
            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (str(key), str(value)))

    def metadata(self) -> dict:
        try:
            conn = self._connect()
            with self._lock:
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
            kinds = {row["kind"]: row["n"] for row in conn.execute("SELECT kind, COUNT(*) AS n FROM entities GROUP BY kind").fetchall()}
            total = sum(kinds.values())
        try:
            parsed = json.loads(meta.get("kinds") or "{}")
        except json.JSONDecodeError:
            parsed = {}
        return {
            "ready": bool(total),
            "upstream_marker": meta.get("upstream_marker", ""),
            "entities": total,
            "kinds": kinds or parsed,
            "pages_seen": int(meta.get("page_count") or 0),
            "collected_at": int(meta.get("collected_at") or 0),
            "latest_revision": meta.get("latest_revision", ""),
        }

    _ORDER = "ORDER BY length(name_norm), CASE WHEN summary <> '' THEN 0 ELSE 1 END, title"

    def find(self, query: str, kinds: tuple[str, ...] | None = None) -> dict | None:
        conn = self._connect()
        norm = normalize_name(query)
        if not norm:
            return None
        scope = ""
        params: list[Any] = []
        if kinds:
            scope = " AND kind IN (" + ",".join("?" for _ in kinds) + ")"
            params = list(kinds)
        with self._lock:
            for clause, extra in (
                (f"WHERE name_norm = ?{scope}", [norm, *params]),
                (f"WHERE name_norm LIKE ?{scope}", [f"{norm}%", *params]),
                (f"WHERE (name_norm LIKE ? OR searchable LIKE ?){scope}", [f"%{norm}%", f"%{norm}%", *params]),
            ):
                row = conn.execute(f"SELECT * FROM entities {clause} {self._ORDER} LIMIT 1", extra).fetchone()
                if row:
                    entity = self._hydrate(row)
                    entity["matched"] = "exact" if clause.startswith("WHERE name_norm = ?") else "partial"
                    return entity
            candidates = [
                r["name_norm"]
                for r in conn.execute(f"SELECT name_norm FROM entities WHERE 1=1{scope} GROUP BY name_norm", params).fetchall()
            ]
        best = difflib.get_close_matches(norm, candidates, n=1, cutoff=0.8)
        if not best:
            return None
        with self._lock:
            row = conn.execute(f"SELECT * FROM entities WHERE name_norm = ?{scope} {self._ORDER} LIMIT 1", [best[0], *params]).fetchone()
        if row is None:
            return None
        entity = self._hydrate(row)
        entity["matched"] = "fuzzy"
        return entity

    def _hydrate(self, row: sqlite3.Row) -> dict:
        entity = dict(row)
        try:
            entity["fields"] = json.loads(entity.get("fields") or "{}")
        except json.JSONDecodeError:
            entity["fields"] = {}
        with self._lock:
            tags = self._connect().execute("SELECT tag FROM entity_tags WHERE entity = ? ORDER BY tag", (entity["id"],)).fetchall()
        entity["tag_list"] = [tag["tag"] for tag in tags]
        return entity

    def suggestions(self, query: str, kinds: tuple[str, ...] | None = None, limit: int = 25) -> list[str]:
        conn = self._connect()
        norm = normalize_name(query)
        scope = ""
        params: list[Any] = []
        if kinds:
            scope = " AND kind IN (" + ",".join("?" for _ in kinds) + ")"
            params = list(kinds)
        with self._lock:
            if not norm:
                rows = conn.execute(
                    f"SELECT name FROM entities WHERE 1=1{scope} GROUP BY name ORDER BY name LIMIT ?", params + [limit]
                ).fetchall()
                return [row["name"] for row in rows]
            names: list[str] = []
            for clause in (f"{norm}%", f"%{norm}%"):
                remaining = limit - len(names)
                if remaining <= 0:
                    break
                rows = conn.execute(
                    f"""
                    SELECT name, MIN(length(name_norm)) AS closeness FROM entities
                    WHERE name_norm LIKE ?{scope} GROUP BY name ORDER BY closeness, name LIMIT ?
                    """,
                    [clause, *params, remaining],
                ).fetchall()
                names.extend(row["name"] for row in rows if row["name"] not in names)
            if not names:
                lookup = {
                    row["name_norm"]: row["name"]
                    for row in conn.execute(
                        f"SELECT name_norm, MAX(name) AS name FROM entities WHERE 1=1{scope} GROUP BY name_norm", params
                    ).fetchall()
                }
                for match in difflib.get_close_matches(norm, list(lookup), n=limit, cutoff=0.6):
                    names.append(lookup[match])
        return names[:limit]

    def search(self, query: str, limit: int = 6) -> dict[str, list[tuple[str, str]]]:
        conn = self._connect()
        norm = normalize_name(query)
        if not norm:
            return {}
        like = f"%{norm}%"
        grouped: dict[str, list[tuple[str, str]]] = {}
        with self._lock:
            rows = conn.execute(
                "SELECT name, kind, type, rarity FROM entities WHERE name_norm LIKE ? OR searchable LIKE ? ORDER BY length(name_norm), name LIMIT 120",
                (like, like),
            ).fetchall()
        for row in rows:
            label = KIND_LABELS.get(row["kind"], row["kind"].title())
            blurb = " · ".join(filter(None, [str(row["type"] or ""), str(row["rarity"] or "")]))
            bucket = grouped.setdefault(label, [])
            if all(name != row["name"] for name, _ in bucket):
                bucket.append((row["name"], blurb))
        return {label: matches[:limit] for label, matches in grouped.items() if matches}

    def by_kind(self, kind: str, *, limit: int = 40) -> list[dict]:
        conn = self._connect()
        with self._lock:
            rows = conn.execute(
                "SELECT * FROM entities WHERE kind = ? ORDER BY name LIMIT ?",
                (kind, max(1, int(limit))),
            ).fetchall()
        return [dict(row) for row in rows]

    def random_entity(self, kind: str | None = None) -> dict | None:
        conn = self._connect()
        with self._lock:
            if kind:
                row = conn.execute("SELECT * FROM entities WHERE kind = ? ORDER BY RANDOM() LIMIT 1", (kind,)).fetchone()
            else:
                row = conn.execute("SELECT * FROM entities ORDER BY RANDOM() LIMIT 1").fetchone()
        return self._hydrate(row) if row else None

    def kind_counts(self) -> dict[str, int]:
        stats = self.stats()
        return dict(stats.get("kinds") or {})


# ---------------------------------------------------------------------- rendering


def _label(key: str) -> str:
    if key in FIELD_LABELS:
        return FIELD_LABELS[key]
    return key.replace("_", " ").title()


def _clean_value(key: str, value: str) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    if not text or text in {"-", "—", "N/A", "n/a", "TBA", "Unknown"}:
        return ""
    if key.startswith("env_"):
        if text.lower() in {"1", "yes", "true"}:
            return "yes"
        return text
    if key in {"pve_only", "pvp_only"} and text in {"1", "yes", "true"}:
        return "yes"
    if key in {"weapon_features", "armor_features", "status_effects", "attribute_effects", "variants"}:
        text = re.sub(r"\s*\*\s*", " · ", text).strip(" ·")
    return _clip(text, 300)


def field_lines(entity: dict, kind: str, fields: dict[str, str], limit: int = 14) -> list[str]:
    """Render infobox fields, kind-relevant ones first."""
    order = {
        "weapon": [
            "weapon_type",
            "type",
            "rarity",
            "style",
            "dmg",
            "fire_rate",
            "magazine_capacity",
            "weakspot_dmg",
            "crit_rate",
            "crit_dmg",
            "durability",
            "weight",
        ],
        "armor": ["armor_type", "type", "rarity", "style", "hp", "pollution_resist", "psi_intensity", "durability", "weight"],
        "deviation": ["type", "utility", "item", "unlock", "variants", "rarity"],
        "npc": ["type", "enemy_type", "shop_type", "location", "region", "coordinates"],
        "location": ["type", "region", "location", "coordinates"],
        "task": ["type", "region", "location", "reward"],
        "buildable": ["type", "category", "rarity", "durability"],
    }.get(kind, ["type", "category", "rarity", "style"])
    extras = {
        "weapon": ["weapon_features"],
        "armor": ["armor_features"],
        "deviation": [key for key in fields if key.startswith("env_")],
        "item": ["status_effects", "attribute_effects"],
    }
    shown: list[str] = []
    used: set[str] = set()
    for key in order + extras.get(kind, []):
        if key in fields:
            value = _clean_value(key, fields[key])
            if value:
                shown.append(f"{_label(key)}: {value}")
            used.add(key)
    # Remaining useful scalars (loot sources, stack sizes, prices) that the infobox carries.
    for key, raw in fields.items():
        if key in used or key in DROP_FIELDS or len(shown) >= limit:
            continue
        value = _clean_value(key, raw)
        if value and len(value) <= 200:
            shown.append(f"{_label(key)}: {value}")
    return shown[:limit]


KIND_EMOJI = {
    "deviation": "🧬",
    "weapon": "🔫",
    "armor": "🛡️",
    "item": "📦",
    "npc": "🧑",
    "location": "📍",
    "task": "📋",
    "buildable": "🏗️",
    "build": "🗄️",
    "memetic": "🧠",
}


def format_entity(entity: dict, limit: int = MAX_RESPONSE_CHARS) -> str:
    kind = str(entity.get("kind") or "item")
    label = KIND_LABELS.get(kind, kind.title())
    emoji = KIND_EMOJI.get(kind, "📦")
    blocks: list[str] = []
    if entity.get("matched") == "fuzzy":
        blocks.append("-# 🔎 No exact match for that name — showing the closest entry.")
    subtitle = " · ".join(
        filter(None, [label, str(entity.get("type") or ""), str(entity.get("rarity") or ""), str(entity.get("style") or "")])
    )
    blocks.append(cardfmt.heading(str(entity.get("name")), subtitle, emoji=emoji))
    if entity.get("alias"):
        blocks.append(f"-# Also listed as: {entity['alias']}")
    if entity.get("summary"):
        blocks.append(cardfmt.quote(cardfmt.clip(entity["summary"], 320)))
    try:
        fields = (
            json.loads(entity.get("fields") or "{}") if isinstance(entity.get("fields"), str) else (entity.get("fields") or {})
        )
    except json.JSONDecodeError:
        fields = {}
    shown = {part.strip().lower() for part in subtitle.split(" · ") if part}
    lines = [
        line for line in field_lines(entity, kind, fields) if line.partition(": ")[2].strip().lower() not in shown
    ]
    if lines:
        blocks.append(cardfmt.section("Details", "\n".join(lines)))
    if entity.get("tag_list"):
        blocks.append("🏷️ " + " · ".join(entity["tag_list"][:8]))
    blocks.append(f"🔗 {entity.get('url', '')}")
    return cardfmt.compose(blocks, ATTRIBUTION, limit)


def format_search(results: dict[str, list[tuple[str, str]]], query: str) -> str | None:
    if not results:
        return None
    blocks: list[str] = [cardfmt.heading(f'Results for "{query}"', "Once Human catalog", emoji="🔎")]
    for label, matches in results.items():
        rows = cardfmt.bullets(
            [f"**{name}**" + (f" — {blurb}" if blurb else "") for name, blurb in matches],
            limit=6,
        )
        blocks.append(cardfmt.section(label, rows))
    blocks.append("-# Full record: `/oncehuman deviation | weapon | armor | item | npc | location`.")
    return cardfmt.compose(blocks, ATTRIBUTION, MAX_RESPONSE_CHARS)


def format_stats(info: dict) -> str:
    if not info.get("ready"):
        return "🧟 The Once Human database is not loaded yet — it ingests the wiki in the background after start-up."
    kinds = info.get("kinds") or {}
    listing = cardfmt.chunked(
        [f"{KIND_LABELS.get(kind, kind.title())} {count:,}" for kind, count in sorted(kinds.items(), key=lambda kv: -kv[1])],
        per_line=3,
    )
    synced = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(info.get("collected_at") or 0))
    blocks = [
        cardfmt.heading("Once Human database", f"{info['entities']:,} records from {info.get('pages_seen', 0):,} wiki pages", emoji="🧟"),
        listing,
        f"Wiki revision marker {info.get('latest_revision') or 'unknown'} · ingested {synced}",
    ]
    return cardfmt.compose(blocks, ATTRIBUTION, MAX_RESPONSE_CHARS)


INFO_TOPICS: dict[str, str] = {
    "deviations": "What Deviations are, how to capture them and what they do in a territory.",
    "blueprints": "Blueprint styles, star levels, fragments and Starchrom upgrades.",
    "gear": "Weapons, armor, mods, calibrations and the stats that matter.",
    "pollution": "Pollution, immunity and the mechanics behind them.",
    "scenarios": "Servers and scenarios (Eternaland, Prime War, Way of Winter, RaidZone).",
    "commands": "Every Once Human slash command the bot provides.",
    "data": "Where this data comes from and how it is licensed.",
}


def _info_card(title: str, emoji: str, blocks: list[str]) -> str:
    return cardfmt.compose([cardfmt.heading(title, emoji=emoji), *blocks], ATTRIBUTION, MAX_RESPONSE_CHARS)


def format_info(topic: str, db: OnceHumanDatabase | None = None) -> str:
    counts = (db.kind_counts() if db else {}) or {}
    if topic == "deviations":
        return _info_card(
            "Deviations",
            "🧬",
            [
                cardfmt.bullets(
                    [
                        "Deviations are Stardust-touched creatures and objects. You capture them and assign them to a Containment Unit in your territory.",
                        "They work as artisans, gatherers, generators and producers, and combat Deviations can fight alongside you.",
                        "Each has a utility, an environment need list (electricity, crops, toys, red light, …) and often a produced item or unlock.",
                    ]
                ),
                f"The index holds {counts.get('deviation', 0)} Deviations — look one up with `/oncehuman deviation`.",
            ],
        )
    if topic == "blueprints":
        return _info_card(
            "Blueprints and stars",
            "📐",
            [
                cardfmt.bullets(
                    [
                        "Weapons and armor are crafted from blueprints, and each blueprint has a style: Huntsman, Wanderer, Operator, Juggernaut, Beyonder or Stranger.",
                        "Blueprint Fragments of the same style unlock and upgrade a blueprint; matching fragments give double enhancement XP.",
                        "Star level raises the crafted item's potential, and higher stars need Starchrom.",
                        "Weapon tiers I–V decide crafting materials and level requirements.",
                    ]
                )
            ],
        )
    if topic == "gear":
        return _info_card(
            "Gear",
            "🔫",
            [
                cardfmt.chunked(
                    [
                        f"Weapons {counts.get('weapon', 0)}",
                        f"Armor {counts.get('armor', 0)}",
                        f"Items (mods, ammo, tools) {counts.get('item', 0)}",
                    ]
                ),
                cardfmt.bullets(
                    [
                        "Weapon infoboxes carry damage, fire rate, magazine size, weakspot damage, crit rate and crit damage, plus keyword features.",
                        "Armor carries HP range, pollution resistance and psi intensity across tiers.",
                    ]
                ),
                "Look anything up with `/oncehuman weapon` or `/oncehuman armor`.",
            ],
        )
    if topic == "pollution":
        return _info_card(
            "Pollution",
            "☣️",
            [
                cardfmt.bullets(
                    [
                        "Exposure to Stardust-tainted environments builds up Pollution, which costs HP and blocks some benefits until cured.",
                        "Armor pollution resistance reduces the rate of buildup, and cooked food, clean water and shelter reduce risk.",
                    ]
                ),
                "Check a piece of armor with `/oncehuman armor` — the pollution resist field lists values by tier.",
            ],
        )
    if topic == "scenarios":
        return _info_card(
            "Servers and scenarios",
            "🌍",
            [
                cardfmt.bullets(
                    [
                        "Once Human runs on rotating scenarios — seasonal worlds that start fresh, plus modes such as Prime War, RaidZone, Eternaland and the winter scenario.",
                        "Items marked seasonal-transfer-only move between scenarios through the Spacetime Backpack; the rest stay in their world.",
                        "Most wiki records note the scenario or source a drop belongs to.",
                    ]
                )
            ],
        )
    if topic == "commands":
        return _info_card(
            "Once Human commands",
            "🎮",
            [
                cardfmt.bullets(
                    [
                        "`/oncehuman deviation` — captureable Deviations: utility, produced item, environment needs, variants",
                        "`/oncehuman weapon` — weapon stats: damage, fire rate, magazine, crit, features",
                        "`/oncehuman armor` — armor stats by tier, pollution resistance, set features",
                        "`/oncehuman item` — any item: type, rarity, stack, prices, where it comes from",
                        "`/oncehuman npc` — characters and merchants with locations",
                        "`/oncehuman location` — settlements, strongholds and points of interest with coordinates",
                        "`/oncehuman search` — fuzzy search across every catalog",
                        "`/oncehuman random` — a random record",
                        "`/oncehuman info` — how the systems work",
                        "`/oncehuman status` — what version of the wiki data is loaded",
                        "`/oncehuman sync` — refresh the index from the wiki",
                    ],
                    limit=12,
                )
            ],
        )
    return _info_card(
        "About this database",
        "🗂️",
        [
            "Source: the community Once Human wiki on Fandom, read through its MediaWiki API and the structured infobox templates on each page.",
            f"Indexed records: {sum(counts.values()):,} (Deviations {counts.get('deviation', 0)}, weapons {counts.get('weapon', 0)}, "
            f"armor {counts.get('armor', 0)}, NPCs {counts.get('npc', 0)}, items {counts.get('item', 0)}).",
            "Wiki text is licensed CC BY-SA; the bot caches parsed records locally, does not redistribute them with the code, "
            "keeps extracts short and always links the source page.",
            "Once Human and its names are © Starry Studio / NetEase Games. This is an unofficial fan integration.",
        ],
    )
