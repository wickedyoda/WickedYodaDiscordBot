# Game Data

Last Updated: 2026-12-29

Nine game datasets back the `/<game>` slash commands: **Palworld**, **Once Human**, **Rainbow 6 Siege**,
**Grand Theft Auto V**, **The Elder Scrolls V: Skyrim**, **ARK: Survival Evolved**, **ARK: Survival Ascended**,
**R.E.P.O.** and **Sid Meier's Civilization VI**.

Every dataset is fetched at runtime from the game's community source, cached as a raw dump plus a SQLite
index under `DATA_DIR`, and read locally at command time — no query touches the network, and no game data is
committed to this repository or baked into the Docker image.

## Datasets and sources

| Command | Source (runtime fetch) | Licence | Kinds |
| --- | --- | --- | --- |
| `/palworld` | [PalSphere](https://palsphere.app) data dumps | Non-commercial, attribution | pal, item, skill, breed |
| `/oncehuman` | [Once Human Wiki](https://once-human.fandom.com) (`api.php`) | [CC BY-SA](https://www.fandom.com/licensing) | deviation, weapon, armor, item, npc, location |
| `/r6s` | [Rainbow Six Wiki](https://rainbowsix.fandom.com) (`api.php`) | [CC BY-SA](https://www.fandom.com/licensing) | operator, weapon, gadget, map |
| `/gtav` | [GTA Wiki](https://gta.fandom.com) (`api.php`) | [CC BY-SA](https://www.fandom.com/licensing) | vehicle, weapon, character, location, mission |
| `/skyrim` | [Elder Scrolls Wiki](https://elderscrolls.fandom.com) (`api.php`) | [CC BY-SA](https://www.fandom.com/licensing) | weapon, armor, item, spell, quest, location, character |
| `/arkse` | [ARK Wiki](https://ark.fandom.com) (`api.php`) | [CC BY-NC-SA](https://www.fandom.com/licensing) | creature, weapon, armor, structure, consumable, resource, item |
| `/arksa` | shares the [ARK Wiki](https://ark.fandom.com) catalog with `/arkse` | [CC BY-NC-SA](https://www.fandom.com/licensing) | same as `/arkse` |
| `/repo` | [R.E.P.O. Wiki](https://repogame.fandom.com) (`api.php`) | [CC BY-SA](https://www.fandom.com/licensing) | enemy, location, valuable, item |
| `/civ6` | [Civilization Wiki](https://civilization.fandom.com) (`api.php`) | [CC BY-SA](https://www.fandom.com/licensing) | leader, civilization, unit, building, wonder, district, technology, civic, government, resource |

### Credits and sources

Every dataset is third-party community work, credited in every bot reply, in the README and here:

- **Palworld** — data from **[PalSphere](https://palsphere.app)** (unofficial fan database, extracted from
  the game's client tables), licensed for personal, educational and non-commercial use **with attribution**.
  Palworld and all its names are © [Pocketpair, Inc.](https://www.pocketpair.jp/) This bot is not affiliated
  with Pocketpair.
- **Once Human** — **[Once Human Wiki](https://once-human.fandom.com)** on Fandom, text licensed
  [CC BY-SA](https://www.fandom.com/licensing). Once Human is © Starry Studio / NetEase Games. Unofficial fan
  integration; the wiki's `api.php` is the only endpoint used.
- **Rainbow 6 Siege** — **[Rainbow Six Wiki](https://rainbowsix.fandom.com)**, CC BY-SA. Tom Clancy's
  Rainbow Six Siege is © Ubisoft Entertainment.
- **Grand Theft Auto V** — **[GTA Wiki](https://gta.fandom.com)**, CC BY-SA. Grand Theft Auto V is © Rockstar
  Games.
- **Skyrim** — **[Elder Scrolls Wiki](https://elderscrolls.fandom.com)**, CC BY-SA. The Elder Scrolls V:
  Skyrim is © Bethesda Softworks / ZeniMax.
- **ARK: Survival Evolved / Survival Ascended** — **[ARK Wiki](https://ark.fandom.com)**, CC BY-NC-SA.
  ARK is © Studio Wildcard.
- **R.E.P.O.** — **[R.E.P.O. Wiki](https://repogame.fandom.com)**, CC BY-SA. R.E.P.O. is © semiwork.
- **Civilization VI** — **[Civilization Wiki](https://civilization.fandom.com)**, CC BY-SA. Sid Meier's
  Civilization VI is © Firaxis Games / 2K.

Attribution rules for contributors:

- Every bot reply for a game ends with its attribution line and a link to the record's source page — keep it
  when editing formatters (`ATTRIBUTION` in `app/palworld.py` / `app/oncehuman.py`, `attribution=` in each
  `app/wikigame.py` `GameSpec`).
- Wikitext extracts stay short (a summary quote plus infobox facts); the raw wiki text is cached at runtime
  under `DATA_DIR`, never committed to the repository or baked into the image.
- Plain text, screenshots or tables copied from these sites in docs must carry the same credit line.

Every response ends with the attribution line and the source page link for the record. Wiki content is read
through each site's MediaWiki API (`api.php` only); the game's HTML pages are never scraped.

## How a lookup is answered

1. Exact name match, then prefix, then substring, then a fuzzy match (`difflib` close-match, cutoff 0.82).
2. Fuzzy hits are labelled in the reply ("No exact match — showing the closest entry").
3. A query with no hit in the requested kind falls back to the other kinds and says which kind it found.
4. Autocomplete offers up to 25 deduplicated names and is empty while an index is still building.
5. Wiki records store the article title as the canonical name and the infobox `name` as an alias ("Also
   listed as"), so both spellings match.

Per game the command group is one lookup per kind plus `search`, `random`, `info`, `status` and `sync`.
`/oncehuman` uses its own document parser (infobox field map, tags, coordinates); the seven wiki catalogs
use the generic `app/wikigame.py` engine.

## Response format

Every game response is rendered as a card (`app/cardfmt.py`):

- `## <emoji> Name` heading with a subtitle line of key facts (version, rarity, size, kind).
- `**Section**` labels, blank line between sections; short value lists are packed three per line so Discord's
  soft wrap cannot split a label from its value.
- Skills, Pals, recipe uses and search hits render as bullets (8–12 max, then "…and N more").
- Descriptions render as a blockquote.
- Footer is dim subtext (`-# Data: [Wiki](<https://…>)`); the URL sits in angle brackets so Discord does not
  attach a link-preview card. `cardfmt.compose()` reserves footer space so attribution is never truncated.

## Refresh control

One controller (`app/gamedata.py`) manages all nine datasets. Three modes work everywhere:

| Mode | What it does |
| --- | --- |
| `check` | Cheap upstream probe, never rebuilds |
| `auto` | Probe, rebuild only if upstream changed, the index aged out, the monthly rebuild is due, or the index is missing |
| `full` | Re-download everything and rebuild now |

Probes never download the dataset:

- **Palworld** — `ETag` / `Last-Modified` of the dataset endpoint (`HEAD`, falling back to a ranged `GET`).
- **Every wiki-backed game** — the newest main-namespace revision timestamp from `recentchanges`.

The marker stored alongside the index is the marker of the data actually indexed; a probe result is kept in
memory only, so a change that was detected but not applied is still detected on the next check. A failed probe
reports *unknown*, never *changed*. A failed rebuild leaves the previous index serving commands, and an
unreachable wiki falls back to the last good cached dump.

### Automatic schedules

- A background loop builds missing indexes at start-up and then runs `auto` for every dataset every
  `GAME_DATA_CHECK_MINUTES` (default 60).
- An index older than `GAME_DATA_MAX_AGE_DAYS` (default 7) is rebuilt even when the probe looks unchanged.
- **Monthly rebuild:** on the 1st of each month (local calendar, default `America/Chicago`) every dataset is
  rebuilt in full, even when unchanged. The period is stored per game in `gamedata_state.json` under
  `DATA_DIR`, so restarts cannot trigger it twice and a missed 1st is caught up on the next check. Set
  `GAME_DATA_MONTHLY_REBUILD=false` to disable it, `GAME_DATA_TIMEZONE` to change the calendar.

## Thumbnails

Wiki records name an image file in their infobox. When `GAME_DATA_THUMBS` is on (the default) a rebuild
asks the wiki for a small rendition (`iiurlwidth=GAME_DATA_THUMB_WIDTH`, default 128 px), downloads it once
and stores it under `<DATA_DIR>/storage/thumbs/<game>/` — 6,663 records / 6,182 files / about 50 MB across the
six catalogs that have images (Skyrim 3,317, ARK 1,961, GTA V 1,160, R6S 206, R.E.P.O. 17, Civ VI 2). Each lookup and `/<game> random` then attaches the cached file to the reply — no
network at query time — and the record's source link still opens the full-size image on the wiki.

- The `thumbs` table in each index maps page title → source file → local file; a rebuild only downloads
  files that are still pending, so an unchanged catalog costs nothing.
- When the wiki's infobox image changes, the row resets and the next rebuild fetches the new picture.
- Images the wiki no longer hosts are marked checked instead of being retried every rebuild (136 across
  ARK, Skyrim and R6S at the last sync).
- Palworld and Once Human have no record images in their indexes, so nothing is cached for them.
- `GAME_DATA_THUMBS=false` disables the cache (and the disk cost) entirely; `GAME_DATA_THUMB_WIDTH` changes
  the rendition size (48-320 px).
- To backfill thumbnails for an existing index without re-downloading the wiki dumps:
  `docker exec <container> python scripts/sync_thumbs.py [game ...]` (only pending rows are fetched).

## Commands

- `/<game> sync mode:<auto|check|full>` (moderator) — refresh one game; `/palworld sync` and
  `/oncehuman sync` work the same way.
- `/gamedata status` — one compact block per dataset: top kinds, total, age, stale/due flags, last outcome.
- `/gamedata refresh game:<game> mode:<auto|check|full>` (moderator) — the `game` choice list is built from
  the registry, so every registered dataset is selectable.

## Web admin

- **Game Data** (`/admin/gamedata`) — one card per dataset with badges, counts, index age, last action,
  upstream marker, recent refresh events, and `Check upstream` / `Auto refresh` / `Full rebuild` buttons.
- **Per-game control panel** (`/admin/gamedata/<game>`) — the same card plus a **Records by kind** table with
  the slash command for each kind, the monthly rebuild state and its own rebuild buttons.
- Rebuilds are queued on the bot loop (the request returns immediately; check upstream runs inline) and every
  action is written to the admin action history.

## Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `GAME_DATA_AUTO_REFRESH` | `true` | `false` disables scheduled rebuilds (a missing index still builds once) |
| `GAME_DATA_CHECK_MINUTES` | `60` | How often the loop probes upstream |
| `GAME_DATA_MAX_AGE_DAYS` | `7` | Rebuild once an index is older than this |
| `GAME_DATA_MONTHLY_REBUILD` | `true` | Full rebuild on the 1st of every month |
| `GAME_DATA_TIMEZONE` | `America/Chicago` | Calendar timezone for the monthly rebuild |
| `GAME_DATA_THUMBS` | `true` | Cache record thumbnails locally during a rebuild |
| `GAME_DATA_THUMB_WIDTH` | `128` | Thumbnail width in pixels (48-320) |
| `PALWORLD_DATA_URL_TEMPLATE` | PalSphere mirrors | Override the Palworld dataset URL template (`{dataset}` placeholder) |

## Adding another game

1. Add a `GameSpec` in `app/wikigame.py` — `api_url`, `page_base`, `attribution`, and `KindSpec`s
   (categories and/or `links_from` + `require_categories`, plus the infobox template names the wiki uses).
2. Append the spec to the `GAME_SPECS` tuple and to `DATABASE_SPECS` (or `SHARED_SPECS` if it shares another
   game's catalog).
3. Regenerate the `_WIKI_GAME_COMMAND_PERMISSIONS` block in `core/bot_constants.py` (it mirrors `GAME_SPECS`).
4. The command group, autocomplete, `/gamedata` entry, web panel and monthly rebuild are wired automatically
   by `register_wiki_game_commands()` and the registry loop.

**Discord command slots:** each game is a top-level command and Discord allows 100; 98 are in use. The next
game needs a merged group or an umbrella `/game` command rather than a new top-level group.

## Operations and troubleshooting

- First start-up builds missing indexes sequentially in the loop and logs
  `Game data <game> (index missing): auto -> ok`. Skyrim is the slowest (~5 min, ~6,000 pages); the others
  take seconds to a minute.
- While an index builds, lookups answer "The <game> database is still building". `/gamedata status` or the web
  page shows readiness.
- Raw dumps live in `DATA_DIR/storage/<game>_raw/wiki-dump.json`; the index is `DATA_DIR/storage/<game>.db`;
  cached thumbnails are in `DATA_DIR/storage/thumbs/<game>/`.
  Deleting an index triggers a rebuild on the next loop pass (the cached dump is used if still valid).
- Check the upstream marker shown in `/gamedata status` against the source wiki if a game update looks missed;
  `Full rebuild` forces a fresh download regardless.
