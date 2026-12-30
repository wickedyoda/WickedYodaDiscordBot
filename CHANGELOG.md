# Changelog

## Unreleased

- Docker: base image bumped to Python 3.15 (`python:3.15-slim`, Debian 13), and the Dockerfile no longer
  hard-codes `python3.12` paths (pip vendor scrub uses a glob / `sysconfig`, runtime copies `/usr/local/lib`),
  so future base bumps don't break the build. CI `verify` now runs on 3.15 to match the image; the full suite
  (329 tests) passes on 3.15.3 with discord.py 2.7.1.

- Local thumbnail cache for the wiki game catalogs: a rebuild now downloads a 128 px rendition of each
  record's infobox image into `DATA_DIR/storage/thumbs/<game>/`, and `/<game> <kind>` plus `/<game> random`
  attach the cached file to the reply (source link still opens the full-size wiki image). Incremental —
  only pending images are fetched, and a changed infobox image resets its row. Knobs: `GAME_DATA_THUMBS`
  (default on) and `GAME_DATA_THUMB_WIDTH` (default 128, 48-320). New `app/thumbs.py`,
  `MediaWikiClient.imageinfo()`, `scripts/sync_thumbs.py` backfill CLI, 9 tests.

- Docs: added the wiki's **Game Data** page (`wiki/Game-Data.md`) covering all nine datasets, their sources
  and licences, the lookup/response rules, refresh modes, monthly rebuild, `/admin/gamedata` panels, env
  vars and how to add a game; linked it from Home, the sidebar and the Web Admin page; added explicit
  source links and rightsholder credits for PalSphere, the Once Human, Rainbow Six, GTA, Elder Scrolls, ARK,
  R.E.P.O. and Civilization wikis in the README and Command Reference.

- Code cleanup for the game-data stack: the O(n²) title mapping in the wiki ingest (≈90 s for a
  Skyrim-sized catalog) is now an O(n) dict lookup; the SQLite connection/meta/suggestion plumbing shared
  by Once Human and the seven wiki catalogs lives once in `app/wikiindex.py`; duplicated autocomplete,
  "index still building" and web-admin game-card helpers were folded into one function each; removed the
  dead `_footer` helper and the unused `build_databases(client_factory=…)` seam.

- Reworked every game-data response into a scannable Discord card (`app/cardfmt.py`): an `##` heading
  with the name, a subtitle line of key facts, bold section labels separated by blank lines, short
  value lists packed three to a line, skills and item lists as bullets, quotes for descriptions, and a
  dim `-#` footer. Attribute links are wrapped in `<…>` so Discord no longer renders a link-preview card
  under the message. The footer can no longer be truncated when a record is long.

- Added seven wiki-backed game catalogs with their own slash-command groups and autocomplete:
  `/r6s` (operators, weapons, gadgets, maps), `/gtav` (vehicles, weapons, characters, locations,
  missions), `/skyrim` (weapons, armor, items, spells, quests, locations, characters), `/arkse` and
  `/arksa` (creatures, weapons, armor, structures, consumables, resources, items), `/repo` (enemies,
  locations, valuables, items) and `/civ6` (leaders, civilizations, units, buildings, wonders,
  districts, technologies, civics, governments, resources). Each group also has `search`, `random`,
  `info`, `status` and `sync`; every response links the wiki page and carries the CC BY-SA /
  CC BY-NC-SA attribution.
- Added a shared wiki ingest engine (`app/wikigame.py` + `app/wikitext.py`) that reads each game's
  MediaWiki categories and infobox templates (`Infobox/Operator`, `SkyrimWeapons`, `Leader (Civ6)`,
  `infobox creature`, …), caches the raw wikitext dump under `DATA_DIR` and indexes it into SQLite.
- Game data refresh now covers all nine datasets: a **per-game control panel** at
  `/admin/gamedata/<game>` (record counts per kind, upstream marker, monthly state, recent events and
  `Check upstream` / `Auto refresh` / `Full rebuild` buttons for that game), a compact `/gamedata status`
  for the growing list, and a dynamic `/gamedata refresh game:` choice list.
- Added the **automatic monthly rebuild**: on the 1st of every month (local calendar, default
  America/Chicago) each dataset is fully rebuilt whether or not the probe saw a change, tracked per
  game in `gamedata_state.json` so restarts cannot trigger it twice; `GAME_DATA_MONTHLY_REBUILD` and
  `GAME_DATA_TIMEZONE` control it.
- ARK: Survival Ascended shares the ARK Wiki catalog with ARK: Survival Evolved (the wiki documents
  both games together); `/arksa` is registered as a shared-catalog entry so rebuilds and refresh
  events are driven by the one ARK index rather than duplicated.
- Fixed the Once Human attribution: the developer is **Starry Studio** (a NetEase studio), not
  "Starline Studio".
- Fixed `/gamedata refresh` raising a `NameError` in its success log line.

- Added the Once Human database commands `/oncehuman deviation`, `weapon`, `armor`, `item`, `npc`,
  `location`, `search`, `random`, `info`, `status` and `sync`, indexed from the community wiki's
  infobox templates with autocomplete, fuzzy lookup and CC BY-SA attribution.
- Added a shared game-data refresh controller: cheap upstream probes (dataset ETag for Palworld,
  newest wiki revision for Once Human), `auto` / `check` / `full` modes on `/palworld sync`,
  `/oncehuman sync` and the new `/gamedata status` / `/gamedata refresh` commands, a **Game Data**
  page in the web admin, and `GAME_DATA_AUTO_REFRESH` / `GAME_DATA_CHECK_MINUTES` /
  `GAME_DATA_MAX_AGE_DAYS` environment controls.
