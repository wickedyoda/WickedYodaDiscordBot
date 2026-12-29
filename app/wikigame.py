"""Generic wiki-backed game databases (Rainbow 6 Siege, GTA V, Skyrim, ARK, R.E.P.O., Civ VI).

Each game is described by a :class:`GameSpec`: which MediaWiki API to read, which
categories (or link sources) make up each kind of record, which infobox templates
carry the structured fields, and the attribution line every response must carry.

The engine is the same shape as the Once Human and Palworld indexes: cache the raw
wikitext dump under ``DATA_DIR``, build a SQLite index from it, and never touch the
network from a slash command. Rebuilds are driven by :mod:`app.gamedata`.

Pure stdlib, so the ingest and the queries are unit-testable without Discord.
"""

from __future__ import annotations

import difflib
import json
import os
import re
import sqlite3
import threading
import time
import urllib.parse
from dataclasses import dataclass, field
from typing import Any

from app import cardfmt
from app.wikitext import MediaWikiClient, _clip, extract_summary, normalize_name, parse_params, strip_markup, template_spans

MAX_RESPONSE_CHARS = 1950
CACHE_TTL_SECONDS = 7 * 24 * 60 * 60
BATCH_TITLES = 50

# Pages that are indexes, lists or subpages rather than a single record.
_SKIP_TITLE_PREFIXES = (
    "List of",
    "Category:",
    "Template:",
    "File:",
    "User:",
    "Help:",
    "Project:",
    "ARK: Survival Evolved Wiki",
    "R.E.P.O. Wiki",
)
_SKIP_TITLE_PATTERNS = (
    re.compile(r"\(disambiguation\)", re.I),
    re.compile(r"^Mod:", re.I),
    re.compile(r"^ARK Additions", re.I),
)


@dataclass(frozen=True)
class KindSpec:
    """One searchable kind of record inside a game."""

    key: str
    label: str
    plural: str
    emoji: str
    categories: tuple[str, ...] = ()
    templates: tuple[str, ...] = ()
    subcategories: bool = False
    links_from: tuple[str, ...] = ()
    require_categories: tuple[str, ...] = ()


@dataclass(frozen=True)
class GameSpec:
    """Everything the engine needs to ingest and render one game."""

    key: str
    label: str
    emoji: str
    api_url: str
    page_base: str
    attribution: str
    kinds: tuple[KindSpec, ...]
    suffix: str = ""
    note: str = ""
    max_pages: int = 3500
    template_text: tuple[tuple[str, str], ...] = ()


# --------------------------------------------------------------------------- specs

R6S = GameSpec(
    key="r6s",
    label="Rainbow 6 Siege",
    emoji="🎯",
    api_url="https://rainbowsix.fandom.com/api.php",
    page_base="https://rainbowsix.fandom.com/wiki/",
    attribution=(
        "Data: [Rainbow Six Wiki](https://rainbowsix.fandom.com), CC BY-SA "
        "(unofficial; Tom Clancy's Rainbow Six Siege © Ubisoft)"
    ),
    kinds=(
        KindSpec(
            "operator",
            "Operator",
            "Operators",
            "🎯",
            categories=("Characters of Tom Clancy's Rainbow Six Siege",),
            templates=("infobox/operator",),
        ),
        KindSpec(
            "weapon",
            "Weapon",
            "Weapons",
            "🔫",
            categories=("Weapons of Tom Clancy's Rainbow Six Siege",),
            templates=("infobox/weapon",),
        ),
        KindSpec(
            "gadget",
            "Gadget",
            "Gadgets",
            "🧰",
            categories=("Gadgets of Tom Clancy's Rainbow Six Siege",),
            templates=("infobox/gadget", "infobox/weapon"),
        ),
        KindSpec(
            "map",
            "Map",
            "Maps",
            "🗺️",
            categories=("Siege Maps",),
            templates=("infobox/map", "infobox/level"),
        ),
    ),
)

