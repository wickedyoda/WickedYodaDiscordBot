# Command Reference

Last Updated: 2026-12-29

Guild-scoped slash commands currently registered in `bot.py`.

This page documents slash commands only. Background feed automation configured in the web GUI is documented in [Feed Integrations](./Feed-Integrations.md).

Response visibility for most slash commands is controlled by `COMMAND_RESPONSES_EPHEMERAL`:
- `false` (default): bot responses are public in-channel
- `true`: bot responses are only visible to the command user

Roll commands support RPG presets plus dice expression input. See `/roll` for current parameter/choice behavior.

## Public / Fun

## `/ping`
- Description: Check if the bot is online.
- Parameters: none
- Required user permissions: none
- Bot action:
  - Replies with `Wicked Yoda's Little Helper is online.`
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/sayhi`
- Description: Introduce the bot in the current channel.
- Parameters: none
- Required user permissions: none
- Bot action:
  - Posts a public introduction message in the channel
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/happy`
- Description: Post a random puppy picture.
- Parameters: none
- Required user permissions: none
- Bot action:
  - Fetches image from `PUPPY_IMAGE_API_URL`
  - Sends an embed with the image
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/cat`
- Description: Post a random cat picture.
- Parameters: none
- Required user permissions: none
- Bot action:
  - Fetches image from `CAT_IMAGE_API_URL`
  - Sends an embed with the image
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/meme`
- Description: Post a random meme.
- Parameters: none
- Required user permissions: none
- Bot action:
  - Fetches a meme from `MEME_API_URL`
  - Rejects NSFW responses
  - Sends an embed with title, subreddit, and image
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/dadjoke`
- Description: Return a random dad joke.
- Parameters: none
- Required user permissions: none
- Bot action:
  - Fetches a joke from `DAD_JOKE_API_URL`
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/gif`
- Description: Post a reaction GIF for a selected theme.
- Parameters:
  - `theme` (`str`, optional) - one of `random`, `celebrate`, `laugh`, `hype`, `cute`
- Required user permissions: none
- Bot action:
  - Uses a curated internal GIF library
  - Sends an embed with the selected GIF
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs the interaction to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite

## `/poll`
- Description: Create a quick channel poll with two to ten options.
- Parameters:
  - `question` (`str`)
  - `options` (`str`) - comma- or pipe-separated options
- Required user permissions: none
- Bot action:
  - Posts the poll publicly in the channel
  - Attempts to add matching reactions
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/questionoftheday`
- Description: Post a random conversation starter.
- Parameters: none
- Required user permissions: none
- Bot action:
  - Posts the prompt publicly in the channel
  - Logs the interaction to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite

## `/trivia`
- Description: Get a random trivia question.
- Parameters: none
- Required user permissions: none
- Bot action:
  - Sends a multiple-choice trivia prompt
  - Includes the answer behind Discord spoiler formatting
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs the interaction to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite

## `/wouldyourather`
- Description: Get a random would-you-rather prompt.
- Parameters: none
- Required user permissions: none
- Bot action:
  - Sends a themed prompt
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs the interaction to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite

## `/rps`
- Description: Play rock-paper-scissors against the bot.
- Parameters:
  - `choice` (`str`) - `rock`, `paper`, or `scissors`
- Required user permissions: none
- Bot action:
  - Randomly picks the bot's throw
  - Reports win, loss, or tie
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs the interaction to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite

## `/guess`
- Description: Play the guild guessing game.
- Parameters:
  - `number` (`int`, optional) - guess between `1` and `100`
- Required user permissions: none
- Bot action:
  - Maintains one active guessing game per guild in SQLite
  - Starts a new game automatically when needed
  - Returns higher/lower hints and resets the game after a correct guess
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## Interactive / Utility

## `/choose`
- Description: Pick one option from a comma-, pipe-, or newline-separated list.
- Parameters:
  - `options` (`str`)
- Required user permissions: none
- Bot action:
  - Requires at least two options
  - Randomly chooses one and returns it
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/shorten`
- Description: Create a short URL.
- Parameters:
  - `url` (`str`) - long URL to shorten
- Required user permissions: none
- Bot action:
  - Validates URL format (`http`/`https`)
  - Sends URL to `SHORTENER_BASE_URL` via Shortipy form POST
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/expand`
- Description: Resolve a short code or short URL to the destination URL.
- Parameters:
  - `value` (`str`) - numeric short code or full short URL
- Required user permissions: none
- Bot action:
  - Validates short code/URL against `SHORTENER_BASE_URL`
  - Reads redirect target and replies with destination URL
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/countdown`
- Description: Count down to a future date or event.
- Parameters:
  - `event` (`str`)
  - `when` (`str`) - `YYYY-MM-DD` or `YYYY-MM-DD HH:MM`; UTC when no timezone is supplied