- Added `fuzz/fuzz_oncehuman.py` and wired it into the fuzz workflow.
- `/gamedata status` and the web Game Data page show the stored upstream marker per game, and indexes
  created before the marker existed backfill it on the next refresh.
- Added the Palworld database commands `/palworld pal`, `item`, `skill`, `breed`, `search`,
  `random`, `info`, `status` and `sync`. Data is fetched from PalSphere on start-up, cached as SQLite in
  `DATA_DIR`, refreshed automatically, and fuzzy-matched with slash-command autocomplete.
- Added persistent `/reminder add`, `/reminder list`, and `/reminder cancel` commands with relative delays, optional channel/DM delivery, daily/weekly repetition, SQLite persistence, restart-safe scheduling, and per-user limits.

## moderation-webgui-2026-12-24

### Added
- Web admin moderation console now covers the new moderation features:
  - **Temporary bans**: create form (`/admin/moderation/tempban`), active temp
    ban table from `mod_temp_bans`, and a **Lift** button
    (`/admin/moderation/tempban/lift`).
  - **Voice moderation** form (`/admin/moderation/voice`): disconnect,
    server-mute/unmute, server-deafen/undeafen.
  - **Moderator activity** table (last 30 days) and **Recent cases** table with
    links to the full cases page and CSV export.
  - **Bans** table (current Discord bans, up to 50) for the selected guild.
- `core/web_moderation.py`: `run_web_tempban_member`, `run_web_lift_tempban`,
  `run_web_voice_action`, `run_web_list_bans`; `configure_web_moderation` takes
  the moderation store.

## moderation-round-2-2026-12-24

### Added
- `/tempban` — temporary bans (`30m`, `12h`, `7d`, `2w`, up to 365 days) with a
  persisted expiry and a sweeper that unbans automatically and logs an `unban`
  case. Manual `/ban` replaces an active temp ban; `/unban` cancels it.
- `/banlist` — lists banned users with reasons; active temp bans show their expiry.
- `/voicekick`, `/voicemute`, `/voiceunmute`, `/voicedeafen`, `/voiceundeafen` —
  voice moderation, each recording a moderation case.
- `/modstats` — moderator activity over the last N days, grouped by moderator and action.
- `/userinfo` — moderation snapshot of a member: account age, join date, roles,
  warnings, staff notes and recent cases.

### Changed
- `/purge` now accepts optional filters: `member`, `contains`, `bots_only`. Without
  filters it behaves exactly as before.

### Schema
- New table `mod_temp_bans` (guild, user, reason, moderator, case, expires_at, status, resolution).
- `CASE_ACTIONS` extended with `tempban` and the voice actions.

## units-2026-12-08

### Added
- Unit conversion in every translation surface: `/translate`, the *Translate to
  English* context menu, flag reactions and channel auto-translation append a
  `📐` line such as `72°F ≈ 22.2°C · 25 mph ≈ 40.2 km/h` when the original text
  contains measurements.
- `/convert` command for standalone conversions (`72 F to C`, `10 miles`,
  `180 cm`, `5'11"`), covering temperature, length, mass, volume, speed and area.
- `app/units.py`, a pure conversion engine with a conservative scanner: units
  must be adjacent to their number and whole words, results are sanity-checked
  (no negative kelvin), and heights convert both ways (`5'11"` ⇄ `180 cm`).

## reaction-roles-2026-12-08

### Added
- Reaction roles: members self-assign roles by reacting. The bot grants the mapped role on reaction add and revokes it on reaction remove.
- `/admin/reaction-roles` now manages mappings: post a new role menu (embed, reactions and mappings in one action), attach a role to an existing message, pause/activate and delete mappings.
- Discord-side validation before a mapping is saved — role must exist, sit below the bot's highest role, not be `@everyone` and not be integration-managed; the message must exist in the chosen channel.
- Mappings are removed automatically when the source message is deleted.
- `wiki/Reaction-Roles.md`.

### Fixed
- The reaction-roles page was a placeholder: both web callbacks returned "not configured" and the bot had no reaction-role handling at all.
- `ReactionRolesWebCallbacks` passed `guild_id=` to `record_action_safe`, which expects `guild=`; the first save would have raised `TypeError`.
- A legacy stub route shadowed `/admin/reaction-roles`, so the real page could never render.

## dnd-debug-logs-2026-07-30

### Added
- Edition-aware autocomplete for `/dnd roll` and `/dnd sheet`.
- Per-splat character sheet templates in `dnd/character_builder.py`.
- Full character sheet builder: `/dnd character create|show|edit|list|delete` with SQLite persistence via `dnd/characters.py`.
- Edition-aware dice rerouting for V5/W5/Hunter via `dnd/roll_router.py`.
- `/dnd group create|add|remove|list` with backend schema/service.
- `/dnd reproxy create|list` with tracking backend.
- Wikipedia reference `https://share.google/aEG5ltpsiHwTaw2Zc` surfaced in `/dnd info edition`.
- Resilient Wikipedia 3-level extraction with fallback metadata in `dnd/wiki_reference.py`.
- Debug logging across all `/dnd` commands for release-note evidence.
- Tagged release `dnd-debug-logs-2026-07-30`.

### Changed
- `/dnd roll` validates `system` against edition and executes through shared router.
- `/dnd sheet` validates splats/species against edition and routes 5e-style sheet rolls.
- `/dnd server setup` now records edition defaults in chronicle state.
- `/dnd` command group description updated to multi-edition wording.

### Fixed
- Duplicate decoration issue in `/dnd group` implementation.
- Missing debug coverage for `/dnd info`, `/dnd character`, and `/dnd server` reject paths.
