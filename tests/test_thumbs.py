"""Thumbnail cache for the wiki game catalogs."""

from __future__ import annotations

import json
import time

from app import thumbs
from app.wikigame import GameSpec, KindSpec, WikiGameDatabase
from app.wikitext import MediaWikiClient

PAGE = """{{Infobox/Hero
|image  = Nyx portrait.png
|role   = Support
|health = 175
}}
Nyx is a support hero who keeps the team alive through the longest fights on the roster.
"""

PAYLOAD = {
    "spec_format": "demo",
    "collected_at": int(time.time()),
    "source": "https://example.invalid",
    "page_count": 1,
    "kinds": {"hero": ["Nyx"]},
    "pages": {
        "Nyx": {
            "wikitext": PAGE,
            "revision": "2026-12-01T00:00:00Z",
        }
    },
}


def _spec() -> GameSpec:
    return GameSpec(
        key="demo",
        label="Demo Game",
        emoji="🧪",
        api_url="https://example.invalid/api.php",
        page_base="https://example.invalid/wiki/",
        attribution="Data: [Demo Wiki](https://example.invalid), CC BY-SA",
        kinds=(KindSpec("hero", "Hero", "Heroes", "🦸", categories=("Heroes",), templates=("infobox/hero",)),),
    )


def _db(tmp_path) -> WikiGameDatabase:
    return WikiGameDatabase(_spec(), str(tmp_path / "demo.db"), cache_dir=str(tmp_path / "raw"))


class _Client:
    """Stands in for MediaWikiClient.imageinfo."""

    def __init__(self, known: set[str] | None = None) -> None:
        self.known = known if known is not None else {"Nyx portrait.png"}
        self.calls: list[tuple[list[str], int]] = []

    def imageinfo(self, names: list[str], *, width: int = 128) -> dict[str, dict]:
        self.calls.append((list(names), width))
        return {
            thumbs.file_key(name): {
                "url": "https://img.invalid/full/" + name.replace(" ", "_"),
                "thumburl": f"https://img.invalid/thumb/{name.replace(' ', '_')}?w={width}",
                "width": width,
                "size": 100_000,
            }
            for name in names
            if name in self.known
        }


def test_image_file_name_requires_an_image_extension() -> None:
    assert thumbs.image_file_name({"image": "Nyx portrait.png"}) == "Nyx portrait.png"
    assert thumbs.image_file_name({"front image": "Car front.jpg", "image": "x.gif"}) == "Car front.jpg"
    assert thumbs.image_file_name({"image label": "VI", "role": "Support"}) == ""
    assert thumbs.image_file_name({}) == ""


def test_env_switches_and_width_clamp() -> None:
    assert thumbs.thumbs_enabled({}) is True
    assert thumbs.thumbs_enabled({"GAME_DATA_THUMBS": "false"}) is False
    assert thumbs.thumbs_enabled({"GAME_DATA_THUMBS": "0"}) is False
    assert thumbs.thumb_width({}) == thumbs.DEFAULT_WIDTH
    assert thumbs.thumb_width({"GAME_DATA_THUMB_WIDTH": "96"}) == 96
    assert thumbs.thumb_width({"GAME_DATA_THUMB_WIDTH": "9999"}) == thumbs.MAX_WIDTH
    assert thumbs.thumb_width({"GAME_DATA_THUMB_WIDTH": "1"}) == thumbs.MIN_WIDTH
    assert thumbs.thumb_width({"GAME_DATA_THUMB_WIDTH": "wide"}) == thumbs.DEFAULT_WIDTH


def test_build_registers_pending_thumbnail_sources(tmp_path) -> None:
    db = _db(tmp_path)
    db.build(PAYLOAD)
    conn = db._connect()
    pending = thumbs.pending_thumbs(conn)
    assert pending == [("Nyx", "Nyx portrait.png")]
    assert thumbs.cached_count(conn) == 0
    assert db.thumb_path({"title": "Nyx"}) is None


def test_sync_downloads_once_and_then_serves_from_disk(tmp_path) -> None:
    db = _db(tmp_path)
    db.build(PAYLOAD)
    client = _Client()
    fetched: list[str] = []

    def downloader(url: str) -> bytes:
        fetched.append(url)
        return b"\x89PNG-fake-thumb"

    result = thumbs.sync_thumbnails(db, width=96, client=client, downloader=downloader)
    assert result["status"] == "ok"
    assert result["stored"] == 1 and result["missing"] == 0 and result["cached"] == 1
    assert client.calls == [(["Nyx portrait.png"], 96)]
    assert len(fetched) == 1 and "w=96" in fetched[0]

    path = db.thumb_path({"title": "Nyx"})
    assert path and path.endswith(".png")
    with open(path, "rb") as handle:
        assert handle.read() == b"\x89PNG-fake-thumb"

    # a second pass has nothing pending: no API call, no download
    again = thumbs.sync_thumbnails(db, width=96, client=client, downloader=downloader)
    assert again == {"status": "ok", "stored": 0, "missing": 0, "cached": 1}
    assert len(client.calls) == 1 and len(fetched) == 1
    assert db.stats()["thumbs_cached"] == 1


