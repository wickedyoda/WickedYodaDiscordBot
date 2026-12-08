# Reaction Roles

Members give themselves a role by reacting to a message; removing the reaction
removes the role. Everything is managed from **Admin → Reaction Roles**
(`/admin/reaction-roles`). No bot restart is needed — the web admin and the
reaction handler read the same table.

## Requirements

- The bot needs **Manage Roles** in the server.
- The bot's highest role must sit **above** every role it hands out. Discord
  enforces this; the web form refuses to save a mapping that would fail.
- Roles managed by an integration (booster, bot roles) cannot be assigned, and
  `@everyone` is never assignable.
- The bot must be able to read the channel and the message.

## Two ways to create a mapping

### 1. Post a new role menu (recommended)

Fill in the channel, an optional title and description, then up to 20
emoji/role rows. On submit the bot:

1. posts an embed listing each emoji and role,
2. adds every reaction to that message,
3. saves the mapping rows against the new message ID.

The result is a self-contained menu; nothing else to configure.

### 2. Attach a role to an existing message

Enter the channel, the message ID, the emoji and the role. The bot fetches the
message first — a typo or the wrong channel is rejected rather than saved as a
mapping that could never fire. Add one emoji per role; the same emoji cannot be
mapped twice on one message.

## Managing mappings

The table lists every mapping with its message (linked to Discord), channel,
emoji, role and status.

- **Pause** keeps the mapping but stops it firing — useful while editing a
  menu. **Activate** restores it.
- **Delete** removes the mapping. Existing role holders keep the role; the
  mapping only controls future reactions.
- Deleting the Discord message removes its mappings automatically.

Status values are `active`, `paused` and `disabled`. Only `active` mappings
respond to reactions.

## Behaviour details

- Bot reactions are ignored, so the bot's own setup reactions never grant roles.
- Only guilds the bot manages are handled; DMs and unmanaged guilds are ignored.
- A member who already holds the role is left alone (no duplicate add).
- Missing permissions are logged as a warning and never crash the event loop.
- Emoji are keyed as `unicode:<char>` or `custom:<id>`, so renaming a custom
  emoji does not break its mapping.

## Data

Mappings live in the action database (`reaction_roles` table), keyed by
`(guild_id, message_id, emoji_key)`. They contain IDs only — no message content
and no member data. Audit entries record the web operator as a pseudonymous
label, never an email address.

## Troubleshooting

| Symptom | Cause |
|---|---|
| Reaction does nothing | Mapping paused/disabled, or the emoji key differs (custom vs unicode) |
| "The role must sit below the bot's highest role" | Move the bot's role above the target role in Server Settings → Roles |
| "No message with that ID exists in the selected channel" | Wrong message ID, wrong channel, or the bot cannot read the channel |
| Role granted but not visible | Channel permission overwrites hide it; the role itself was assigned |
