"""Shared Discord card layout for game-data responses.

Every game lookup renders the same way: one heading with the name, a subtitle
line of key facts, short labelled sections separated by blank lines, bullet
lists once a field has more than a couple of entries, and a dim ``-#`` footer
for the attribution. Short value lists are packed three to a line so Discord's
soft wrap never splits a label from its value.

Pure strings — no Discord import — so the layout is unit-testable.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

PER_LINE = 3


def heading(name: str, subtitle: str = "", *, emoji: str = "", level: int = 2) -> str:
    hashes = "#" * max(1, min(level, 3))
    title = f"{hashes} {emoji} **{name}**" if emoji else f"{hashes} **{name}**"
    return f"{title}\n{subtitle}" if subtitle else title


def section(title: str, body: str) -> str:
    return f"**{title}**\n{body}"


def chunked(items: Sequence[object], *, per_line: int = PER_LINE, sep: str = " · ") -> str:
    """Pack short values into balanced lines (three to a line by default)."""
    values = [str(item) for item in items if item is not None and str(item).strip()]
    lines = [sep.join(values[index : index + per_line]) for index in range(0, len(values), per_line)]
    return "\n".join(lines)


def bullets(items: Iterable[object], *, limit: int = 8, overflow_label: str = "more") -> str:
    values = [str(item) for item in items]
    lines = [f"• {value}" for value in values[:limit]]
    if len(values) > limit:
        lines.append(f"-# …and {len(values) - limit} {overflow_label}")
    return "\n".join(lines)


def quote(text: str) -> str:
    return f"> {text}" if text else ""


def footer(text: str) -> str:
    return f"-# {text}"


def card(blocks: Iterable[str]) -> str:
    """Join rendered blocks with the blank line Discord needs between sections."""
    return "\n\n".join(block for block in blocks if block)


def compose(blocks: Iterable[str], footer_text: str = "", limit: int = 1950) -> str:
    """Join the blocks and keep the dim footer intact even when the body is long."""
    body = card(blocks)
    tail = footer(footer_text) if footer_text else ""
    if not tail:
        return body[:limit]
    budget = max(200, limit - len(tail) - 2)
    if len(body) > budget:
        body = body[: budget - 1].rstrip() + "…"
    return f"{body}\n\n{tail}"[:limit]


def clip(text: str, limit: int = 320) -> str:
    cleaned = " ".join(str(text or "").split())
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: max(0, limit - 1)].rstrip() + "…"