GTAV = GameSpec(
    key="gtav",
    label="Grand Theft Auto V",
    emoji="🚗",
    api_url="https://gta.fandom.com/api.php",
    page_base="https://gta.fandom.com/wiki/",
    attribution=(
        "Data: [GTA Wiki](https://gta.fandom.com), CC BY-SA "
        "(unofficial; Grand Theft Auto V © Rockstar Games)"
    ),
    kinds=(
        KindSpec(
            "vehicle", "Vehicle", "Vehicles", "🚗", categories=("Vehicles in GTA V",), templates=("infobox vehicle",), subcategories=True
        ),
        KindSpec(
            "weapon", "Weapon", "Weapons", "🔫", categories=("Weapons in GTA V",), templates=("infobox weapon",), subcategories=True
        ),
        KindSpec(
            "character",
            "Character",
            "Characters",
            "🧑",
            categories=("Characters in GTA V",),
            templates=("infobox character",),
            subcategories=True,
        ),
        KindSpec(
            "location",
            "Location",
            "Locations",
            "📍",
            categories=("Locations in GTA V",),
            templates=("infobox location", "infobox business"),
            subcategories=True,
        ),
        KindSpec(
            "mission",
            "Mission",
            "Missions",
            "🎬",
            templates=("infobox mission",),
            links_from=("Template:Gtav missions",),
            require_categories=("Storyline missions", "Heist missions", "Side missions"),
        ),
    ),
    max_pages=2600,
    template_text=(
        ("VO", "Grand Theft Auto V and Grand Theft Auto Online"),
        ("V", "Grand Theft Auto V"),
        ("O", "Grand Theft Auto Online"),
        ("VI", "Grand Theft Auto VI"),
        ("GTALCS", "Grand Theft Auto: Liberty City Stories"),
    ),
)

SKYRIM = GameSpec(
    key="skyrim",
    label="The Elder Scrolls V: Skyrim",
    emoji="🗡️",
    api_url="https://elderscrolls.fandom.com/api.php",
    page_base="https://elderscrolls.fandom.com/wiki/",
    attribution=(
        "Data: [The Elder Scrolls Wiki](https://elderscrolls.fandom.com), CC BY-SA "
        "(unofficial; The Elder Scrolls V: Skyrim © Bethesda Softworks)"
    ),
    kinds=(
        KindSpec("weapon", "Weapon", "Weapons", "🗡️", categories=("Skyrim: Weapons",), templates=("skyrimweapons",), subcategories=True),
        KindSpec("armor", "Armor", "Armor", "🛡️", categories=("Skyrim: Armor",), templates=("skyrimarmor",), subcategories=True),
        KindSpec(
            "item",
            "Item",
            "Items",
            "📦",
            categories=("Skyrim: Items", "Skyrim: Unique Items"),
            templates=("skyrimitems",),
            subcategories=True,
        ),
        KindSpec(
            "spell",
            "Spell",
            "Spells",
            "✨",
            categories=("Skyrim: Spells",),
            templates=("skyrimspells", "dragonbornspells"),
            subcategories=True,
        ),
        KindSpec("quest", "Quest", "Quests", "📜", categories=("Skyrim: Quests",), templates=("skyrimquests",), subcategories=True),
        KindSpec(
            "location",
            "Location",
            "Locations",
            "📍",
            categories=("Skyrim: Locations",),
            templates=("skyrimlocations",),
            subcategories=True,
        ),
        KindSpec(
            "character",
            "Character",
            "Characters",
            "🧝",
            categories=("Skyrim: Characters",),
            templates=("skyrimcharacters",),
            subcategories=True,
        ),
    ),
    suffix=" (Skyrim)",
    max_pages=3600,
    template_text=(
        ("Skyrim", "Skyrim"),
        ("Dragonborn", "Dragonborn"),
        ("Dawnguard", "Dawnguard"),
        ("Hearthfire", "Hearthfire"),
    ),
)

ARKSE = GameSpec(
    key="arkse",
    label="ARK: Survival Evolved",
    emoji="🦖",
    api_url="https://ark.fandom.com/api.php",
    page_base="https://ark.fandom.com/wiki/",
    attribution=(
        "Data: [ARK Wiki](https://ark.fandom.com), CC BY-NC-SA "
        "(unofficial; ARK: Survival Evolved © Studio Wildcard)"
    ),
    kinds=(
        KindSpec("creature", "Creature", "Creatures", "🦖", categories=("Creatures",), templates=("infobox creature",)),
        KindSpec("weapon", "Weapon", "Weapons", "⚔️", categories=("Weapons",), templates=("infobox weapon",)),
        KindSpec("armor", "Armor", "Armor", "🛡️", categories=("Armor",), templates=("infobox armor",)),
        KindSpec("structure", "Structure", "Structures", "🏠", categories=("Structures",), templates=("infobox structure",)),
        KindSpec("consumable", "Consumable", "Consumables", "🍖", categories=("Consumables",), templates=("infobox consumable",)),
        KindSpec("resource", "Resource", "Resources", "⛏️", categories=("Resources",), templates=("infobox resource",)),
        KindSpec("item", "Item", "Items", "📦", categories=("Items",), templates=("infobox item",)),
    ),
    max_pages=3600,
)

