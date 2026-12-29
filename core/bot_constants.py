import re

SHORT_CODE_REGEX = re.compile(r"Link saved:\s*([0-9]{4,})")
STATUS_PAGE_PATH_REGEX = re.compile(r"^/status/([^/]+)/?$")
YOUTUBE_CHANNEL_ID_PATTERN = re.compile(r"(UC[a-zA-Z0-9_-]{22})")
YOUTUBE_CHANNEL_ID_META_PATTERNS = (
    re.compile(r'"channelId":"(UC[a-zA-Z0-9_-]{22})"'),
    re.compile(r'itemprop="channelId"\s+content="(UC[a-zA-Z0-9_-]{22})"'),
    re.compile(r'"externalId":"(UC[a-zA-Z0-9_-]{22})"'),
)
USER_ID_INPUT_PATTERN = re.compile(r"^\d{17,20}$")
YOUTUBE_POST_ID_PATTERN = re.compile(r'"postId":"([^"]+)"')
YOUTUBE_TEXT_PATTERN = re.compile(r'"text":"([^"]+)"')
LINKEDIN_ACTIVITY_URN_PATTERN = re.compile(r"urn:li:activity:(\d{8,})")
LINKEDIN_POST_URL_PATTERN = re.compile(r"https://www\.linkedin\.com/(?:feed/update/urn:li:activity:\d+|posts/[^\"'<>\s]+)")
LINKEDIN_TEXT_PATTERN = re.compile(r'"text":"([^"]+)"')
LINKEDIN_OG_TITLE_PATTERN = re.compile(r'<meta\s+property="og:title"\s+content="([^"]+)"', re.IGNORECASE)

SPICY_PROMPT_ALLOWED_TYPES = {"prompt", "truth", "dare", "would_you_rather", "icebreaker", "quiz"}
SPICY_PROMPT_BLOCKED_TAGS = {
    "minor",
    "minors",
    "underage",
    "teen",
    "incest",
    "coercion",
    "non-consensual",
    "nonconsensual",
    "sexual-violence",
    "assault",
    "bestiality",
    "trafficking",
    "exploitation",
}
SPICY_PROMPT_BLOCKED_CATEGORIES = {
    "minor",
    "minors",
    "underage",
    "incest",
    "coercion",
    "non-consensual",
    "nonconsensual",
    "sexual-violence",
    "assault",
    "bestiality",
    "trafficking",
    "exploitation",
}