- Required user permissions: none
- Bot action:
  - Parses the target date and shows remaining time
  - Rejects past dates or invalid formats
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/translate`
- Description: Translate text to a selected language.
- Parameters:
  - `text` (`str`)
  - `language` (`choice`) - target language
- Required user permissions: none
- Bot action:
  - Uses `TRANSLATE_API_URL` (default LibreTranslate)
  - Returns translated text
  - Appends a `📐` conversion line when the text contains measurements (see below)
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite

## `/convert`
- Description: Convert temperatures, distances, weights and volumes.
- Parameters:
  - `value` (`str`) - e.g. `72 F to C`, `10 miles`, `180 cm`, `5'11"`, `100 kg`
- Required user permissions: none
- Bot action:
  - With `to`/`in` (`72 F to C`) converts to the named unit
  - Without a target, converts to the other system (`10 miles` → km)
  - Understands `°C/°F/K`, mm/cm/m/km, in/ft/yd/mi, mg/g/kg/t, oz/lb/st,
    ml/l/fl oz/cup/pt/qt/gal, m/s/km/h/mph/kn, m²/ha/acre/ft²
  - Ephemeral reply; logs success/failure like other commands

### Measurement conversion in translations
Every translation surface — `/translate`, the *Translate to English* context
menu, flag reactions and channel auto-translation — appends one line when the
original message contains measurements:

```
📐 72°F ≈ 22.2°C · 25 mph ≈ 40.2 km/h
```

The line is built from the **original** text, capped at five items, and omitted
when nothing parses. The scan is conservative: a unit must sit next to its
number and not inside a longer word, so `12 in the box` and `meet at 5 pm` are
left alone.

## `/wikihelp`
- Description: Search the configured game help wiki.
- Parameters:
  - `query` (`str`)
- Required user permissions: none
- Bot action:
  - Requires `WIKI_SEARCH_ENABLED=true` and `WIKI_SEARCH_URL` configured
  - Returns up to a small set of best matches
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite

## `/ollama`
- Description: Ask the configured Ollama model.
- Parameters:
  - `prompt` (`str`)
- Required user permissions: none
- Bot action:
  - Requires `OLLAMA_ENABLED=true` and `OLLAMA_BASE_URL` configured
  - Uses `OLLAMA_MODEL` and `OLLAMA_TIMEOUT_SECONDS` for requests
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite

## `/uptime`
- Description: Show current monitor health from the configured Uptime Kuma status page.
- Parameters: none
- Required user permissions: none
- Bot action:
  - Calls Uptime Kuma API endpoints derived from `UPTIME_STATUS_PAGE_URL`
  - Summarizes monitor counts
  - Includes a short list of currently down monitors
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/monitor`
- Description: Show internal uptime monitor status summary for the current guild.
- Parameters: none
- Required user permissions: none
- Bot action:
  - Summarizes monitor counts and lists down monitors
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite

## `/leaderboard`
- Description: Show the guild member activity leaderboard for a selected time window.
- Parameters:
  - `window` (`str`, optional) - one of `1d`, `7d`, `30d`, `90d`
- Required user permissions: none
- Bot action:
  - Uses the internal member activity tracker
  - Excludes bots and moderator-ranked members from leaderboard output
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/stats`
- Description: Show the calling user's private message activity summary for the current guild.
- Parameters: none
- Required user permissions: none
- Bot action:
  - Summarizes recent message activity for `24h`, `7d`, `30d`, and `90d` when data is available
  - Uses an ephemeral/private response
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/logs`
- Description: View recent lines from `container_errors.log`.
- Parameters:
  - `lines` (`int`, range `10-400`) - number of recent lines to return
- Required user permissions: `Manage Messages`
- Bot action:
  - Reads latest lines from runtime error log file
  - Sends inline code block when short enough, otherwise sends as a file attachment
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/randomuser`
- Description: Pick a random guild member, excluding users picked in the last 30 days.
- Parameters:
  - `role` (`discord.Role`, optional) - restrict selection to a specific role
- Required user permissions: none
- Bot action:
  - Excludes bots and recent picks for the same guild
  - If a role is provided, only members with that role are eligible
  - Replies with the selected member mention and eligible counts
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## Community / RPG

## `/roll`
- Description: Roll TTRPG dice with common RPG presets.
- Parameters:
  - `dice_type` (`choice`) - preset style, defaults to `d20`; supported presets include standard dice plus `d00/percentile`
  - `count` (`int`, optional) - number of dice, default `1`
  - `modifier` (`int`, optional) - numeric modifier, example `+2` or `-1`
