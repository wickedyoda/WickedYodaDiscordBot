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
