"""Local thumbnail cache for the wiki-backed game catalogs.

Wiki infoboxes name an image file (``| image = TESV Aegisbane Crop.png``). When
``GAME_DATA_THUMBS`` is on, a rebuild asks the wiki for a small rendition of that
file (``iiurlwidth``), downloads it once and keeps it under
``<storage>/thumbs/<game>/``. Slash commands then attach the local file — no
network at query time — while the record's source link still points at the
full-size article, so the bigger picture is one click away.

Pure stdlib so the sync is unit-testable with an injected client and downloader.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import time
import urllib.request
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from app.wikitext import HTTP_TIMEOUT_SECONDS, USER_AGENT, normalize_name

DEFAULT_WIDTH = 128
MIN_WIDTH = 48
MAX_WIDTH = 320
BATCH_FILES = 50
DEFAULT_WORKERS = 6
MAX_THUMB_BYTES = 512 * 1024
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".webp")
_EXT_RE = re.compile(r"\.(png|jpe?g|gif|webp)$", re.I)
_DISABLED = {"0", "false", "no", "off"}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS thumbs (
    title TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    file TEXT,
    width INTEGER,
    fetched_at INTEGER
);
"""


def _env(env: Mapping[str, str] | None) -> Mapping[str, str]:
    return os.environ if env is None else env


def thumbs_enabled(env: Mapping[str, str] | None = None) -> bool:
    """``GAME_DATA_THUMBS`` (default on) — set ``false`` to skip downloading thumbnails."""
    return str(_env(env).get("GAME_DATA_THUMBS", "true")).strip().lower() not in _DISABLED


def thumb_width(env: Mapping[str, str] | None = None) -> int:
    """``GAME_DATA_THUMB_WIDTH`` (default 128 px, clamped to 48–320)."""
    raw = str(_env(env).get("GAME_DATA_THUMB_WIDTH", DEFAULT_WIDTH)).strip()
    try:
        width = int(raw)
    except ValueError:
        return DEFAULT_WIDTH
    return max(MIN_WIDTH, min(MAX_WIDTH, width))


def image_file_name(fields: Mapping[str, Any]) -> str:
    """The first infobox value that names an image file, or ``""``."""
    for key, value in fields.items():
        if "image" not in str(key).lower():
            continue
        name = str(value or "").strip()
        if _EXT_RE.search(name):
            return name
    return ""


def file_key(name: str) -> str:
    """Normalised lookup key for a wiki image file (matches :meth:`MediaWikiClient.imageinfo`)."""
    return normalize_name(f"File:{name}")


def ensure_thumb_table(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA)


def register_thumb_sources(conn: sqlite3.Connection, sources: Mapping[str, str]) -> None:
    """Record which image each page names; resets the local copy when the image changes."""
    ensure_thumb_table(conn)
    existing = {str(row["title"]): str(row["source"]) for row in conn.execute("SELECT title, source FROM thumbs")}
    for title in existing:
        if title not in sources:
            conn.execute("DELETE FROM thumbs WHERE title = ?", (title,))
    rows = [(title, source, None, None, 0) for title, source in sources.items() if existing.get(title) != source]
    if rows:
        conn.executemany(
            "INSERT OR REPLACE INTO thumbs (title, source, file, width, fetched_at) VALUES (?, ?, ?, ?, ?)",
            rows,
        )


def sources_from_entities(conn: sqlite3.Connection) -> dict[str, str]:
    """Image sources read back from the stored record fields.

    Used to seed an index that was built before the thumbnail cache existed, so a
    backfill never needs a fresh wiki download.
    """
    out: dict[str, str] = {}
    try:
        rows = conn.execute("SELECT title, fields FROM entities").fetchall()
    except sqlite3.Error:
        return out
    for row in rows:
        try:
            fields = json.loads(row["fields"] or "{}")
        except (TypeError, json.JSONDecodeError):
            continue
        if not isinstance(fields, dict):
            continue
        name = image_file_name(fields)
        if name:
            out[str(row["title"])] = name
    return out


def pending_thumbs(conn: sqlite3.Connection) -> list[tuple[str, str]]:
    try:
        rows = conn.execute("SELECT title, source FROM thumbs WHERE file IS NULL ORDER BY title").fetchall()
    except sqlite3.Error:
        return []
    return [(str(row["title"]), str(row["source"])) for row in rows]


def cached_count(conn: sqlite3.Connection) -> int:
    try:
        row = conn.execute("SELECT COUNT(*) AS n FROM thumbs WHERE file IS NOT NULL AND file <> ''").fetchone()
    except sqlite3.Error:
        return 0
    return int(row["n"] or 0) if row else 0


def _extension(url: str) -> str:
    match = _EXT_RE.search(url.split("?", 1)[0])
    return ("." + match.group(1).lower().replace("jpeg", "jpg")) if match else ".png"


