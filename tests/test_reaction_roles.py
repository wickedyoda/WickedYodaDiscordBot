import re
import sqlite3
import threading
from pathlib import Path

import pytest

from app.reaction_role_web_callbacks import ReactionRolesWebCallbacks
from app.reaction_roles import (
    MenuEmojiError,
    delete_reaction_role_mapping,
    delete_reaction_role_mappings_for_message,
    find_reaction_role_mapping_by_key,
    list_reaction_role_mappings,
    normalize_reaction_role_emoji,
    reaction_role_emoji_key_from_payload,
    resolve_menu_emoji,
    save_reaction_role_mapping,
    set_reaction_role_mapping_status,
)
from app.reaction_roles_schema import ensure_reaction_roles_schema_locked
from webui import create_app


def _bot_snapshot() -> dict:
    return {
        "bot_name": "Test Bot",
        "guild_id": 1234567890,
        "latency_ms": 42,
        "commands_synced": 6,
        "started_at": "2026-01-01T00:00:00+00:00",
    }


def _extract_csrf_token(response_body: bytes) -> str:
    html = response_body.decode("utf-8", errors="ignore")
    match = re.search(r'<meta name="csrf-token" content="([^"]+)"', html)
    assert match is not None
    return match.group(1)


def _login(client) -> str:
    response = client.post(
        "/login",
        data={"username": "admin@example.com", "password": "TestPass123!"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    return _extract_csrf_token(response.data)


@pytest.fixture()
def store(tmp_path: Path):
    db_path = tmp_path / "reaction.db"
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_reaction_roles_schema_locked(conn)
    conn.commit()
    conn.close()

    def connect():
        new_conn = sqlite3.connect(db_path, timeout=10)
        new_conn.row_factory = sqlite3.Row
        return new_conn

    return connect, threading.Lock()


# --- normalisation ---------------------------------------------------------


def test_emoji_normalisation_covers_unicode_and_custom() -> None:
    assert normalize_reaction_role_emoji("👍") == {"emoji_key": "unicode:👍", "emoji_text": "👍"}
    assert normalize_reaction_role_emoji("<:party:1234567890>")["emoji_key"] == "custom:1234567890"
    assert normalize_reaction_role_emoji("party:1234567890")["emoji_key"] == "custom:1234567890"
    assert normalize_reaction_role_emoji("1234567890")["emoji_key"] == "custom:1234567890"
    assert normalize_reaction_role_emoji("   ") is None


class _FakeEmoji:
    def __init__(self, name: str, emoji_id: int | None = None) -> None:
        self.name = name
        self.id = emoji_id


def test_payload_emoji_key_matches_stored_key() -> None:
    assert reaction_role_emoji_key_from_payload(_FakeEmoji("👍")) == "unicode:👍"
    assert reaction_role_emoji_key_from_payload(_FakeEmoji("party", 999)) == "custom:999"


# --- store -----------------------------------------------------------------


def test_mapping_round_trip_and_status_gate(store) -> None:
    connect, lock = store
    save_reaction_role_mapping(
        connect,
        lock,
        42,
        channel_id=100,
        message_id=200,
        emoji="👍",
        role_id=300,
        emoji_text="👍",
    )

    found = find_reaction_role_mapping_by_key(connect, lock, 42, 200, "unicode:👍")
    assert found is not None
    assert found["role_id"] == 300

    # A paused mapping must not fire on a reaction.
    assert set_reaction_role_mapping_status(connect, lock, 42, message_id=200, emoji="👍", status="paused")
    assert find_reaction_role_mapping_by_key(connect, lock, 42, 200, "unicode:👍") is None
    assert len(list_reaction_role_mappings(connect, lock, 42)) == 1

    assert delete_reaction_role_mapping(connect, lock, 42, message_id=200, emoji="👍")
    assert find_reaction_role_mapping_by_key(connect, lock, 42, 200, "unicode:👍") is None


def test_saving_the_same_pair_updates_instead_of_duplicating(store) -> None:
    connect, lock = store
    save_reaction_role_mapping(connect, lock, 42, channel_id=100, message_id=200, emoji="👍", role_id=300)
    save_reaction_role_mapping(connect, lock, 42, channel_id=100, message_id=200, emoji="👍", role_id=301)
    mappings = list_reaction_role_mappings(connect, lock, 42)
    assert len(mappings) == 1
    assert mappings[0]["role_id"] == 301


def test_deleting_a_message_clears_all_of_its_mappings(store) -> None:
    connect, lock = store
    for emoji in ("👍", "👎"):
        save_reaction_role_mapping(connect, lock, 42, channel_id=100, message_id=200, emoji=emoji, role_id=300)
    save_reaction_role_mapping(connect, lock, 42, channel_id=100, message_id=201, emoji="👍", role_id=300)

    assert delete_reaction_role_mappings_for_message(connect, lock, 42, 200) == 2
    remaining = list_reaction_role_mappings(connect, lock, 42)
    assert [m["message_id"] for m in remaining] == [201]


def test_mappings_are_scoped_per_guild(store) -> None:
    connect, lock = store
    save_reaction_role_mapping(connect, lock, 42, channel_id=100, message_id=200, emoji="👍", role_id=300)
    assert find_reaction_role_mapping_by_key(connect, lock, 43, 200, "unicode:👍") is None


# --- web callbacks ---------------------------------------------------------


def _callbacks(store, *, message_ok=True, role_ok=True, actions=None):
    connect, lock = store
    recorded: list[dict] = actions if actions is not None else []

    return ReactionRolesWebCallbacks(
        normalize_target_guild_id=lambda guild_id: int(guild_id),
        normalize_reaction_role_emoji=normalize_reaction_role_emoji,
        normalize_reaction_role_message_id=lambda value: int(value) if str(value or "").isdigit() else None,
        list_reaction_role_mappings=lambda gid: list_reaction_role_mappings(connect, lock, gid),
        save_reaction_role_mapping=lambda gid, **kw: save_reaction_role_mapping(connect, lock, gid, **kw),
        set_reaction_role_mapping_status=lambda gid, **kw: set_reaction_role_mapping_status(connect, lock, gid, **kw),
        delete_reaction_role_mapping=lambda gid, **kw: delete_reaction_role_mapping(connect, lock, gid, **kw),
        build_web_actor_audit_label=lambda email: f"web_user:{email}",
        record_action_safe=lambda **kw: recorded.append(kw),
        truncate_log_text=lambda text, limit=200: str(text)[:limit],
        logger=type("L", (), {"exception": staticmethod(lambda *a, **k: None)})(),
        validate_reaction_role_message_for_guild=lambda *a: (
            {"ok": True} if message_ok else {"ok": False, "error": "No message with that ID exists in the selected channel."}
        ),
        validate_reaction_role_role_for_guild=lambda *a: (
            {"ok": True} if role_ok else {"ok": False, "error": "The role must sit below the bot's highest role."}
        ),
    )


def test_callback_saves_mapping_and_audits_with_guild_column(store) -> None:
    actions: list[dict] = []
    callbacks = _callbacks(store, actions=actions)
    result = callbacks.run_web_manage_reaction_roles(
        {"action": "save", "channel_id": "100", "message_id": "200", "emoji": "👍", "role_id": "300"},
        "admin@example.com",
        42,
    )
    assert result["ok"] is True
    assert len(result["mappings"]) == 1
    # Regression: the audit writer takes `guild=`, not `guild_id=`; a mismatch raised TypeError.
    assert actions and actions[0]["guild"] == "42"
    assert actions[0]["action"] == "reaction_role_save"


def test_callback_rejects_unknown_message(store) -> None:
    callbacks = _callbacks(store, message_ok=False)
    result = callbacks.run_web_manage_reaction_roles(
        {"action": "save", "channel_id": "100", "message_id": "999", "emoji": "👍", "role_id": "300"},
        "admin@example.com",
        42,
    )
    assert result["ok"] is False
    assert "No message" in result["error"]


def test_callback_rejects_unassignable_role(store) -> None:
    callbacks = _callbacks(store, role_ok=False)
    result = callbacks.run_web_manage_reaction_roles(
        {"action": "save", "channel_id": "100", "message_id": "200", "emoji": "👍", "role_id": "300"},
        "admin@example.com",
        42,
    )
    assert result["ok"] is False
    assert "below the bot" in result["error"]


def test_callback_delete_removes_mapping(store) -> None:
    callbacks = _callbacks(store)
    callbacks.run_web_manage_reaction_roles(
        {"action": "save", "channel_id": "100", "message_id": "200", "emoji": "👍", "role_id": "300"},
        "admin@example.com",
        42,
    )
    result = callbacks.run_web_manage_reaction_roles(
        {"action": "delete", "message_id": "200", "emoji": "👍", "role_id": "300"},
        "admin@example.com",
        42,
    )
    assert result["ok"] is True
    assert result["mappings"] == []


# --- web page --------------------------------------------------------------


def test_reaction_roles_page_renders_mappings_and_posts(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("WEB_ADMIN_DEFAULT_USERNAME", "admin@example.com")
    monkeypatch.setenv("WEB_ADMIN_DEFAULT_PASSWORD", "TestPass123!")
    db_path = tmp_path / "actions.db"

    saved: list[dict] = []
    created: list[dict] = []

    def get_reaction_roles(_guild_id: int) -> dict:
        return {
            "ok": True,
            "mappings": [
                {
                    "guild_id": 12345,
                    "channel_id": 100,
                    "channel_name": "#roles",
                    "message_id": 200,
                    "emoji_key": "unicode:👍",
                    "emoji_text": "👍",
                    "role_id": 300,
                    "role_name": "Gamer",
                    "role_exists": True,
                    "status": "active",
                }
            ],
            "channels": [{"id": 100, "name": "#roles", "type": "text"}],
            "roles": [{"id": 300, "name": "Gamer", "color": "#000000", "position": 3}],
        }

    def manage_reaction_roles(payload: dict, _actor: str, _guild_id: int) -> dict:
        saved.append(payload)
        return get_reaction_roles(_guild_id) | {"message": "Reaction role mapping saved."}

    def create_reaction_role_message(payload: dict, _actor: str, _guild_id: int) -> dict:
        created.append(payload)
        return get_reaction_roles(_guild_id) | {"message": "Posted a role menu with 1 mapping(s) in #roles."}

    app = create_app(
        str(db_path),
        _bot_snapshot,
        get_reaction_roles=get_reaction_roles,
        manage_reaction_roles=manage_reaction_roles,
        create_reaction_role_message=create_reaction_role_message,
    )
    client = app.test_client()
    csrf_token = _login(client)

    page = client.get("/admin/reaction-roles")
    assert page.status_code == 200
    assert b"Reaction Roles" in page.data
    assert b"Post a new role menu" in page.data
    assert b"Gamer" in page.data
    assert b"https://discord.com/channels/12345/100/200" in page.data

    save = client.post(
        "/admin/reaction-roles/save",
        data={
            "action": "save",
            "channel_id": "100",
            "message_id": "200",
            "emoji": "🎮",
            "role_id": "300",
            "status": "active",
        },
        headers={"X-CSRF-Token": csrf_token},
        follow_redirects=True,
    )
    assert save.status_code == 200
    assert b"Reaction role mapping saved." in save.data
    assert saved and saved[0]["action"] == "save"
    assert saved[0]["emoji"] == "🎮"

    create = client.post(
        "/admin/reaction-roles/create",
        data={
            "channel_id": "100",
            "title": "Pick your roles",
            "description": "React below",
            "entry_emoji": ["🎮", "🎨"],
            "entry_role": ["300", "301"],
        },
        headers={"X-CSRF-Token": csrf_token},
        follow_redirects=True,
    )
    assert create.status_code == 200
    assert b"Posted a role menu" in create.data
    assert created[0]["entries"] == [
        {"emoji": "🎮", "role_id": "300"},
        {"emoji": "🎨", "role_id": "301"},
    ]


def test_reaction_roles_page_reports_missing_callback(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("WEB_ADMIN_DEFAULT_USERNAME", "admin@example.com")
    monkeypatch.setenv("WEB_ADMIN_DEFAULT_PASSWORD", "TestPass123!")
    app = create_app(str(tmp_path / "actions.db"), _bot_snapshot)
    client = app.test_client()
    _login(client)

    page = client.get("/admin/reaction-roles")
    assert page.status_code == 200
    assert b"not configured" in page.data


# --- bot handler -----------------------------------------------------------


def test_handler_grants_on_add_and_revokes_on_remove(tmp_path: Path, monkeypatch) -> None:
    import asyncio
    from types import SimpleNamespace

    import bot as bot_module

    db_path = tmp_path / "handler.db"
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    ensure_reaction_roles_schema_locked(conn)
    conn.commit()
    save_reaction_role_mapping(
        lambda: conn,
        threading.Lock(),
        42,
        channel_id=100,
        message_id=200,
        emoji="👍",
        role_id=300,
    )

    class _Role:
        def __init__(self, role_id: int, position: int) -> None:
            self.id = role_id
            self.position = position

        def __ge__(self, other) -> bool:  # noqa: PLR1302 - fake hierarchy comparison
            return self.position >= other.position

    class _Permissions:
        manage_roles = True

    class _Me:
        guild_permissions = _Permissions()
        top_role = _Role(1, 100)

    role = _Role(300, 5)

    class _Member:
        bot = False

        def __init__(self) -> None:
            self.roles: list = []

        async def add_roles(self, target, reason=None) -> None:
            self.roles.append(target)

        async def remove_roles(self, target, reason=None) -> None:
            self.roles.remove(target)

    member = _Member()

    class _Guild:
        me = _Me()

        def get_role(self, role_id: int):
            return role if role_id == 300 else None

        def get_member(self, user_id: int):
            return member

    guild = _Guild()
    stub = SimpleNamespace(get_guild=lambda gid: guild)
    payload = SimpleNamespace(
        guild_id=42,
        user_id=7,
        message_id=200,
        emoji=SimpleNamespace(name="👍", id=None),
    )

    monkeypatch.setattr(bot_module, "_REACTION_ROLES_CONN", conn)

    asyncio.run(bot_module.ModerationBot._handle_reaction_role(stub, payload, added=True))
    assert member.roles == [role]

    # A second add is a no-op rather than a duplicate.
    asyncio.run(bot_module.ModerationBot._handle_reaction_role(stub, payload, added=True))
    assert member.roles == [role]

    asyncio.run(bot_module.ModerationBot._handle_reaction_role(stub, payload, added=False))
    assert member.roles == []


def test_schema_initialisation_leaves_a_usable_connection(tmp_path: Path, monkeypatch) -> None:
    """Regression: startup used to close the cached handle, breaking every later lookup."""
    import bot as bot_module

    monkeypatch.setattr(bot_module, "ACTION_DB_PATH", str(tmp_path / "boot.db"))
    monkeypatch.setattr(bot_module, "_REACTION_ROLES_CONN", None)

    bot_module._ensure_reaction_roles_schema()
    conn = bot_module._reaction_roles_connection()
    assert conn.execute("SELECT COUNT(*) FROM reaction_roles").fetchone()[0] == 0


def test_bulk_delete_handler_clears_only_deleted_messages(tmp_path: Path, monkeypatch) -> None:
    import asyncio
    from types import SimpleNamespace

    import bot as bot_module

    conn = sqlite3.connect(tmp_path / "bulk.db", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    ensure_reaction_roles_schema_locked(conn)
    conn.commit()
    save_reaction_role_mapping(lambda: conn, threading.Lock(), 42, channel_id=100, message_id=200, emoji="👍", role_id=300)
    save_reaction_role_mapping(lambda: conn, threading.Lock(), 42, channel_id=100, message_id=201, emoji="👍", role_id=300)

    monkeypatch.setattr(bot_module, "_REACTION_ROLES_CONN", conn)
    payload = SimpleNamespace(guild_id=42, message_ids={200})
    asyncio.run(bot_module.ModerationBot.on_raw_bulk_message_delete(None, payload))

    remaining = list_reaction_role_mappings(lambda: conn, threading.Lock(), 42)
    assert [m["message_id"] for m in remaining] == [201]


def test_v2_home_page_renders_with_renamed_endpoint(tmp_path: Path, monkeypatch) -> None:
    """Regression: the v2 tile list still pointed at the removed `reaction_roles` endpoint."""
    monkeypatch.setenv("WEB_ADMIN_DEFAULT_USERNAME", "admin@example.com")
    monkeypatch.setenv("WEB_ADMIN_DEFAULT_PASSWORD", "TestPass123!")
    monkeypatch.setenv("WEB_GUI_VARIANT", "v2")
    app = create_app(str(tmp_path / "actions.db"), _bot_snapshot)
    client = app.test_client()
    _login(client)

    home = client.get("/admin/home")
    assert home.status_code == 200
    assert b"Reaction Roles" in home.data


# --- emoji resolution ------------------------------------------------------

CATALOG = [
    {"name": "wicked_yoda", "id": 111, "animated": False, "text": "<:wicked_yoda:111>"},
    {"name": "REDDIT", "id": 222, "animated": False, "text": "<:REDDIT:222>"},
    {"name": "PalSphere", "id": 333, "animated": True, "text": "<a:PalSphere:333>"},
]


def test_shortcode_resolves_to_server_emoji_case_insensitively() -> None:
    assert resolve_menu_emoji(":wicked_yoda:", CATALOG) == "<:wicked_yoda:111>"
    assert resolve_menu_emoji(":reddit:", CATALOG) == "<:REDDIT:222>"
    assert resolve_menu_emoji("  :PalSphere:  ", CATALOG) == "<a:PalSphere:333>"


def test_unknown_shortcode_is_rejected_with_the_name() -> None:
    with pytest.raises(MenuEmojiError) as excinfo:
        resolve_menu_emoji(":not_in_this_server:", CATALOG)
    assert "not_in_this_server" in str(excinfo.value)


def test_angle_bracket_and_bare_id_forms_are_accepted() -> None:
    assert resolve_menu_emoji("<:wicked_yoda:111>", CATALOG) == "<:wicked_yoda:111>"
    assert resolve_menu_emoji("REDDIT:222", CATALOG) == "<:REDDIT:222>"


def test_foreign_emoji_id_is_rejected() -> None:
    with pytest.raises(MenuEmojiError):
        resolve_menu_emoji("<:stolen:999>", CATALOG)


def test_unicode_emoji_is_trimmed_and_junk_is_rejected() -> None:
    assert resolve_menu_emoji(" 😎 ", CATALOG) == "😎"
    for junk in ("", "   ", "Verified Adult", "<:broken>", "hello", "😎😎"):
        with pytest.raises(MenuEmojiError):
            resolve_menu_emoji(junk, CATALOG)


def test_composed_unicode_sequences_are_one_emoji() -> None:
    # ZWJ, skin tone, flag and keycap sequences are valid even though they are
    # many code points — a length check would reject them.
    for sequence in ("👩🏻‍❤️‍💋‍👨🏽", "👨‍👩‍👧‍👦", "🇬🇧", "1️⃣", "👍🏽"):
        assert resolve_menu_emoji(sequence, CATALOG) == sequence


def test_page_offers_the_server_emoji_picker(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("WEB_ADMIN_DEFAULT_USERNAME", "admin@example.com")
    monkeypatch.setenv("WEB_ADMIN_DEFAULT_PASSWORD", "TestPass123!")
    app = create_app(
        str(tmp_path / "actions.db"),
        _bot_snapshot,
        get_reaction_roles=lambda gid: {
            "ok": True,
            "mappings": [],
            "channels": [{"id": 100, "name": "#roles", "type": "text"}],
            "roles": [{"id": 300, "name": "Gamer"}],
            "emojis": [{"name": "wicked_yoda", "id": 111, "animated": False, "text": "<:wicked_yoda:111>"}],
        },
    )
    client = app.test_client()
    _login(client)

    page = client.get("/admin/reaction-roles")
    assert page.status_code == 200
    assert b'id="server-emojis"' in page.data
    assert b'label=":wicked_yoda:"' in page.data