ARKSA = GameSpec(
    key="arksa",
    label="ARK: Survival Ascended",
    emoji="🦕",
    api_url="https://ark.fandom.com/api.php",
    page_base="https://ark.fandom.com/wiki/",
    attribution=(
        "Data: [ARK Wiki](https://ark.fandom.com), CC BY-NC-SA "
        "(unofficial; ARK: Survival Ascended © Studio Wildcard)"
    ),
    kinds=ARKSE.kinds,
    note="shares the ARK Wiki catalog with ARK: Survival Evolved (the wiki documents both games together)",
    max_pages=3600,
)

REPO = GameSpec(
    key="repo",
    label="R.E.P.O.",
    emoji="🤖",
    api_url="https://repogame.fandom.com/api.php",
    page_base="https://repogame.fandom.com/wiki/",
    attribution=(
        "Data: [R.E.P.O. Wiki](https://repogame.fandom.com), CC BY-SA (unofficial; R.E.P.O. © semiwork)"
    ),
    kinds=(
        KindSpec("enemy", "Enemy", "Enemies", "👹", categories=("Enemies",), templates=("monster", "enemy", "character")),
        KindSpec("location", "Location", "Locations", "📍", categories=("Locations",), templates=("location",)),
        KindSpec("valuable", "Valuable", "Valuables", "💰", categories=("Valuables",), templates=("valuable",)),
        KindSpec("item", "Item", "Items", "📦", categories=("Items",), templates=("item",)),
    ),
    max_pages=200,
)

CIV6 = GameSpec(
    key="civ6",
    label="Sid Meier's Civilization VI",
    emoji="🏛️",
    api_url="https://civilization.fandom.com/api.php",
    page_base="https://civilization.fandom.com/wiki/",
    attribution=(
        "Data: [Civilization Wiki](https://civilization.fandom.com), CC BY-SA "
        "(unofficial; Sid Meier's Civilization VI © Firaxis Games/2K)"
    ),
    kinds=(
        KindSpec("leader", "Leader", "Leaders", "👑", categories=("Leaders (Civ6)",), templates=("leader (civ6)",)),
        KindSpec("civilization", "Civilization", "Civilizations", "🏛️", categories=("Civilizations (Civ6)",), templates=("civ (civ6)",)),
        KindSpec(
            "unit",
            "Unit",
            "Units",
            "⚔️",
            categories=("Units (Civ6)", "Civilian units (Civ6)", "Support units (Civ6)", "Religious units (Civ6)"),
            templates=("unit (civ6)",),
        ),
        KindSpec("building", "Building", "Buildings", "🏗️", categories=("Buildings (Civ6)",), templates=("building (civ6)",)),
        KindSpec("wonder", "Wonder", "Wonders", "🗿", categories=("Wonders (Civ6)",), templates=("wonder (civ6)",)),
        KindSpec("district", "District", "Districts", "🏘️", categories=("Districts (Civ6)",), templates=("district (civ6)",)),
        KindSpec(
            "technology", "Technology", "Technologies", "🔬", categories=("Technologies (Civ6)",), templates=("technology (civ6)",)
        ),
        KindSpec("civic", "Civic", "Civics", "📜", categories=("Civics (Civ6)",), templates=("civic (civ6)",)),
        KindSpec("government", "Government", "Governments", "🏛️", categories=("Governments (Civ6)",), templates=("government (civ6)",)),
        KindSpec("resource", "Resource", "Resources", "💎", categories=("Resources (Civ6)",), templates=("resource (civ6)",)),
    ),
    suffix=" (Civ6)",
    max_pages=1500,
    template_text=(
        ("Capital6", "Capital"),
        ("TradeRoute6", "Trade Route"),
        ("Production6", "Production"),
        ("District6", "District"),
        ("Science6", "Science"),
        ("Culture6", "Culture"),
        ("Gold6", "Gold"),
        ("Food6", "Food"),
        ("Faith6", "Faith"),
        ("Housing6", "Housing"),
        ("Amenities6", "Amenities"),
        ("Grievances6", "Grievances"),
        ("GS", "Gathering Storm"),
        ("RNF", "Rise and Fall"),
    ),
)