def _download(url: str, timeout: float = HTTP_TIMEOUT_SECONDS) -> bytes:
    """Fetch a thumbnail (capped at 512 KB). Returns ``b""`` for an empty/failed fetch."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:  # nosec B310
                data = response.read(MAX_THUMB_BYTES + 1)
            return data if data and len(data) <= MAX_THUMB_BYTES else b""
        except Exception:  # noqa: BLE001 - a failed image just stays pending
            time.sleep(1.0 * (attempt + 1))
    return b""


def _safe_name(source: str, width: int, ext: str) -> str:
    digest = hashlib.sha1(f"{source.lower()}|{width}".encode(), usedforsecurity=False).hexdigest()[:24]
    return digest + ext


def sync_thumbnails(
    db: Any,
    *,
    width: int | None = None,
    client: Any = None,
    downloader: Callable[[str], bytes] | None = None,
    workers: int = DEFAULT_WORKERS,
    env: Mapping[str, str] | None = None,
) -> dict:
    """Download every thumbnail still pending for ``db``.

    ``db`` is a :class:`app.wikigame.WikiGameDatabase` (it supplies ``_connect``,
    ``_lock``, ``client`` and ``thumbs_dir``). Never raises: a wiki or network
    failure leaves the remaining rows pending for the next rebuild.
    """
    if not thumbs_enabled(env):
        return {"status": "disabled", "stored": 0, "missing": 0, "cached": 0}
    width = width or thumb_width(env)
    client = client or db.client
    fetch = downloader or _download
    conn = db._connect()
    with db._lock:
        ensure_thumb_table(conn)
        if not conn.execute("SELECT COUNT(*) AS n FROM thumbs").fetchone()["n"]:
            register_thumb_sources(conn, sources_from_entities(conn))
        pending = pending_thumbs(conn)
        cached = cached_count(conn)
    if not pending:
        return {"status": "ok", "stored": 0, "missing": 0, "cached": cached}

    wanted = sorted({source for _, source in pending})
    info: dict[str, dict] = {}
    api_error = ""
    for start in range(0, len(wanted), BATCH_FILES):
        batch = wanted[start : start + BATCH_FILES]
        try:
            info.update(client.imageinfo(batch, width=width) or {})
        except Exception as exc:  # noqa: BLE001 - the rest stays pending for the next rebuild
            api_error = str(exc)[:160]
            break

    jobs: list[tuple[str, str, str, str]] = []
    unresolved: list[str] = []
    for title, source in pending:
        item = info.get(file_key(source)) or {}
        url = str(item.get("thumburl") or "")
        if url:
            jobs.append((title, source, url, _extension(url)))
        else:
            unresolved.append(title)
    if unresolved:
        # The wiki has no image for these rows: mark them checked so they are not retried
        # every rebuild. A changed infobox image resets the row in register_thumb_sources().
        with db._lock, conn:
            conn.executemany(
                "UPDATE thumbs SET file = '', width = ?, fetched_at = ? WHERE title = ?",
                [(width, int(time.time()), title) for title in unresolved],
            )
    if not jobs:
        return {"status": "ok", "stored": 0, "missing": len(unresolved), "cached": cached}

    thumbs_dir = str(db.thumbs_dir)
    os.makedirs(thumbs_dir, exist_ok=True)

    def _job(job: tuple[str, str, str, str]) -> tuple[str, str] | None:
        title, source, url, ext = job
        data = fetch(url)
        if not data:
            return None
        name = _safe_name(source, width, ext)
        try:
            with open(os.path.join(thumbs_dir, name), "wb") as handle:
                handle.write(data)
        except OSError:
            return None
        return title, name

    stored: list[tuple[str, str]] = []
    pool_error = ""
    try:
        with ThreadPoolExecutor(max_workers=max(1, int(workers))) as pool:
            stored = [result for result in pool.map(_job, jobs) if result]
    except Exception as exc:  # noqa: BLE001 - keep whatever landed
        pool_error = str(exc)[:160]

    if stored:
        now = int(time.time())
        with db._lock, conn:
            conn.executemany(
                "UPDATE thumbs SET file = ?, width = ?, fetched_at = ? WHERE title = ?",
                [(name, width, now, title) for title, name in stored],
            )
    result: dict[str, Any] = {
        "status": "ok",
        "stored": len(stored),
        "missing": len(pending) - len(stored),
        "cached": cached + len(stored),
    }
    if api_error or pool_error:
        result["error"] = api_error or pool_error
    return result


def thumb_path(db: Any, title: str) -> str | None:
    """Absolute path of the cached thumbnail for a page title, or ``None``."""
    if not title:
        return None
    try:
        conn = db._connect()
        with db._lock:
            row = conn.execute("SELECT file FROM thumbs WHERE title = ?", (str(title),)).fetchone()
    except sqlite3.Error:
        return None
    if not row or not row["file"]:
        return None
    path = os.path.join(str(db.thumbs_dir), str(row["file"]))
    return path if os.path.exists(path) else None