COMMAND_PERMISSION_MODE_DEFAULT = "default"
COMMAND_PERMISSION_MODE_PUBLIC = "public"
COMMAND_PERMISSION_MODE_CUSTOM_ROLES = "custom_roles"
COMMAND_PERMISSION_MODE_DISABLED = "disabled"
COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC = "public"
COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR = "moderator"
COMMAND_PERMISSION_POLICY_LABELS = {
    COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC: "Public (all members)",
    COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR: "Moderator (ban/kick/manage roles/messages/moderate)",
}
COMMAND_PERMISSION_METADATA: dict[str, dict[str, str]] = {
    "ping": {"label": "/ping", "description": "Health check", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "sayhi": {"label": "/sayhi", "description": "Bot introduction", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "happy": {"label": "/happy", "description": "Random puppy image", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "cat": {"label": "/cat", "description": "Random cat image", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "meme": {"label": "/meme", "description": "Random meme", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "dadjoke": {"label": "/dadjoke", "description": "Random dad joke", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "eightball": {"label": "/eightball", "description": "Magic eight-ball", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "coinflip": {"label": "/coinflip", "description": "Flip a coin", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "roll": {"label": "/roll", "description": "Roll dice", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "choose": {"label": "/choose", "description": "Pick an option", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "roastme": {"label": "/roastme", "description": "Playful roast", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "compliment": {
        "label": "/compliment",
        "description": "Friendly compliment",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "wisdom": {"label": "/wisdom", "description": "Yoda-style wisdom", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "gif": {"label": "/gif", "description": "Reaction GIF", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "poll": {"label": "/poll", "description": "Quick poll", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "questionoftheday": {
        "label": "/questionoftheday",
        "description": "Conversation starter",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "spicy": {"label": "/spicy", "description": "Random spicy prompt", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "ollama": {"label": "/ollama", "description": "Ask the Ollama model", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "randomuser": {
        "label": "/randomuser",
        "description": "Pick a random user (30-day cooldown)",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "translate": {"label": "/translate", "description": "Translate text", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "convert": {
        "label": "/convert",
        "description": "Convert measurements between units",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "wikihelp": {
        "label": "/wikihelp",
        "description": "Search the game help wiki",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "color": {"label": "/color", "description": "Pick a name color role", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "countdown": {"label": "/countdown", "description": "Countdown to a date", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "leaderboard": {
        "label": "/leaderboard",
        "description": "Activity leaderboard",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "trivia": {"label": "/trivia", "description": "Trivia question", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "wouldyourather": {
        "label": "/wouldyourather",
        "description": "Would you rather prompt",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "rps": {"label": "/rps", "description": "Rock paper scissors", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "guess": {"label": "/guess", "description": "Guessing game", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "birthday_set": {"label": "/birthday set", "description": "Set a birthday", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "birthday_view": {
        "label": "/birthday view",
        "description": "View a birthday",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "birthday_upcoming": {
        "label": "/birthday upcoming",
        "description": "List upcoming birthdays",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "birthday_remove": {
        "label": "/birthday remove",
        "description": "Remove a birthday",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "reminder_add": {
        "label": "/reminder add",
        "description": "Set a personal reminder",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "reminder_list": {
        "label": "/reminder list",
        "description": "List your active reminders",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "reminder_cancel": {
        "label": "/reminder cancel",
        "description": "Cancel one of your reminders",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "palworld_pal": {
        "label": "/palworld pal",
        "description": "Look up a Pal",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "palworld_item": {
        "label": "/palworld item",
        "description": "Look up an item and its recipe",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "palworld_skill": {
        "label": "/palworld skill",
        "description": "Look up a skill",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "palworld_breed": {
        "label": "/palworld breed",
        "description": "Predict a breeding result",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "palworld_search": {
        "label": "/palworld search",
        "description": "Search Pals, items and skills",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "palworld_random": {
        "label": "/palworld random",
        "description": "Show a random Pal",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "palworld_info": {
        "label": "/palworld info",
        "description": "Explain Palworld mechanics",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "palworld_status": {
        "label": "/palworld status",
        "description": "Show Palworld data version and counts",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "palworld_sync": {
        "label": "/palworld sync",
        "description": "Rebuild the Palworld index",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "oncehuman_deviation": {
        "label": "/oncehuman deviation",
        "description": "Look up a Deviation",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "oncehuman_weapon": {
        "label": "/oncehuman weapon",
        "description": "Look up a weapon",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "oncehuman_armor": {
        "label": "/oncehuman armor",
        "description": "Look up armor or a set",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "oncehuman_item": {
        "label": "/oncehuman item",
        "description": "Look up an item, material, ammo or mod",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "oncehuman_npc": {
        "label": "/oncehuman npc",
        "description": "Look up an NPC, merchant or enemy",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "oncehuman_location": {
        "label": "/oncehuman location",
        "description": "Look up a location",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "oncehuman_search": {
        "label": "/oncehuman search",
        "description": "Search all Once Human catalogs",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "oncehuman_random": {
        "label": "/oncehuman random",
        "description": "Show a random Once Human record",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "oncehuman_info": {
        "label": "/oncehuman info",
        "description": "Explain Once Human mechanics",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "oncehuman_status": {
        "label": "/oncehuman status",
        "description": "Show Once Human index state",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "oncehuman_sync": {
        "label": "/oncehuman sync",
        "description": "Refresh the Once Human index",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "gamedata_status": {
        "label": "/gamedata status",
        "description": "Show all game datasets and refresh state",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "gamedata_refresh": {
        "label": "/gamedata refresh",
        "description": "Refresh a game dataset",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "shorten": {"label": "/shorten", "description": "Create short URL", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "expand": {"label": "/expand", "description": "Expand short URL", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "uptime": {"label": "/uptime", "description": "Uptime monitor summary", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "monitor": {"label": "/monitor", "description": "Service monitor status", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "logs": {"label": "/logs", "description": "Read recent error logs", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR},
    "stats": {
        "label": "/stats",
        "description": "Your private activity summary",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "help": {"label": "/help", "description": "Command overview", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "tags": {"label": "/tags", "description": "List configured tags", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "tag": {"label": "/tag", "description": "Post a configured tag", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "kick": {"label": "/kick", "description": "Kick member", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR},
    "ban": {"label": "/ban", "description": "Ban member", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR},
    "timeout": {"label": "/timeout", "description": "Timeout member", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR},
    "untimeout": {"label": "/untimeout", "description": "Remove timeout", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR},
    "purge": {"label": "/purge", "description": "Purge messages", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR},
    "unban": {"label": "/unban", "description": "Unban by user ID", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR},
    "warn": {"label": "/warn", "description": "Warn a member", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR},
    "warnings": {
        "label": "/warnings",
        "description": "List a member's warnings",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "clearwarnings": {
        "label": "/clearwarnings",
        "description": "Clear a member's warnings",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "softban": {
        "label": "/softban",
        "description": "Ban and immediately unban to purge messages",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "slowmode": {
        "label": "/slowmode",
        "description": "Set channel slowmode",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "lock": {"label": "/lock", "description": "Lock a channel", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR},
    "unlock": {"label": "/unlock", "description": "Unlock a channel", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR},
    "note": {
        "label": "/note",
        "description": "Add a staff note to a member",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "case": {"label": "/case", "description": "Show a moderation case", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR},
    "reason": {"label": "/reason", "description": "Edit a case reason", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR},
    "cases": {"label": "/cases", "description": "List moderation cases", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR},
    "history": {
        "label": "/history",
        "description": "Show a member's moderation history",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "report": {"label": "/report", "description": "Report a member to staff", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "appeal": {"label": "/appeal", "description": "Appeal a moderation action", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "reports": {"label": "/reports", "description": "List open reports", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR},
    "appeals": {"label": "/appeals", "description": "List open appeals", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR},
    "resolveappeal": {
        "label": "/resolveappeal",
        "description": "Resolve an appeal",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "automod": {"label": "/automod", "description": "Configure automod", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR},
    "lockdown": {
        "label": "/lockdown",
        "description": "Toggle server lockdown",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "sharedban": {
        "label": "/sharedban",
        "description": "Manage the shared ban list",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "resolvereport": {
        "label": "/resolvereport",
        "description": "Resolve an open report",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "addrole": {"label": "/addrole", "description": "Add role to member", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR},
    "removerole": {
        "label": "/removerole",
        "description": "Remove role from member",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "tempban": {
        "label": "/tempban",
        "description": "Temporarily ban a member (auto-unban)",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "banlist": {
        "label": "/banlist",
        "description": "List banned users",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "voicekick": {
        "label": "/voicekick",
        "description": "Disconnect a member from voice",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "voicemute": {
        "label": "/voicemute",
        "description": "Server-mute a member in voice",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "voiceunmute": {
        "label": "/voiceunmute",
        "description": "Remove server mute from a member",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "voicedeafen": {
        "label": "/voicedeafen",
        "description": "Server-deafen a member in voice",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "voiceundeafen": {
        "label": "/voiceundeafen",
        "description": "Remove server deafen from a member",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "modstats": {
        "label": "/modstats",
        "description": "Moderator activity summary",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "userinfo": {
        "label": "/userinfo",
        "description": "Moderation overview of a member",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "balance": {"label": "/balance", "description": "Cookie balance", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "daily": {"label": "/daily", "description": "Claim daily cookies", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "gift": {"label": "/gift", "description": "Gift cookies to a user", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "gamble": {"label": "/gamble", "description": "Gamble cookies", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "achievements": {
        "label": "/achievements",
        "description": "View your badges",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "achievements_leaderboard": {
        "label": "/achievements leaderboard",
        "description": "Achievement leaderboard",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "quote": {"label": "/quote", "description": "Random quote", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
    "fact": {"label": "/fact", "description": "Random fact", "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC},
}

DEFAULT_TAG_RESPONSES = {
    "!rules": "Please review the server rules and pinned messages before posting.",
    "!support": "Need help? Open a support thread with details and device/version info.",
}


# Wiki-backed game catalogs: Rainbow 6 Siege, GTA V, Skyrim, ARK (both editions), R.E.P.O., Civ VI.
# Generated from app.wikigame.GAME_SPECS so the permission page lists every lookup command.
_WIKI_GAME_COMMAND_PERMISSIONS = {
    "r6s_operator": {
        "label": "/r6s operator",
        "description": "Look up a Operator in Rainbow 6 Siege",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "r6s_weapon": {
        "label": "/r6s weapon",
        "description": "Look up a Weapon in Rainbow 6 Siege",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "r6s_gadget": {
        "label": "/r6s gadget",
        "description": "Look up a Gadget in Rainbow 6 Siege",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "r6s_map": {
        "label": "/r6s map",
        "description": "Look up a Map in Rainbow 6 Siege",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "r6s_search": {
        "label": "/r6s search",
        "description": "Search every Rainbow 6 Siege catalog",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "r6s_random": {
        "label": "/r6s random",
        "description": "Show a random Rainbow 6 Siege record",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "r6s_info": {
        "label": "/r6s info",
        "description": "Explain what Rainbow 6 Siege lookups cover",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "r6s_status": {
        "label": "/r6s status",
        "description": "Show the Rainbow 6 Siege index state",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "r6s_sync": {
        "label": "/r6s sync",
        "description": "Refresh the Rainbow 6 Siege index",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "gtav_vehicle": {
        "label": "/gtav vehicle",
        "description": "Look up a Vehicle in Grand Theft Auto V",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "gtav_weapon": {
        "label": "/gtav weapon",
        "description": "Look up a Weapon in Grand Theft Auto V",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "gtav_character": {
        "label": "/gtav character",
        "description": "Look up a Character in Grand Theft Auto V",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "gtav_location": {
        "label": "/gtav location",
        "description": "Look up a Location in Grand Theft Auto V",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "gtav_mission": {
        "label": "/gtav mission",
        "description": "Look up a Mission in Grand Theft Auto V",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "gtav_search": {
        "label": "/gtav search",
        "description": "Search every Grand Theft Auto V catalog",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "gtav_random": {
        "label": "/gtav random",
        "description": "Show a random Grand Theft Auto V record",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "gtav_info": {
        "label": "/gtav info",
        "description": "Explain what Grand Theft Auto V lookups cover",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "gtav_status": {
        "label": "/gtav status",
        "description": "Show the Grand Theft Auto V index state",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "gtav_sync": {
        "label": "/gtav sync",
        "description": "Refresh the Grand Theft Auto V index",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "skyrim_weapon": {
        "label": "/skyrim weapon",
        "description": "Look up a Weapon in The Elder Scrolls V: Skyrim",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "skyrim_armor": {
        "label": "/skyrim armor",
        "description": "Look up a Armor in The Elder Scrolls V: Skyrim",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "skyrim_item": {
        "label": "/skyrim item",
        "description": "Look up a Item in The Elder Scrolls V: Skyrim",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "skyrim_spell": {
        "label": "/skyrim spell",
        "description": "Look up a Spell in The Elder Scrolls V: Skyrim",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "skyrim_quest": {
        "label": "/skyrim quest",
        "description": "Look up a Quest in The Elder Scrolls V: Skyrim",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "skyrim_location": {
        "label": "/skyrim location",
        "description": "Look up a Location in The Elder Scrolls V: Skyrim",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "skyrim_character": {
        "label": "/skyrim character",
        "description": "Look up a Character in The Elder Scrolls V: Skyrim",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "skyrim_search": {
        "label": "/skyrim search",
        "description": "Search every The Elder Scrolls V: Skyrim catalog",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "skyrim_random": {
        "label": "/skyrim random",
        "description": "Show a random The Elder Scrolls V: Skyrim record",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "skyrim_info": {
        "label": "/skyrim info",
        "description": "Explain what The Elder Scrolls V: Skyrim lookups cover",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "skyrim_status": {
        "label": "/skyrim status",
        "description": "Show the The Elder Scrolls V: Skyrim index state",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "skyrim_sync": {
        "label": "/skyrim sync",
        "description": "Refresh the The Elder Scrolls V: Skyrim index",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "arkse_creature": {
        "label": "/arkse creature",
        "description": "Look up a Creature in ARK: Survival Evolved",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arkse_weapon": {
        "label": "/arkse weapon",
        "description": "Look up a Weapon in ARK: Survival Evolved",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arkse_armor": {
        "label": "/arkse armor",
        "description": "Look up a Armor in ARK: Survival Evolved",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arkse_structure": {
        "label": "/arkse structure",
        "description": "Look up a Structure in ARK: Survival Evolved",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arkse_consumable": {
        "label": "/arkse consumable",
        "description": "Look up a Consumable in ARK: Survival Evolved",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arkse_resource": {
        "label": "/arkse resource",
        "description": "Look up a Resource in ARK: Survival Evolved",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arkse_item": {
        "label": "/arkse item",
        "description": "Look up a Item in ARK: Survival Evolved",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arkse_search": {
        "label": "/arkse search",
        "description": "Search every ARK: Survival Evolved catalog",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arkse_random": {
        "label": "/arkse random",
        "description": "Show a random ARK: Survival Evolved record",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arkse_info": {
        "label": "/arkse info",
        "description": "Explain what ARK: Survival Evolved lookups cover",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arkse_status": {
        "label": "/arkse status",
        "description": "Show the ARK: Survival Evolved index state",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arkse_sync": {
        "label": "/arkse sync",
        "description": "Refresh the ARK: Survival Evolved index",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "arksa_creature": {
        "label": "/arksa creature",
        "description": "Look up a Creature in ARK: Survival Ascended",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arksa_weapon": {
        "label": "/arksa weapon",
        "description": "Look up a Weapon in ARK: Survival Ascended",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arksa_armor": {
        "label": "/arksa armor",
        "description": "Look up a Armor in ARK: Survival Ascended",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arksa_structure": {
        "label": "/arksa structure",
        "description": "Look up a Structure in ARK: Survival Ascended",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arksa_consumable": {
        "label": "/arksa consumable",
        "description": "Look up a Consumable in ARK: Survival Ascended",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arksa_resource": {
        "label": "/arksa resource",
        "description": "Look up a Resource in ARK: Survival Ascended",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arksa_item": {
        "label": "/arksa item",
        "description": "Look up a Item in ARK: Survival Ascended",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arksa_search": {
        "label": "/arksa search",
        "description": "Search every ARK: Survival Ascended catalog",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arksa_random": {
        "label": "/arksa random",
        "description": "Show a random ARK: Survival Ascended record",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arksa_info": {
        "label": "/arksa info",
        "description": "Explain what ARK: Survival Ascended lookups cover",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arksa_status": {
        "label": "/arksa status",
        "description": "Show the ARK: Survival Ascended index state",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "arksa_sync": {
        "label": "/arksa sync",
        "description": "Refresh the ARK: Survival Ascended index",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "repo_enemy": {
        "label": "/repo enemy",
        "description": "Look up a Enemy in R.E.P.O.",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "repo_location": {
        "label": "/repo location",
        "description": "Look up a Location in R.E.P.O.",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "repo_valuable": {
        "label": "/repo valuable",
        "description": "Look up a Valuable in R.E.P.O.",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "repo_item": {
        "label": "/repo item",
        "description": "Look up a Item in R.E.P.O.",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "repo_search": {
        "label": "/repo search",
        "description": "Search every R.E.P.O. catalog",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "repo_random": {
        "label": "/repo random",
        "description": "Show a random R.E.P.O. record",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "repo_info": {
        "label": "/repo info",
        "description": "Explain what R.E.P.O. lookups cover",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "repo_status": {
        "label": "/repo status",
        "description": "Show the R.E.P.O. index state",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "repo_sync": {
        "label": "/repo sync",
        "description": "Refresh the R.E.P.O. index",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
    "civ6_leader": {
        "label": "/civ6 leader",
        "description": "Look up a Leader in Sid Meier's Civilization VI",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "civ6_civilization": {
        "label": "/civ6 civilization",
        "description": "Look up a Civilization in Sid Meier's Civilization VI",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "civ6_unit": {
        "label": "/civ6 unit",
        "description": "Look up a Unit in Sid Meier's Civilization VI",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "civ6_building": {
        "label": "/civ6 building",
        "description": "Look up a Building in Sid Meier's Civilization VI",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "civ6_wonder": {
        "label": "/civ6 wonder",
        "description": "Look up a Wonder in Sid Meier's Civilization VI",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "civ6_district": {
        "label": "/civ6 district",
        "description": "Look up a District in Sid Meier's Civilization VI",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "civ6_technology": {
        "label": "/civ6 technology",
        "description": "Look up a Technology in Sid Meier's Civilization VI",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "civ6_civic": {
        "label": "/civ6 civic",
        "description": "Look up a Civic in Sid Meier's Civilization VI",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "civ6_government": {
        "label": "/civ6 government",
        "description": "Look up a Government in Sid Meier's Civilization VI",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "civ6_resource": {
        "label": "/civ6 resource",
        "description": "Look up a Resource in Sid Meier's Civilization VI",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "civ6_search": {
        "label": "/civ6 search",
        "description": "Search every Sid Meier's Civilization VI catalog",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "civ6_random": {
        "label": "/civ6 random",
        "description": "Show a random Sid Meier's Civilization VI record",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "civ6_info": {
        "label": "/civ6 info",
        "description": "Explain what Sid Meier's Civilization VI lookups cover",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "civ6_status": {
        "label": "/civ6 status",
        "description": "Show the Sid Meier's Civilization VI index state",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_PUBLIC,
    },
    "civ6_sync": {
        "label": "/civ6 sync",
        "description": "Refresh the Sid Meier's Civilization VI index",
        "default_policy": COMMAND_PERMISSION_DEFAULT_POLICY_MODERATOR,
    },
}
COMMAND_PERMISSION_METADATA.update(_WIKI_GAME_COMMAND_PERMISSIONS)