- Required user permissions: none
- Bot action:
  - Validates dice count, sides, and modifier
  - Returns preset meaning text when available
  - Shows rolls list, subtotal, modifier, and total
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/spicy`
- Description: Post a random spicy prompt in the configured 18+ channel.
- Parameters:
  - `tag` (`str`, optional) - category tag, or `help` to list categories
- Required user permissions: none
- Bot action:
  - Only works when `SPICY_PROMPTS_ENABLED=true`
  - Only works in the guild-specific channel configured from `/admin/spicy-prompts`
  - Rejects use outside the configured channel
  - Rejects use if the configured channel is not age-restricted
  - If `tag=help`, lists available categories and usage
  - If `tag=<category>`, pulls a prompt from that category; otherwise chooses a random category
  - Rejects use when the prompt cache is empty
  - Posts the prompt publicly in the configured channel
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/color`
- Description: Choose your name color from the configured list.
- Parameters: none
- Required user permissions: none
- Bot action:
  - Presents color selection from the bot-managed color palette/options
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/dnd roll`
- Description: Roll dice for the 20th Anniversary Edition ruleset.
- Parameters:
  - `pool` (`int`)
  - `difficulty` (`int`)
  - `willpower` (`bool`, optional)
  - `modifier` (`int`, optional)
  - `speciality` (`str`, optional)
  - `nightmare` (`int`, optional)
  - `no_botch` (`bool`, optional)
  - `character` (`str`, optional)
  - `notes` (`str`, optional)
- Required user permissions: command-permission policy applies via `ensure_interaction_command_access`
- Bot action:
  - Validates pool, difficulty, and nightmare dice
  - Rolls via `dnd.roll_20th` rules
  - Optionally resolves a saved character name by prefix match
  - Sends a dice result embed or falls back to successes text
  - Logs `dnd_roll` interactions

## `/dnd general`
- Description: General multi-set dice roll.
- Parameters:
  - `dice_set_01` (`str`)
  - `modifier` (`int`, optional)
  - `dice_set_02` (`str`, optional)
  - `dice_set_03` (`str`, optional)
  - `dice_set_04` (`str`, optional)
  - `dice_set_05` (`str`, optional)
  - `difficulty` (`str`, optional)
  - `notes` (`str`, optional)
- Required user permissions: command-permission policy applies via `ensure_interaction_command_access`
- Bot action:
  - Parses up to five dice sets
  - Builds a multi-set result embed
  - Logs `dnd_general` interactions

## `/dnd initiative`
- Description: Channel-scoped initiative tracker.
- Parameters:
  - `action` (`str`) - `new`, `roll`, or `end`
  - `dex_wits` (`int`, optional)
  - `character` (`str`, optional)
  - `notes` (`str`, optional)
- Required user permissions: guild context required
- Bot action:
  - `new` creates a per-channel initiative tracker in SQLite
  - `roll` appends a new initiative entry and shows turn order
  - `end` removes the tracker for the current channel
  - Tracker state is persisted in `/app/data/dnd.db`

## `/dnd character`
- Description: Saved character lookup and sheet helpers.
- Parameters:
  - `action` (`str`) - `find`, `show`, `sheet`, `list`, `save`, or `delete`
  - `splat` (`str`, optional)
  - `name` (`str`, optional)
  - `payload` (`str`, optional)
- Required user permissions: guild context required for non-`show` actions
- Bot action:
  - Reads/writes character records in SQLite
  - `sheet` shows splat-specific fields when available
  - Chronicle `allowed_splats` can restrict visible/allowed splats

## `/dnd proxy`
- Description: Proxy identity helpers for absent players.
- Parameters:
  - `action` (`str`) - `create`, `send`, `reply`, `list`, or `delete`
  - `name` (`str`)
  - `template` (`str`, optional)
  - `avatar_url` (`str`, optional)
  - `message` (`str`, optional)
- Required user permissions: guild context required
- Bot action:
  - `create` stores a proxy identity
  - `send` posts a proxied message with template substitution
  - `reply` confirms proxy availability in the current channel
  - `list` shows saved proxies
  - `delete` removes a saved proxy

## `/dnd chronicle`
- Description: Guild chronicle configuration view/update.
- Parameters:
  - `action` (`str`) - `create`, `show`, or `update`
  - `name` (`str`, optional)
- Required user permissions: guild context required
- Bot action:
  - Creates or updates the guild chronicle row
  - `show` reports name, XP tracking, auto rewards, monitored channels, and excluded channels

## `/dnd xp`
- Description: Guild XP tracking helpers.
- Parameters:
  - `action` (`str`) - `add` or `history`
  - `amount` (`float`, optional)
  - `reason` (`str`, optional)
- Required user permissions: guild context required
- Bot action:
  - `add` increments the guild/user XP pool and records an entry
  - `history` returns the most recent XP entries

## `/dnd reward`
- Description: Auto reward rule helpers tied to XP activity.
- Parameters:
  - `action` (`str`) - `create`, `status`, or `ledger`
  - `rule_name` (`str`, optional)
  - `threshold` (`int`, optional)
  - `reward` (`float`, optional)
- Required user permissions: guild context required
- Bot action:
  - `create` creates a reward rule/tier
  - `status` evaluates reward progress against recent XP history
  - `ledger` shows reward evaluation details

## Social / Fun

## `/roastme`
- Description: Send a playful roast.
- Parameters:
  - `target` (`discord.Member`, optional)
- Required user permissions: none
- Bot action:
  - Uses a light canned roast
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs the interaction to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite

## `/compliment`
- Description: Send a compliment.
- Parameters:
  - `target` (`discord.Member`, optional)
- Required user permissions: none
- Bot action:
  - Uses a canned compliment
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs the interaction to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite

## `/wisdom`
- Description: Return a random Yoda-style line.
- Parameters: none
- Required user permissions: none
- Bot action:
  - Sends a short themed wisdom line
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs the interaction to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite

## `/eightball`
- Description: Ask the bot a question and get a random magic eight-ball answer.
- Parameters:
  - `question` (`str`)
- Required user permissions: none
- Bot action:
  - Picks a random canned answer
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs the interaction to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite

## `/coinflip`
- Description: Flip a coin.
- Parameters: none
- Required user permissions: none
- Bot action:
  - Randomly returns `Heads` or `Tails`
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs the interaction to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite

## Birthdays

## `/birthday set`
- Description: Store your birthday for the current guild.
- Parameters:
  - `date` (`str`) - `MM-DD`, `MM/DD`, or `YYYY-MM-DD`
- Required user permissions: none
- Bot action:
  - Stores month/day in SQLite for the current guild and user
  - Returns the next upcoming occurrence date
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/birthday view`
- Description: View a stored birthday.
- Parameters:
  - `member` (`discord.Member`, optional) - defaults to the caller
