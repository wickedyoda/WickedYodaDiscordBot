# Changelog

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