GAME_SPECS: dict[str, GameSpec] = {spec.key: spec for spec in (R6S, GTAV, SKYRIM, ARKSE, ARKSA, REPO, CIV6)}

# Specs that carry their own database: ARK SA is an alias of the shared ARK catalog.
DATABASE_SPECS: tuple[GameSpec, ...] = (R6S, GTAV, SKYRIM, ARKSE, REPO, CIV6)
SHARED_SPECS: dict[str, str] = {"arksa": "arkse"}

_FIELD_DROP_PREFIXES = (
    "blueprintpath",
    "blueprint",
    "entityid",
    "cheat",
    "spawn",
    "modelnumber",
    "console",
    "admin",
)

_FIELD_DROP = {
    "image",
    "image1",
    "image2",
    "image3",
    "image4",
    "caption",
    "caption1",
    "caption-image1",
    "caption2",
    "title",
    "title1",
    "name",
    "icon",
    "logo",
    "photo",
    "sound",
    "video",
    "filename",
    "quote",
    "tabber",
    "othernames",
}


def _normalize_template_name(value: str) -> str:
    return re.sub(r"\s+", " ", value.replace("_", " ")).strip().lower()


def parse_template(wikitext: str, accepted: tuple[str, ...]) -> tuple[str, dict[str, str]]:
    """Return ``(template_name, fields)`` for the first template in ``accepted``.

    Game wikis use several shapes — ``{{Infobox creature|...}}``, ``{{Infobox/Operator|...}}``,
    ``{{SkyrimWeapons|...}}``, ``{{Leader (Civ6)|...}}`` — and some are written on one line
    while others span dozens of lines, so both the name match and the parameter split
    have to be generic.
    """
    wanted = {_normalize_template_name(name) for name in accepted}
    text = str(wikitext or "")
    for start, end in template_spans(text):
        # Wiki infoboxes carry editing instructions in HTML comments right after the name.
        inner = re.sub(r"<!--.*?-->", " ", text[start + 2 : end - 2], flags=re.S)
        head, _, body = inner.partition("|")
        name = _normalize_template_name(head)
        if not name or (wanted and name not in wanted):
            continue
        fields: dict[str, str] = {}
        for chunk in parse_params(body):
            key, sep, value = chunk.partition("=")
            if not sep:
                continue
            key = re.sub(r"\s+", " ", key.replace("_", " ")).strip().lower()
            if not key or key in fields:
                continue
            clean = strip_markup(value)
            clean = re.sub(r"\s+", " ", clean).strip()
            if clean:
                fields[key] = clean
        return name, fields
    return "", {}


def expand_shorthand(text: str, spec: GameSpec) -> str:
    """Expand the game wiki's shorthand templates that would otherwise strip to nothing.

    GTA Wiki writes ``featured in {{V}}``; Civilization Wiki writes ``{{Production6}}``;
    Elder Scrolls Wiki writes ``appears in {{Skyrim}}``. Without expansion the summaries
    read "featured in ." so the handful of shorthand templates each wiki leans on is
    mapped to plain words before parsing.
    """
    out = re.sub(
        r"\{\{\s*w\s*\|([^|}]+)(?:\|([^}|]+))?\}\}",
        lambda match: (match.group(2) or match.group(1)).strip(),
        text,
        flags=re.I,
    )
    for name, replacement in spec.template_text:
        out = re.sub(r"\{\{\s*" + re.escape(name) + r"\s*\}\}", replacement, out)
    return out


def _display_name(title: str, spec: GameSpec) -> str:
    name = re.sub(r"\s+", " ", str(title or "")).strip()
    if spec.suffix and name.endswith(spec.suffix):
        name = name[: -len(spec.suffix)].strip()
    return name


def _acceptable_title(title: str) -> bool:
    if not title or "/" in title:
        return False
    if title.startswith(_SKIP_TITLE_PREFIXES):
        return False
    return not any(pattern.search(title) for pattern in _SKIP_TITLE_PATTERNS)