- Required user permissions: none
- Bot action:
  - Returns the stored birthday and next occurrence date for the selected member
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/birthday upcoming`
- Description: Show upcoming birthdays for the current guild.
- Parameters:
  - `days` (`int`, optional) - future lookahead window, default `30`
- Required user permissions: none
- Bot action:
  - Lists upcoming birthdays from SQLite for the selected guild
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/birthday remove`
- Description: Remove your stored birthday.
- Parameters: none
- Required user permissions: none
- Bot action:
  - Deletes the caller's birthday for the current guild from SQLite
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/reminder add`

Set a personal reminder. The reminder is stored in SQLite and survives restarts.

- `text` — what to remind you about (up to 400 characters)
- `when` — relative time such as `10m`, `2h`, `3d`, `1w`, or `1d 12h`
- `channel` — optional channel for delivery; if omitted, the bot sends a DM
- `repeat` — `Once`, `Daily`, or `Weekly`
- Minimum delay: 30 seconds; maximum: 365 days; maximum 25 active reminders per user

Examples: `/reminder add text:Call the dentist when:2h`, `/reminder add text:Team standup when:1d repeat:Daily`.

## `/reminder list`

List your active reminders in the current server, including IDs, relative due times,
delivery destination, and repeat schedule.

## `/reminder cancel`

Cancel one of your active reminders by its ID from `/reminder list`.

## Palworld database

Slash commands backed by a locally cached copy of the Palworld catalogs (Pals,
items, crafting recipes, active/passive/partner skills and fixed breeding pairs).
The bot downloads the datasets from [PalSphere](https://palsphere.app) on start-up,
indexes them into SQLite under `DATA_DIR`, and refreshes them automatically.
Nothing is fetched per query, so commands keep working offline.

Every reply carries the PalSphere attribution line; the data is licensed for
non-commercial use with attribution and Palworld itself is © Pocketpair, Inc.

### `/palworld pal`

Look up one Pal: Paldex number, elements, size, rarity, base stats, movement and
feeding values, work suitability, partner skill, innate passives, learned attacks
with levels, breeding power and variants. Names are matched exactly, then by
prefix, substring and fuzzy spelling, and the command offers autocomplete.

Example: `/palworld pal pal:Anubis`

### `/palworld item`

Look up one item: description, category, weight, stack size, sell price, rarity,
upgrade tiers, its crafting recipe (materials, stations, work amount) and the
products that consume it.

Example: `/palworld item item:Refined Ingot`

### `/palworld skill`

Look up an active, passive or partner skill: element, power, cooldown, category,
rank, sources and the Pals that can learn it.

Example: `/palworld skill skill:Dark Laser`

### `/palworld breed`

Predict the offspring for two Pals. Fixed breeding combinations from the game data
are reported as such; otherwise the closest breeding power to the parents' average
is used, with a warning when several Pals tie.

Example: `/palworld breed first:Lamball second:Cattiva`

### `/palworld search`

Fuzzy search across Pals, items and skills, grouped by kind.

Example: `/palworld search query:moon`

### `/palworld random`

Shows a random Pal with the full `/palworld pal` breakdown.

### `/palworld info`

Explores game mechanics: `elements`, `work`, `breeding`, `stats`, `commands`,
`data` (source, game version, license).

### `/palworld status`

Shows the indexed record counts, the game version of the dataset, when it was
extracted and when the bot last indexed it.

### `/palworld sync`

Moderator-only. Re-downloads every dataset and rebuilds the index immediately.
Automatic sync runs on start-up and then every six hours (cache is considered
fresh for seven days).

Environment: `PALWORLD_DATA_URL_TEMPLATE` points the fetcher at a mirror or pinned
snapshot instead of the public endpoints.

## Once Human database

Slash commands backed by an index of the community Once Human wiki
(https://once-human.fandom.com), read through its MediaWiki API and the structured
`{{Infobox …}}` templates on each page. The bot ingests every article on start-up,
indexes roughly 2,000 records into SQLite under `DATA_DIR`, and refreshes on the
shared game-data schedule. Queries never hit the network, so commands keep working
offline.

Wiki text is CC BY-SA: extracts stay short, every reply links the source page and
carries the attribution line, and the dumps are cached at runtime rather than
shipped inside the repository. Once Human is © Starry Studio / NetEase Games.

### `/oncehuman deviation`

Look up a Deviation: type and utility, the item it produces, what it unlocks,
environment needs (electricity, crops, music, red light, high temperature, toys),
variants and the article summary.

Example: `/oncehuman deviation query:Ice Pot`

### `/oncehuman weapon`

Weapon records: class, rarity, blueprint style, damage, fire rate, magazine size,
weakspot bonus, crit rate/damage, durability, weight and the keyword feature list.

Example: `/oncehuman weapon query:AUG`

### `/oncehuman armor`

Armor piece or set: slot, rarity, style, HP range across tiers, pollution
resistance, psi intensity, durability and set features.

Example: `/oncehuman armor query:Agent Set`

### `/oncehuman item`

Any item, material, food, ammo, tool or mod: type, category, rarity, stack size,
weight, durability, sell prices, tradeability and which loot sources carry it.

Example: `/oncehuman item query:Acorn`

### `/oncehuman npc`

Characters, merchants and enemies: role type, the settlement they hang around and
map coordinates.

Example: `/oncehuman npc query:Claire`

### `/oncehuman location`

Settlements, strongholds and points of interest with region and coordinates.

Example: `/oncehuman location query:Abandoned Farm`

### `/oncehuman search`

Fuzzy search across every catalog at once, grouped by kind.

Example: `/oncehuman search query:crystal`

### `/oncehuman random`, `/oncehuman info`, `/oncehuman status`

A random record, mechanic explainers (`deviations`, `blueprints`, `gear`,
`pollution`, `scenarios`, `commands`, `data`), and the index size plus the wiki
revision marker currently loaded.

### `/oncehuman sync`

Moderator-only refresh of the Once Human index, with the shared
[game data refresh modes](#game-data-refresh).

## Game data refresh

Nine datasets share one refresh controller (`app/gamedata.py`): Palworld, Once
Human and the seven wiki-backed catalogs below. The same three modes work
everywhere a dataset can be refreshed:

- **auto** – probe the upstream source and rebuild only when it changed, the
  index is older than the policy, or the monthly rebuild is due
- **check** – compare the upstream marker with the indexed one and report, never rebuild
- **full** – re-download everything and rebuild right now

Probes are deliberately cheap: Palworld compares the `ETag` / `Last-Modified`
header of the dataset endpoint; every wiki-backed game (Once Human, Rainbow 6
Siege, GTA V, Skyrim, ARK, R.E.P.O., Civ VI) reads the newest wiki revision
timestamp via `recentchanges`. A game update therefore triggers a rebuild on the
next scheduled check without downloading anything first.

**Monthly rebuild:** on the 1st of every month (local calendar, default
America/Chicago) each dataset is rebuilt in full even if the probe says
unchanged, so a quietly-changed wiki still refreshes. If the bot is offline on
the 1st, the rebuild runs on the first check after it starts; the period is
recorded per game so it happens once a month, not once per restart.

Commands:

- `/palworld sync`, `/oncehuman sync`, `/<game> sync` – moderator, `mode:<auto|check|full>`
- `/gamedata status` – one panel for all nine datasets: record counts, index age,
  stale flag, monthly state and the last refresh outcome
- `/gamedata refresh game:<game> mode:<auto|check|full>` (moderator), where
  `<game>` is `palworld`, `oncehuman`, `r6s`, `gtav`, `skyrim`, `arkse`, `arksa`,
  `repo` or `civ6`

Web admin: **Game Data** (`/admin/gamedata`) lists every dataset with
`Check upstream`, `Auto refresh` and `Full rebuild` buttons; **Open control
panel** leads to a per-game page (`/admin/gamedata/<game>`) with the record
counts per kind, the upstream marker, the monthly state, recent refresh events and
the same three rebuild buttons for that game alone. Rebuilds run in the
background so the page never hangs, and each action is written to the admin
action history.

Environment:

- `GAME_DATA_AUTO_REFRESH` – `false` disables the scheduled rebuilds (the first
  build still runs when an index is missing)
- `GAME_DATA_CHECK_MINUTES` – how often the loop probes upstream (default 60)
- `GAME_DATA_MAX_AGE_DAYS` – rebuild regardless of probe results once the index is
  older than this (default 7)
- `GAME_DATA_MONTHLY_REBUILD` – `false` disables the automatic full rebuild on the
  1st of the month (default on)
- `GAME_DATA_TIMEZONE` – IANA timezone used for the monthly calendar (default
  `America/Chicago`)

## Wiki game catalogs

Each game has its own command group; every lookup autocompletes, tolerates
typos and falls back to the closest entry with a "no exact match" note. Every
response links the source page and carries the wiki attribution line. Data is
fetched at runtime from the community wiki (`api.php` only) and cached outside
the image — nothing is redistributed in the repository.

Sources and credit: [Rainbow Six Wiki](https://rainbowsix.fandom.com) and
[GTA Wiki](https://gta.fandom.com) and [Elder Scrolls Wiki](https://elderscrolls.fandom.com)
and [Civilization Wiki](https://civilization.fandom.com) and [R.E.P.O. Wiki](https://repogame.fandom.com)
are CC BY-SA; the [ARK Wiki](https://ark.fandom.com) is CC BY-NC-SA (both ARK editions share its
catalog). Game names are their owners' trademarks — Rainbow Six Siege © Ubisoft, Grand Theft Auto V ©
Rockstar Games, Skyrim © Bethesda Softworks, ARK © Studio Wildcard, R.E.P.O. © semiwork, Civilization VI ©
Firaxis Games/2K. Full credits and licence notes: [Game Data](Game-Data.md).

### `/r6s` — Rainbow 6 Siege

| Kind | Command |
| --- | --- |
| Operator | `/r6s operator query:<name>` |
| Weapon | `/r6s weapon query:<name>` |
| Gadget | `/r6s gadget query:<name>` |
| Map | `/r6s map query:<name>` |

Plus `/r6s search query:<text>`, `/r6s random`, `/r6s info`, `/r6s status` and `/r6s sync` (moderator).

### `/gtav` — Grand Theft Auto V

| Kind | Command |
| --- | --- |
| Vehicle | `/gtav vehicle query:<name>` |
| Weapon | `/gtav weapon query:<name>` |
| Character | `/gtav character query:<name>` |
| Location | `/gtav location query:<name>` |
| Mission | `/gtav mission query:<name>` |

Plus `/gtav search query:<text>`, `/gtav random`, `/gtav info`, `/gtav status` and `/gtav sync` (moderator).

### `/skyrim` — The Elder Scrolls V: Skyrim

| Kind | Command |
| --- | --- |
| Weapon | `/skyrim weapon query:<name>` |
| Armor | `/skyrim armor query:<name>` |
| Item | `/skyrim item query:<name>` |
| Spell | `/skyrim spell query:<name>` |
| Quest | `/skyrim quest query:<name>` |
| Location | `/skyrim location query:<name>` |
| Character | `/skyrim character query:<name>` |

Plus `/skyrim search query:<text>`, `/skyrim random`, `/skyrim info`, `/skyrim status` and `/skyrim sync` (moderator).

### `/arkse` — ARK: Survival Evolved

| Kind | Command |
| --- | --- |
| Creature | `/arkse creature query:<name>` |
| Weapon | `/arkse weapon query:<name>` |
| Armor | `/arkse armor query:<name>` |
| Structure | `/arkse structure query:<name>` |
| Consumable | `/arkse consumable query:<name>` |
| Resource | `/arkse resource query:<name>` |
| Item | `/arkse item query:<name>` |

Plus `/arkse search query:<text>`, `/arkse random`, `/arkse info`, `/arkse status` and `/arkse sync` (moderator).

### `/arksa` — ARK: Survival Ascended

_shares the ARK Wiki catalog with ARK: Survival Evolved (the wiki documents both games together)._

| Kind | Command |
| --- | --- |
| Creature | `/arksa creature query:<name>` |
| Weapon | `/arksa weapon query:<name>` |
| Armor | `/arksa armor query:<name>` |
| Structure | `/arksa structure query:<name>` |
| Consumable | `/arksa consumable query:<name>` |
| Resource | `/arksa resource query:<name>` |
| Item | `/arksa item query:<name>` |

Plus `/arksa search query:<text>`, `/arksa random`, `/arksa info`, `/arksa status` and `/arksa sync` (moderator).

### `/repo` — R.E.P.O.

| Kind | Command |
| --- | --- |
| Enemy | `/repo enemy query:<name>` |
| Location | `/repo location query:<name>` |
| Valuable | `/repo valuable query:<name>` |
| Item | `/repo item query:<name>` |

Plus `/repo search query:<text>`, `/repo random`, `/repo info`, `/repo status` and `/repo sync` (moderator).

### `/civ6` — Sid Meier's Civilization VI

| Kind | Command |
| --- | --- |
| Leader | `/civ6 leader query:<name>` |
| Civilization | `/civ6 civilization query:<name>` |
| Unit | `/civ6 unit query:<name>` |
| Building | `/civ6 building query:<name>` |
| Wonder | `/civ6 wonder query:<name>` |
| District | `/civ6 district query:<name>` |
| Technology | `/civ6 technology query:<name>` |
| Civic | `/civ6 civic query:<name>` |
| Government | `/civ6 government query:<name>` |
| Resource | `/civ6 resource query:<name>` |

Plus `/civ6 search query:<text>`, `/civ6 random`, `/civ6 info`, `/civ6 status` and `/civ6 sync` (moderator).

## Tags

## `/tags`
- Description: List configured tag shortcuts.
- Parameters: none
- Required user permissions: none (unless overridden by command permissions policy)
- Bot action:
  - Lists currently configured tag keys
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs action to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite

## `/tag`
- Description: Post the configured response for a specific tag.
- Parameters:
  - `name` (`str`) - tag key (with or without `!`)
- Required user permissions: none (unless overridden by command permissions policy)
- Bot action:
  - Sends configured tag response if found
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite

Message tags are also supported for `!tag` style messages when message content intent is available.

## Help

## `/help`
- Description: Show a quick overview of bot capabilities and command groups.
- Parameters: none
- Required user permissions: none
- Bot action:
  - Sends a quick reference summary
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs action to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite

## Moderation

## `/kick`
- Description: Kick a member from the server.
- Parameters:
  - `member` (`discord.Member`) - member to kick
  - `reason` (`str`, optional) - default: `No reason provided`
- Required user permissions: `Kick Members`
- Bot action:
  - Attempts to kick target member
  - Replies ephemerally with success or failure
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/ban`
- Description: Ban a member from the server.
- Parameters:
  - `member` (`discord.Member`) - member to ban
  - `reason` (`str`, optional) - default: `No reason provided`
  - `delete_days` (`int`, range `0-7`) - days of message history to delete