def test_changed_image_resets_the_cached_copy(tmp_path) -> None:
    db = _db(tmp_path)
    db.build(PAYLOAD)
    thumbs.sync_thumbnails(db, client=_Client(), downloader=lambda url: b"img")
    assert db.thumb_path({"title": "Nyx"})

    payload = json.loads(json.dumps(PAYLOAD))
    payload["pages"]["Nyx"]["wikitext"] = PAGE.replace("Nyx portrait.png", "Nyx new art.png")
    db.build(payload)
    assert thumbs.pending_thumbs(db._connect()) == [("Nyx", "Nyx new art.png")]
    assert db.thumb_path({"title": "Nyx"}) is None
    result = thumbs.sync_thumbnails(db, client=_Client({"Nyx new art.png"}), downloader=lambda url: b"img2")
    assert result["stored"] == 1


def test_disabled_or_failed_sync_is_harmless(tmp_path) -> None:
    db = _db(tmp_path)
    db.build(PAYLOAD)

    off = thumbs.sync_thumbnails(db, env={"GAME_DATA_THUMBS": "false"}, client=_Client())
    assert off == {"status": "disabled", "stored": 0, "missing": 0, "cached": 0}
    assert thumbs.pending_thumbs(db._connect())

    nothing = thumbs.sync_thumbnails(db, client=_Client(), downloader=lambda url: b"")
    assert nothing["stored"] == 0
    assert db.thumb_path({"title": "Nyx"}) is None
    assert thumbs.pending_thumbs(db._connect()) == [("Nyx", "Nyx portrait.png")]  # failed download: retried later

    unknown = thumbs.sync_thumbnails(db, client=_Client(set()), downloader=lambda url: b"img")
    assert unknown["status"] == "ok" and unknown["stored"] == 0 and unknown["missing"] == 1
    assert thumbs.pending_thumbs(db._connect()) == []  # marked checked, not retried
    assert db.thumb_path({"title": "Nyx"}) is None


def test_refresh_syncs_thumbnails_for_a_new_build(tmp_path) -> None:
    db = _db(tmp_path)
    db.collect = lambda force=False: PAYLOAD  # type: ignore[method-assign]
    db.client = _Client()
    original = thumbs._download
    thumbs._download = lambda url, timeout=0: b"thumb-bytes"
    try:
        result = db.refresh(force=True)
    finally:
        thumbs._download = original
    assert result["status"] == "ok"
    assert result["thumbnails"]["stored"] == 1
    assert db.thumb_path({"title": "Nyx"}) is not None


def test_mediawiki_client_imageinfo_parses_the_response() -> None:
    seen: list[dict] = []

    def fetcher(params: dict) -> dict:
        seen.append(params)
        return {
            "query": {
                "pages": {
                    "1": {
                        "title": "File:Nyx portrait.png",
                        "imageinfo": [
                            {
                                "url": "https://img.invalid/full.png",
                                "thumburl": "https://img.invalid/thumb.png",
                                "thumbwidth": 128,
                                "size": 50000,
                            }
                        ],
                    },
                    "-1": {"title": "File:Missing.png", "missing": ""},
                }
            }
        }

    client = MediaWikiClient("https://example.invalid/api.php", fetcher=fetcher)
    info = client.imageinfo(["Nyx portrait.png", "Missing.png"], width=128)
    assert seen[0]["prop"] == "imageinfo"
    assert seen[0]["iiurlwidth"] == "128"
    assert set(info) == {thumbs.file_key("Nyx portrait.png")}
    assert info[thumbs.file_key("Nyx portrait.png")]["thumburl"] == "https://img.invalid/thumb.png"
    assert info[thumbs.file_key("Nyx portrait.png")]["width"] == 128
    assert client.imageinfo([]) == {}


def test_bot_attaches_the_thumbnail_only_when_it_is_cached(tmp_path) -> None:
    import bot

    db = _db(tmp_path)
    db.build(PAYLOAD)
    entity = db.find("Nyx", ("hero",))
    assert entity is not None
    assert bot.wiki_thumb_file(db, entity) is None

    thumbs.sync_thumbnails(db, client=_Client(), downloader=lambda url: b"img")
    attachment = bot.wiki_thumb_file(db, entity)
    assert attachment is not None
    assert attachment.filename == "thumb.png"


def test_sync_backfills_an_index_built_before_the_cache_existed(tmp_path) -> None:
    db = _db(tmp_path)
    db.build(PAYLOAD)
    # Emulate a pre-feature index: entities present, thumbnails table gone.
    conn = db._connect()
    with conn:
        conn.execute("DROP TABLE thumbs")

    pending = thumbs.sync_thumbnails(db, client=_Client(), downloader=lambda url: b"img")
    assert pending["stored"] == 1 and pending["cached"] == 1
    assert db.thumb_path({"title": "Nyx"}) is not None
