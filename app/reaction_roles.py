from __future__ import annotations

import re
from datetime import UTC, datetime

REACTION_ROLE_STATUSES = {"active", "paused", "disabled"}
_CUSTOM_EMOJI_RE = re.compile(r"^<a?:([A-Za-z0-9_]{2,32}):(\d+)>$")
_CUSTOM_EMOJI_SHORT_RE = re.compile(r"^([A-Za-z0-9_]{2,32}):(\d+)$")


_SHORTCODE_RE = re.compile(r"^:([A-Za-z0-9_~]{2,32}):$")


class MenuEmojiError(ValueError):
    """An emoji a user typed cannot be used as a reaction."""


def server_emoji_catalog(emojis) -> list[dict]:
    """Server emoji as name/id/text, newest first, for the composer's picker."""
    catalog = []
    for emoji in emojis or []:
        try:
            catalog.append(
                {
                    "name": str(emoji.name),
                    "id": int(emoji.id),
                    "animated": bool(getattr(emoji, "animated", False)),
                    "text": str(emoji),
                }
            )
        except (AttributeError, TypeError, ValueError):
            continue
    return sorted(catalog, key=lambda item: item["name"].lower())


_EMOJI_SEQUENCE_RANGES = (
    (0x1F000, 0x1FAFF),  # pictographs, flags, skin tones, symbols
    (0x2600, 0x27BF),  # misc symbols and dingbats
    (0x2B00, 0x2BFF),  # arrows and geometric shapes
    (0x2190, 0x21FF),  # arrows
    (0x2300, 0x23FF),  # technical symbols (hourglass, watch, eject)
    (0x25A0, 0x25FF),  # geometric shapes
    (0x2900, 0x297F),  # supplemental arrows
    (0xE0020, 0xE007F),  # tag characters (subdivision flags)
)
_EMOJI_SEQUENCE_SINGLES = {
    0x00A9,
    0x00AE,
    0x203C,
    0x2049,
    0x20E3,
    0x200D,
    0x2122,
    0x2139,
    0x24C2,
    0x3030,
    0x303D,
    0x3297,
    0x3299,
    0xFE0E,
    0xFE0F,
}


def _is_one_grapheme(text: str) -> bool:
    """One reaction means one emoji: two side by side would be rejected by Discord."""
    if "\u200d" in text:
        return True  # ZWJ-composed sequence, e.g. a family or a kiss
    bases = 0
    regional = 0
    for char in text:
        code_point = ord(char)
        if code_point in {0x20E3, 0xFE0E, 0xFE0F} or 0x1F3FB <= code_point <= 0x1F3FF:
            continue
        if 0xE0020 <= code_point <= 0xE007F:
            continue
        if 0x1F1E6 <= code_point <= 0x1F1FF:
            regional += 1
            continue
        bases += 1
    return bases + regional // 2 == 1


def _is_emoji_sequence(text: str) -> bool:
    """True when every character belongs to an emoji sequence.

    Not a full Unicode emoji grammar — a code-point whitelist. It accepts ZWJ
    sequences and flags while rejecting words, so 'hello' fails before the API
    is troubled, and Discord remains the final judge of exotic sequences.
    """
    if not text or len(text) > 16:
        return False
    for char in text:
        code_point = ord(char)
        if code_point < 0x80:
            # keycap sequences only: # * 0-9 plus the combining enclosing keycap
            if char.isdigit() or char in "#*":
                continue
            return False
        if code_point in _EMOJI_SEQUENCE_SINGLES:
            continue
        if any(start <= code_point <= end for start, end in _EMOJI_SEQUENCE_RANGES):
            continue
        return False
    return True


def resolve_menu_emoji(raw, catalog: list[dict]) -> str:
    """Turn whatever was typed into a string Discord accepts as a reaction.

    Accepts a single unicode emoji, ``<:name:id>``, ``name:id``, or the
    ``:name:`` shortcode people copy from emoji lists — the last of which is
    not an emoji at all as far as Discord is concerned.
    """
    text = str(raw or "").strip()
    if not text:
        raise MenuEmojiError("no emoji given")

    by_name = {item["name"].lower(): item["text"] for item in catalog}
    by_id = {str(item["id"]): item["text"] for item in catalog}

    shortcode = _SHORTCODE_RE.fullmatch(text)
    if shortcode:
        name = shortcode.group(1)
        resolved = by_name.get(name.lower())
        if resolved is None:
            raise MenuEmojiError(f":{name}: is not an emoji in this server — pick one from the list")
        return resolved

    custom = _CUSTOM_EMOJI_RE.fullmatch(text) or _CUSTOM_EMOJI_SHORT_RE.fullmatch(text)
    if custom:
        emoji_id = custom.group(2)
        resolved = by_id.get(emoji_id)
        if resolved is None:
            raise MenuEmojiError(f"{text} is not an emoji in this server")
        return resolved

    if text.startswith("<") or text.endswith(">"):
        raise MenuEmojiError(f"{text} is not a valid emoji")
    if not _is_emoji_sequence(text) or not _is_one_grapheme(text):
        raise MenuEmojiError(f"{text!r} is not a single emoji")
    return text