- Required user permissions: `Ban Members`
- Bot action:
  - Validates command is run in guild context
  - Bans member
  - Logs moderation action to action history

## `/timeout`
- Description: Timeout a member.
- Parameters:
  - `member` (`discord.Member`) - member to timeout
  - `minutes` (`int`, range `1-40320`)
  - `reason` (`str`, optional)
- Required user permissions: `Moderate Members`
- Bot action:
  - Applies timeout and replies with result
  - Logs success/failure

## `/untimeout`
- Description: Remove timeout from a member.
- Parameters:
  - `member` (`discord.Member`) - member to untimeout
  - `reason` (`str`, optional)
- Required user permissions: `Moderate Members`
- Bot action:
  - Clears timeout and replies with result
  - Logs success/failure

## `/purge`
- Description: Delete recent messages, optionally only those matching a filter.
- Parameters:
  - `amount` (`int`, range `1-100`) - number of recent messages to scan
  - `member` (`discord.Member`, optional) - only delete messages from this member
  - `contains` (`str`, optional) - only delete messages containing this text (case-insensitive)
  - `bots_only` (`bool`, optional) - only delete messages from bots and webhooks
- Required user permissions: `Manage Messages`
- Bot action:
  - Without filters: deletes the last `amount` messages
  - With filters: scans `amount` recent messages and deletes only the matches
  - Replies with the deleted count (and the filter applied)
  - Logs success/failure