class WikiGameDatabase:
    """SQLite index over one game's wiki categories."""

    def __init__(
        self,
        spec: GameSpec,
        db_path: str,
        *,
        cache_dir: str | None = None,
        client: MediaWikiClient | None = None,
    ) -> None:
        self.spec = spec
        self.db_path = str(db_path)
        self.cache_dir = str(cache_dir) if cache_dir else os.path.join(os.path.dirname(self.db_path), f"{spec.key}_raw")
        self.client = client or MediaWikiClient(spec.api_url)
        self._lock = threading.RLock()
        self._conn: sqlite3.Connection | None = None
        self._status = "pending"
        self._status_detail = ""
        self.kind_by_key = {kind.key: kind for kind in spec.kinds}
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
        try:
            with open(self._cache_file(), encoding="utf-8") as handle:
                payload = json.load(handle)
        except (OSError, json.JSONDecodeError):
            return None
        return payload if isinstance(payload, dict) and payload.get("pages") else None

    def _category_titles(self, category: str, *, subcategories: bool = False) -> list[str]:
        titles = self.client.paginate(
            {"action": "query", "list": "categorymembers", "cmtitle": f"Category:{category}", "cmlimit": "500", "cmtype": "page"},
            "categorymembers",
        )
        if subcategories:
            subcats = self.client.paginate(
                {
                    "action": "query",
                    "list": "categorymembers",
                    "cmtitle": f"Category:{category}",
                    "cmlimit": "500",
                    "cmtype": "subcat",
                },
                "categorymembers",
            )
            for subcat in subcats[:40]:
                titles.extend(
                    self.client.paginate(
                        {
                            "action": "query",
                            "list": "categorymembers",
                            "cmtitle": subcat,
                            "cmlimit": "500",
                            "cmtype": "page",
                        },
                        "categorymembers",
                    )
                )
        return titles

    def _linked_titles(self, title: str) -> list[str]:
        """Titles linked from a navbox/listing page, ignoring files and templates."""
        pages = self.client.pages([title])
        record = next(iter(pages.values()), None)
        if not record:
            return []
        wikitext = str(record.get("wikitext") or "")
        out: list[str] = []
        for match in re.finditer(r"\[\[([^\]|#]+)(?:\|[^\]]*)?\]\]", wikitext):
            target = match.group(1).strip()
            if not target or target.startswith(("File:", "Category:", "Template:", "Image:", ":")):
                continue
            out.append(target)
        return out

    def collect(self, *, force: bool = False) -> dict:
        """Fetch the configured categories into a single raw payload (cached on disk)."""
        cache_file = self._cache_file()
        if not force and os.path.exists(cache_file) and os.path.getsize(cache_file) > 4096:
            cached = self._cached_payload()
            if cached and cached.get("spec_format") == self.spec.key:
                return cached

        kind_titles: dict[str, list[str]] = {}
        seen: set[str] = set()
        for kind in self.spec.kinds:
            titles: list[str] = []
            for category in kind.categories:
                titles.extend(self._category_titles(category, subcategories=kind.subcategories))
            if kind.links_from:
                linked: list[str] = []
                for page in kind.links_from:
                    linked.extend(self._linked_titles(page))
                if kind.require_categories:
                    allowed: set[str] = set()
                    for category in kind.require_categories:
                        allowed |= set(self._category_titles(category))
                    linked = [title for title in linked if title in allowed]
                titles.extend(linked)
            accepted = [title for title in titles if _acceptable_title(title)]
            kind_titles[kind.key] = [title for title in accepted if title not in seen][: self.spec.max_pages]
            seen.update(kind_titles[kind.key])

        all_titles = [title for titles in kind_titles.values() for title in titles]
        pages: dict[str, dict] = {}
        errors: list[str] = []
        for start in range(0, len(all_titles), BATCH_TITLES):
            batch = all_titles[start : start + BATCH_TITLES]
            try:
                fetched = self.client.pages(batch)
            except RuntimeError as exc:
                errors.append(str(exc))
                continue
            pages.update(fetched)
        if not pages and errors:
            raise RuntimeError(errors[0])

        by_kind_actual: dict[str, list[str]] = {kind.key: [] for kind in self.spec.kinds}
        for kind_key, titles in kind_titles.items():
            for title in titles:
                for fetched_title in pages:
                    if normalize_name(fetched_title) == normalize_name(title):
                        by_kind_actual[kind_key].append(fetched_title)
                        break
        payload = {
            "spec_format": self.spec.key,
            "collected_at": int(time.time()),
            "source": self.spec.page_base.rstrip("/"),
            "page_count": len(pages),
            "kinds": by_kind_actual,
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
        kind_of: dict[str, str] = {}
        for kind_key, titles in (payload.get("kinds") or {}).items():
            for title in titles or []:
                kind_of.setdefault(str(title), str(kind_key))
        with self._lock, conn:
            conn.executescript(
                """
                DROP TABLE IF EXISTS entities;
                DROP TABLE IF EXISTS meta;
                CREATE TABLE entities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    name TEXT NOT NULL,
                    name_norm TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    summary TEXT,
                    fields TEXT NOT NULL,
                    url TEXT,
                    updated_at TEXT,
                    searchable TEXT,
                    UNIQUE (kind, name_norm)
                );
                CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE INDEX idx_entities_norm ON entities (name_norm);
                CREATE INDEX idx_entities_kind ON entities (kind, name_norm);
                """
            )
            rows: list[tuple] = []
            counts: dict[str, int] = {}
            latest = ""
            for title, record in (payload.get("pages") or {}).items():
                kind = kind_of.get(str(title), "")
                if not kind:
                    continue
                wikitext = expand_shorthand(str(record.get("wikitext") or ""), self.spec)
                spec = self.kind_by_key.get(kind)
                _, fields = parse_template(wikitext, spec.templates if spec else ())
                summary = extract_summary(wikitext)
                name = _display_name(str(title), self.spec)
                if not name:
                    continue
                searchable = " ".join(
                    filter(
                        None,
                        [
                            normalize_name(name),
                            normalize_name(", ".join(str(value) for value in list(fields.values())[:12])[:400]),
                        ],
                    )
                )
                rows.append(
                    (
                        str(title),
                        _clip(name, 120),
                        normalize_name(name),
                        kind,
                        summary,
                        json.dumps(fields, ensure_ascii=False),
                        self.spec.page_base + urllib.parse.quote(str(title).replace(" ", "_")),
                        str(record.get("revision") or ""),
                        searchable,
                    )
                )
                counts[kind] = counts.get(kind, 0) + 1
                latest = max(latest, str(record.get("revision") or ""))
            conn.executemany(
                """
                INSERT OR REPLACE INTO entities (
                    title, name, name_norm, kind, summary, fields, url, updated_at, searchable
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            conn.executemany(
                "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
                [
                    ("source", self.spec.page_base),
                    ("collected_at", str(int(payload.get("collected_at") or time.time()))),
                    ("latest_revision", latest),
                    ("page_count", str(len(payload.get("pages") or {}))),
                    ("indexed_count", str(len(rows))),
                    ("kinds", json.dumps(counts)),
                ],
            )
        self._status = "ready"
        self._status_detail = ""
        return counts

    def refresh(self, *, force: bool = False, max_age: int = CACHE_TTL_SECONDS) -> dict:
        """Collect + index, honouring the cached dump unless forced or stale."""
        meta = self.metadata()
        if meta and not force:
            age = time.time() - int(meta.get("collected_at") or 0)
            if age < max_age and self.ready():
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
            counts = self.build(payload)
            marker = self.upstream_marker()
            if marker:
                self.set_meta("upstream_marker", marker)
            self._status = "ready"
            self._status_detail = ""
            return {"status": "ok", "counts": counts, **self.stats()}
        except Exception as exc:  # noqa: BLE001 - surface the failure to the refresh registry
            self._status = "error"
            self._status_detail = _clip(str(exc), 200)
            return {"status": "error", "error": str(exc)}

    def upstream_marker(self) -> str:
        """Cheap freshness probe: newest main-namespace revision timestamp."""
        try:
            return str(self.client.upstream_marker() or "")
        except Exception:  # noqa: BLE001 - a failed probe means "unknown"
            return ""

    def set_meta(self, key: str, value: str) -> None:
        conn = self._connect()
        with self._lock, conn:
            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, str(value)))

    def metadata(self) -> dict[str, str]:
        try:
            conn = self._connect()
            with self._lock:
                rows = conn.execute("SELECT key, value FROM meta").fetchall()
        except sqlite3.Error:
            return {}
        return {row["key"]: row["value"] for row in rows}

    def stats(self) -> dict:
        meta = self.metadata()
        try:
            kinds = json.loads(meta.get("kinds") or "{}")
        except json.JSONDecodeError:
            kinds = {}
        total = int(meta.get("indexed_count") or 0)
        return {
            "ready": bool(total),
            "entities": total,
            "kinds": kinds,
            "pages_seen": int(meta.get("page_count") or 0),
            "collected_at": int(meta.get("collected_at") or 0),
            "latest_revision": meta.get("latest_revision", ""),
            "upstream_marker": meta.get("upstream_marker", ""),
            "game_version": self.spec.label,
        }

    # ------------------------------------------------------------------ queries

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
                r["name_norm"] for r in conn.execute(f"SELECT name_norm FROM entities WHERE 1=1{scope} GROUP BY name_norm", params)
            ]
        best = difflib.get_close_matches(norm, candidates, n=1, cutoff=0.82)
        if not best:
            return None
        with self._lock:
            row = conn.execute(
                f"SELECT * FROM entities WHERE name_norm = ?{scope} {self._ORDER} LIMIT 1", [best[0], *params]
            ).fetchone()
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
        with self._lock:
            rows = conn.execute(
                f"""
                SELECT name, kind, summary FROM entities
                WHERE name_norm LIKE ? OR searchable LIKE ?
                {self._ORDER} LIMIT ?
                """,
                [like, like, limit * 4],
            ).fetchall()
        out: dict[str, list[tuple[str, str]]] = {}
        for row in rows:
            spec = self.kind_by_key.get(row["kind"])
            label = spec.plural if spec else str(row["kind"]).title()
            bucket = out.setdefault(label, [])
            if len(bucket) < limit:
                bucket.append((row["name"], _kind_blurb(row["summary"])))
        return {label: items for label, items in out.items() if items}

    def by_kind(self, kind: str, *, limit: int = 40) -> list[dict]:
        conn = self._connect()
        with self._lock:
            rows = conn.execute(f"SELECT * FROM entities WHERE kind = ? {self._ORDER} LIMIT ?", (kind, limit)).fetchall()
        return [self._hydrate(row) for row in rows]

    def random_entity(self, kind: str | None = None) -> dict | None:
        conn = self._connect()
        with self._lock:
            if kind:
                row = conn.execute("SELECT * FROM entities WHERE kind = ? ORDER BY RANDOM() LIMIT 1", (kind,)).fetchone()
            else:
                row = conn.execute("SELECT * FROM entities ORDER BY RANDOM() LIMIT 1").fetchone()
        return self._hydrate(row) if row else None

    def kind_counts(self) -> dict[str, int]:
        try:
            conn = self._connect()
            with self._lock:
                rows = conn.execute("SELECT kind, COUNT(*) AS n FROM entities GROUP BY kind ORDER BY n DESC").fetchall()
        except sqlite3.Error:
            return {}
        return {str(row["kind"]): int(row["n"]) for row in rows}


def _kind_blurb(summary: str | None) -> str:
    text = re.sub(r"\s+", " ", str(summary or "")).strip()
    if not text:
        return ""
    first = text.split(". ")[0].strip(" .")
    return first[:80] + ("…" if len(first) > 80 else "")


# ---------------------------------------------------------------------- rendering


def _field_label(key: str) -> str:
    return key.replace("_", " ").strip().title()


def _field_value(value: Any) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    if not text or text in {"-", "—", "N/A", "n/a", "TBA", "TBD", "Unknown", "None", "none"}:
        return ""
    if not re.search(r"[A-Za-z0-9]", text):
        return ""
    return _clip(text, 260)


def field_lines(fields: dict[str, str], *, limit: int = 12) -> list[str]:
    shown: list[str] = []
    for key, raw in fields.items():
        if key in _FIELD_DROP or key.startswith(("caption", "title")) or "image" in key:
            continue
        if key.startswith(_FIELD_DROP_PREFIXES):
            continue
        value = _field_value(raw)
        if value:
            shown.append(f"{_field_label(key)}: {value}")
        if len(shown) >= limit:
            break
    return shown


def format_entity(entity: dict, spec: GameSpec, limit: int = MAX_RESPONSE_CHARS) -> str:
    kind_spec = next((kind for kind in spec.kinds if kind.key == entity.get("kind")), None)
    label = kind_spec.label if kind_spec else str(entity.get("kind") or "entry").title()
    emoji = kind_spec.emoji if kind_spec else spec.emoji
    blocks: list[str] = []
    if entity.get("matched") == "fuzzy":
        blocks.append("-# 🔎 No exact match for that name — showing the closest entry.")
    blocks.append(cardfmt.heading(str(entity.get("name")), label, emoji=emoji))
    if entity.get("summary"):
        blocks.append(cardfmt.quote(cardfmt.clip(str(entity["summary"]), 320)))
    fields = entity.get("fields") or {}
    if isinstance(fields, str):
        try:
            fields = json.loads(fields)
        except json.JSONDecodeError:
            fields = {}
    shown = {label.strip().lower()}
    lines = [line for line in field_lines(fields) if line.partition(": ")[2].strip().lower() not in shown]
    if lines:
        blocks.append(cardfmt.section("Details", "\n".join(lines)))
    blocks.append(f"🔗 {entity.get('url', '')}")
    if spec.note:
        blocks.append(f"-# ℹ️ {spec.note}")
    return cardfmt.compose(blocks, spec.attribution, limit)


def format_search(results: dict[str, list[tuple[str, str]]], query: str, spec: GameSpec) -> str | None:
    if not results:
        return None
    blocks: list[str] = [cardfmt.heading(f'Results for "{query}"', f"{spec.label} catalog", emoji="🔎")]
    for label, matches in results.items():
        rows = cardfmt.bullets(
            [f"**{name}**" + (f" — {blurb}" if blurb else "") for name, blurb in matches],
            limit=6,
        )
        blocks.append(cardfmt.section(label, rows))
    blocks.append(f"-# Full record: `/{spec.key} <kind> <name>`.")
    return cardfmt.compose(blocks, spec.attribution, MAX_RESPONSE_CHARS)


def format_stats(info: dict, spec: GameSpec) -> str:
    blocks: list[str] = []
    if not info.get("ready"):
        blocks = [cardfmt.heading(spec.label, "not indexed yet", emoji=spec.emoji)]
        blocks.append("-# The wiki ingest runs automatically after start-up — try again in a minute.")
        return cardfmt.compose(blocks, spec.attribution, MAX_RESPONSE_CHARS)
    counts = info.get("kinds") or {}
    listing = cardfmt.chunked([f"{key} {int(value):,}" for key, value in sorted(counts.items(), key=lambda kv: -int(kv[1] or 0))], per_line=3)
    subtitle = f"{info.get('entities', 0):,} records from {info.get('pages_seen', 0):,} wiki pages"
    blocks.append(cardfmt.heading(spec.label, subtitle, emoji=spec.emoji))
    if listing:
        blocks.append(listing)
    details = [f"Indexed {_age_label(info.get('collected_at'))}"]
    if info.get("upstream_marker"):
        details.append(f"upstream `{info['upstream_marker']}`")
    blocks.append(" · ".join(details))
    if spec.note:
        blocks.append(f"-# ℹ️ {spec.note}")
    return cardfmt.compose(blocks, spec.attribution, MAX_RESPONSE_CHARS)


def format_info(spec: GameSpec, info: dict | None = None) -> str:
    counts = (info.get("kinds") or {}) if info and info.get("ready") else {}
    lines = []
    for kind in spec.kinds:
        label = kind.plural if kind.key not in counts else f"{kind.plural} ({int(counts.get(kind.key, 0)):,})"
        lines.append(f"`/{spec.key} {kind.key} <name>` — {label}")
    lines.append(f"`/{spec.key} search <text>` — search every catalog")
    lines.append(f"`/{spec.key} random` — a random record")
    lines.append(f"`/{spec.key} status` — index freshness")
    blocks = [cardfmt.heading(spec.label, "what you can look up", emoji=spec.emoji), cardfmt.bullets(lines, limit=16)]
    if spec.note:
        blocks.append(f"-# ℹ️ {spec.note}")
    return cardfmt.compose(blocks, spec.attribution, MAX_RESPONSE_CHARS)


def _age_label(collected_at: Any) -> str:
    try:
        seconds = int(time.time() - int(collected_at or 0))
    except (TypeError, ValueError):
        return "unknown"
    if seconds < 90:
        return f"{max(0, seconds)}s ago"
    if seconds < 5400:
        return f"{seconds // 60} min ago"
    if seconds < 172800:
        return f"{seconds // 3600} h ago"
    return f"{seconds // 86400} d ago"


@dataclass
class GameDatabaseSet:
    """All databases built from :data:`DATABASE_SPECS`, keyed by spec key."""

    databases: dict[str, WikiGameDatabase] = field(default_factory=dict)

    def get(self, key: str) -> WikiGameDatabase | None:
        return self.databases.get(key)


def build_databases(base_dir: str, *, client_factory: Any = None) -> GameDatabaseSet:
    """Create one :class:`WikiGameDatabase` per spec under ``base_dir``."""
    out = GameDatabaseSet()
    for spec in DATABASE_SPECS:
        client = client_factory(spec) if client_factory else None
        out.databases[spec.key] = WikiGameDatabase(
            spec,
            os.path.join(base_dir, f"{spec.key}.db"),
            cache_dir=os.path.join(base_dir, f"{spec.key}_raw"),
            client=client,
        )
    return out