def normalize_reaction_role_status(value: str | None, default: str = "active"):
    normalized = str(value or "").strip().lower()
    if normalized in REACTION_ROLE_STATUSES:
        return normalized
    return default


def normalize_reaction_role_message_id(value):
    try:
        parsed = int(str(value or "").strip())
    except (TypeError, ValueError):
        return None
    if parsed <= 0:
        return None
    return parsed


def normalize_reaction_role_emoji(value):
    raw = str(value or "").strip()
    if not raw:
        return None
    custom_match = _CUSTOM_EMOJI_RE.fullmatch(raw)
    if custom_match:
        name, emoji_id = custom_match.groups()
        return {"emoji_key": f"custom:{emoji_id}", "emoji_text": f"<:{name}:{emoji_id}>"}
    short_custom_match = _CUSTOM_EMOJI_SHORT_RE.fullmatch(raw)
    if short_custom_match:
        name, emoji_id = short_custom_match.groups()
        return {"emoji_key": f"custom:{emoji_id}", "emoji_text": f"<:{name}:{emoji_id}>"}
    if raw.isdigit():
        return {"emoji_key": f"custom:{raw}", "emoji_text": raw}
    return {"emoji_key": f"unicode:{raw}", "emoji_text": raw}


def reaction_role_emoji_key_from_payload(payload_emoji):
    emoji_id = getattr(payload_emoji, "id", None)
    if emoji_id:
        return f"custom:{int(emoji_id)}"
    emoji_name = str(getattr(payload_emoji, "name", "") or "").strip()
    if not emoji_name:
        return ""
    return f"unicode:{emoji_name}"