## `/unban`
- Description: Unban a user by Discord user ID.
- Parameters:
  - `user_id` (`str`)
  - `reason` (`str`, optional)
- Required user permissions: `Ban Members`
- Bot action:
  - Attempts unban by ID
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/tempban`
- Description: Ban a member temporarily; they are unbanned automatically when it expires.
- Parameters:
  - `member` (`discord.Member`) - member to ban
  - `duration` (`str`) - `30m`, `12h`, `7d`, `2w`, `1d 12h` (max 365 days)
  - `reason` (`str`, optional)
  - `delete_days` (`int`, range `0-7`) - days of message history to delete
- Required user permissions: `Ban Members`
- Bot action:
  - Bans the member and records a `tempban` case with `duration_minutes`
  - Stores the expiry in `mod_temp_bans`; the sweeper task runs every 60 seconds
    and unbans expired entries (`unban` case, source `scheduler`), logging to the
    guild log channel
  - A manual `/ban` replaces the temp ban; a manual `/unban` cancels it
  - Replies with the duration, auto-unban time and case number

## `/banlist`
- Description: List banned users and the reason for each ban.
- Parameters:
  - `limit` (`int`, range `1-50`, default `20`)
- Required user permissions: `Ban Members`
- Bot action:
  - Reads `guild.bans()` and lists `user (id) — reason`; active temp bans are
    annotated with their expiry time
  - Output is chunked to respect Discord's message limit

## `/voicekick`
- Description: Disconnect a member from their voice channel.
- Parameters:
  - `member` (`discord.Member`), `reason` (`str`, optional)
- Required user permissions: `Move Members`
- Bot action: checks the member is in voice, disconnects, records a `voicekick` case

## `/voicemute` / `/voiceunmute`
- Required user permissions: `Mute Members`
- Bot action: server-mutes or unmutes a member in voice; records `voicemute` / `voiceunmute` cases

## `/voicedeafen` / `/voiceundeafen`
- Required user permissions: `Deafen Members`
- Bot action: server-deafens or undeafens a member in voice; records `voicedeafen` / `voiceundeafen` cases

## `/modstats`
- Description: Show moderator activity for the recent past.
- Parameters:
  - `days` (`int`, range `1-365`, default `30`)
- Required user permissions: moderator command policy
- Bot action:
  - Aggregates `mod_cases` by moderator and action for the window
  - Lists the top 15 moderators with per-action counts

## `/userinfo`
- Description: Show moderation details for a member.
- Parameters:
  - `member` (`discord.Member`, optional; defaults to the caller)
- Required user permissions: moderator command policy
- Bot action:
  - Embed: user ID, account creation, join date, roles
  - Counts warnings and staff notes, lists the five most recent cases

## `/addrole`
- Description: Add a role to a member.
- Parameters:
  - `member` (`discord.Member`)
  - `role` (`discord.Role`)
  - `reason` (`str`, optional)
- Required user permissions: `Manage Roles`
- Bot action:
  - Validates hierarchy constraints
  - Adds role when allowed
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## `/removerole`
- Description: Remove a role from a member.
- Parameters:
  - `member` (`discord.Member`)
  - `role` (`discord.Role`)
  - `reason` (`str`, optional)
- Required user permissions: `Manage Roles`
- Bot action:
  - Validates hierarchy constraints
  - Removes role when allowed
  - Reply visibility follows `COMMAND_RESPONSES_EPHEMERAL`
  - Logs success/failure to configured guild log channel (or global `Bot_Log_Channel` fallback) and SQLite action history

## Shared Error Behavior

For moderation commands (`kick`, `ban`, `tempban`, `timeout`, `untimeout`, `purge`, `voicekick`, `voicemute`, `voicedeafen`, `modstats`, `userinfo`):

- Missing user permissions:
  - User gets ephemeral `You do not have permission to use this command.`
  - Bot logs a `permission_denied` action.
- Missing bot permissions:
  - User gets ephemeral `I do not have the permissions needed for that action.`
  - Bot logs a `bot_missing_permissions` action.
- Other command exceptions:
  - User gets ephemeral `An unexpected error occurred.`
  - Bot logs a `command_error` action.