def save_reaction_role_mapping(
    get_db_connection,
    db_lock,
    guild_id: int,
    *,
    channel_id: int,
    message_id: int,
    emoji: str,
    role_id: int,
    status: str = "active",
    created_at: str | None = None,
    emoji_text: str | None = None,
):
    normalized_emoji = normalize_reaction_role_emoji(emoji)
    if normalized_emoji is None:
        raise ValueError("Emoji is required.")
    safe_channel_id = int(channel_id)
    safe_message_id = int(message_id)
    safe_role_id = int(role_id)
    if safe_channel_id <= 0:
        raise ValueError("Channel must be a valid Discord channel.")
    if safe_message_id <= 0:
        raise ValueError("Message must be a valid Discord message ID.")
    if safe_role_id <= 0:
        raise ValueError("Choose a valid Discord role.")

    safe_guild_id = int(guild_id)
    now_iso = datetime.now(UTC).isoformat()
    created_iso = str(created_at or now_iso)
    conn = get_db_connection()
    with db_lock:
        existing = conn.execute(
            """
            SELECT created_at
            FROM reaction_roles
            WHERE guild_id = ? AND message_id = ? AND emoji_key = ?
            """,
            (safe_guild_id, safe_message_id, normalized_emoji["emoji_key"]),
        ).fetchone()
        created_value = str(existing["created_at"]) if existing else created_iso
        conn.execute(
            """
            INSERT OR REPLACE INTO reaction_roles (
                guild_id, channel_id, message_id, emoji_key, emoji_text, role_id, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                safe_guild_id,
                safe_channel_id,
                safe_message_id,
                normalized_emoji["emoji_key"],
                str(emoji_text if emoji_text is not None else normalized_emoji["emoji_text"]),
                safe_role_id,
                normalize_reaction_role_status(status),
                created_value,
                now_iso,
            ),
        )
        conn.commit()
    return normalized_emoji["emoji_key"]


def list_reaction_role_mappings(get_db_connection, db_lock, guild_id: int | None = None):
    conn = get_db_connection()
    with db_lock:
        if guild_id is None:
            rows = conn.execute(
                """
                SELECT guild_id, channel_id, message_id, emoji_key, emoji_text, role_id, status, created_at, updated_at
                FROM reaction_roles
                ORDER BY created_at DESC, message_id DESC, emoji_key ASC
                """
            ).fetchall()
        else:
            safe_guild_id = int(guild_id)
            rows = conn.execute(
                """
                SELECT guild_id, channel_id, message_id, emoji_key, emoji_text, role_id, status, created_at, updated_at
                FROM reaction_roles
                WHERE guild_id = ?
                ORDER BY created_at DESC, message_id DESC, emoji_key ASC
                """,
                (safe_guild_id,),
            ).fetchall()

    mappings = []
    for row in rows:
        mappings.append(
            {
                "guild_id": int(row["guild_id"] or 0),
                "channel_id": int(row["channel_id"] or 0),
                "message_id": int(row["message_id"] or 0),
                "emoji_key": str(row["emoji_key"] or ""),
                "emoji_text": str(row["emoji_text"] or ""),
                "role_id": int(row["role_id"] or 0),
                "status": normalize_reaction_role_status(row["status"]),
                "created_at": str(row["created_at"] or ""),
                "updated_at": str(row["updated_at"] or row["created_at"] or ""),
            }
        )
    return mappings


def set_reaction_role_mapping_status(get_db_connection, db_lock, guild_id: int, *, message_id: int, emoji: str, status: str):
    normalized_emoji = normalize_reaction_role_emoji(emoji)
    if normalized_emoji is None:
        return False
    conn = get_db_connection()
    now_iso = datetime.now(UTC).isoformat()
    with db_lock:
        result = conn.execute(
            """
            UPDATE reaction_roles
            SET status = ?, updated_at = ?
            WHERE guild_id = ? AND message_id = ? AND emoji_key = ?
            """,
            (normalize_reaction_role_status(status), now_iso, int(guild_id), int(message_id), normalized_emoji["emoji_key"]),
        )
        conn.commit()
    return bool(result.rowcount)


def delete_reaction_role_mapping(get_db_connection, db_lock, guild_id: int, *, message_id: int, emoji: str):
    normalized_emoji = normalize_reaction_role_emoji(emoji)
    if normalized_emoji is None:
        return False
    conn = get_db_connection()
    with db_lock:
        result = conn.execute(
            """
            DELETE FROM reaction_roles
            WHERE guild_id = ? AND message_id = ? AND emoji_key = ?
            """,
            (int(guild_id), int(message_id), normalized_emoji["emoji_key"]),
        )
        conn.commit()
    return bool(result.rowcount)


def load_reaction_roles(get_db_connection, db_lock, guild_id: int | None = None):
    mappings = list_reaction_role_mappings(get_db_connection, db_lock, guild_id)
    active_by_guild = {}
    for mapping in mappings:
        if normalize_reaction_role_status(mapping.get("status")) != "active":
            continue
        safe_guild_id = int(mapping.get("guild_id") or 0)
        safe_message_id = int(mapping.get("message_id") or 0)
        emoji_key = str(mapping.get("emoji_key") or "")
        active_by_guild.setdefault(safe_guild_id, {}).setdefault(safe_message_id, {})[emoji_key] = int(mapping.get("role_id") or 0)
    return active_by_guild


def find_reaction_role_mapping_by_key(
    get_db_connection,
    db_lock,
    guild_id: int,
    message_id: int,
    emoji_key: str,
):
    """Look up an active mapping by its normalised emoji key.

    Reaction payloads already carry the key (``unicode:👍`` / ``custom:123``),
    so re-normalising the display text would double-prefix it.
    """
    safe_key = str(emoji_key or "").strip()
    if not safe_key:
        return None
    conn = get_db_connection()
    with db_lock:
        row = conn.execute(
            """
            SELECT guild_id, channel_id, message_id, emoji_key, emoji_text, role_id, status, created_at, updated_at
            FROM reaction_roles
            WHERE guild_id = ? AND message_id = ? AND emoji_key = ?
              AND LOWER(COALESCE(status, 'active')) = 'active'
            """,
            (int(guild_id), int(message_id), safe_key),
        ).fetchone()
    if row is None:
        return None
    return {
        "guild_id": int(row["guild_id"] or 0),
        "channel_id": int(row["channel_id"] or 0),
        "message_id": int(row["message_id"] or 0),
        "emoji_key": str(row["emoji_key"] or ""),
        "emoji_text": str(row["emoji_text"] or ""),
        "role_id": int(row["role_id"] or 0),
        "status": normalize_reaction_role_status(row["status"]),
        "created_at": str(row["created_at"] or ""),
        "updated_at": str(row["updated_at"] or row["created_at"] or ""),
    }


def delete_reaction_role_mappings_for_message(get_db_connection, db_lock, guild_id: int, message_id: int) -> int:
    conn = get_db_connection()
    with db_lock:
        result = conn.execute(
            "DELETE FROM reaction_roles WHERE guild_id = ? AND message_id = ?",
            (int(guild_id), int(message_id)),
        )
        conn.commit()
    return int(result.rowcount or 0)


def find_reaction_role_mapping(get_db_connection, db_lock, guild_id: int, message_id: int, emoji: str):
    normalized_emoji = normalize_reaction_role_emoji(emoji)
    if normalized_emoji is None:
        return None
    conn = get_db_connection()
    with db_lock:
        row = conn.execute(
            """
            SELECT guild_id, channel_id, message_id, emoji_key, emoji_text, role_id, status, created_at, updated_at
            FROM reaction_roles
            WHERE guild_id = ? AND message_id = ? AND emoji_key = ? AND LOWER(COALESCE(status, 'active')) = 'active'
            """,
            (int(guild_id), int(message_id), normalized_emoji["emoji_key"]),
        ).fetchone()
    if row is None:
        return None
    return {
        "guild_id": int(row["guild_id"] or 0),
        "channel_id": int(row["channel_id"] or 0),
        "message_id": int(row["message_id"] or 0),
        "emoji_key": str(row["emoji_key"] or ""),
        "emoji_text": str(row["emoji_text"] or ""),
        "role_id": int(row["role_id"] or 0),
        "status": normalize_reaction_role_status(row["status"]),
        "created_at": str(row["created_at"] or ""),
        "updated_at": str(row["updated_at"] or row["created_at"] or ""),
    }
