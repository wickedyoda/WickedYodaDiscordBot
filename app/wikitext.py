"""Shared wikitext parsing and MediaWiki API client.

Used by every wiki-backed game database (Once Human, Rainbow 6 Siege, GTA V,
Skyrim, ARK, R.E.P.O., Civ VI). Pure stdlib so it is unit-testable and can run
inside the bot loop's worker threads.
"""

from __future__ import annotations

import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable

USER_AGENT = "WickedYodaBot/1.0 (+https://github.com/wickedyoda/WickedYodaDiscordBot)"
HTTP_TIMEOUT_SECONDS = 40
REQUEST_DELAY_SECONDS = 0.2

_INFobox = re.compile(r"\{\{\s*infobox\s+([a-z0-9_ -]+?)\s*(\|.*?)\n\}\}", re.I | re.S)
_TEMPLATE = re.compile(r"\{\{[^{}]*\}\}")
_TABLE_ROW = re.compile(r"^\s*(\{\||\!\||\|-)", re.M)
_MARKUP = [
    (re.compile(r"<!--.*?-->", re.S), ""),
    (re.compile(r"\[\[(?:File|Image|Media):[^\]]*\]\]", re.I), ""),
    (re.compile(r"<ref[^>]*>.*?</ref>", re.S), ""),
    (re.compile(r"<ref[^>]*/>"), ""),
    (re.compile(r"<br\s*/?>", re.I), " "),
    (re.compile(r"</?[a-z][^>]*>", re.I), ""),
    (re.compile(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]"), lambda m: m.group(1)),
    (re.compile(r"\[https?://\S+\s+([^\]]+)\]"), lambda m: m.group(1)),
    (re.compile(r"'''?"), ""),
    (re.compile(r"__\w+__"), ""),
    (re.compile(r"^\s*:?\s*#", re.M), ""),
    (re.compile(r"'''''"), ""),
]


_LOW_QUALITY = re.compile(
    r"^(note |this page is a disambig|this article is about|you may be looking for|for other uses|"
    r"the is a |the is an |as of |for further information|see also)"
    r"|\?\?\?|\bTBA\b",
    re.I,
)


def template_spans(text: str) -> list[tuple[int, int]]:
    """``(start, end)`` spans of every top-level ``{{...}}`` template in ``text``."""
    spans: list[tuple[int, int]] = []
    i = 0
    length = len(text)
    while True:
        start = text.find("{{", i)
        if start == -1:
            return spans
        depth = 0
        j = start
        while j < length:
            if text.startswith("{{", j):
                depth += 1
                j += 2
            elif text.startswith("}}", j):
                depth -= 1
                j += 2
                if depth == 0:
                    break
            else:
                j += 1
        if depth != 0:
            return spans
        spans.append((start, j))
        i = j


def parse_params(body: str) -> list[str]:
    """Split a template body on top-level ``|`` (ignoring pipes inside nested braces/links)."""
    parts: list[str] = []
    depth = 0
    buf: list[str] = []
    i = 0
    length = len(body)
    while i < length:
        pair = body[i : i + 2]
        if pair in ("{{", "[["):
            depth += 1
            buf.append(pair)
            i += 2
            continue
        if pair in ("}}", "]]"):
            depth = max(0, depth - 1)
            buf.append(pair)
            i += 2
            continue
        char = body[i]
        if char == "|" and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(char)
        i += 1
    parts.append("".join(buf))
    return parts


def normalize_name(text: str | None) -> str:
    """Lower-case, drop punctuation noise, collapse whitespace."""
    if not text:
        return ""
    value = str(text).casefold()
    value = value.replace("&", " and ")
    value = re.sub(r"['’]", "", value)
    value = re.sub(r"[^0-9a-z ]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def _clip(text: str | None, limit: int = 240) -> str:
    clean = re.sub(r"\s+", " ", str(text or "")).strip()
    return clean if len(clean) <= limit else clean[: max(0, limit - 1)].rstrip() + "…"


def strip_markup(text: str) -> str:
    """Reduce wikitext to readable prose (templates and tables removed)."""
    out = str(text or "")
    while _TEMPLATE.search(out):
        shorter = _TEMPLATE.sub(" ", out)
        if shorter == out:
            break
        out = shorter
    out = re.sub(r"\{\{.*?\}\}", " ", out, flags=re.S)
    for pattern, repl in _MARKUP:
        out = pattern.sub(repl, out)
    out = _TABLE_ROW.sub(" ", out)
    out = re.sub(r"^\s*[|=]\s*", " ", out, flags=re.M)
    out = html.unescape(out)
    out = re.sub(r"\b\d+px\b\|?", " ", out)
    return re.sub(r"[ \t]+", " ", out).strip()


def parse_infobox(wikitext: str) -> tuple[str, dict[str, str]]:
    """Return ``(template_name, fields)`` for the first infobox in the page."""
    match = _INFobox.search(str(wikitext or ""))
    if not match:
        return "", {}
    name = re.sub(r"\s+", " ", match.group(1)).strip().lower()
    body = match.group(2)
    fields: dict[str, str] = {}
    # Parameters are line-oriented: "| key = value". Values may span lines until the next top-level "|".
    for chunk in re.split(r"\n\s*\|", body):
        key, sep, value = chunk.partition("=")
        if not sep:
            continue
        key = key.strip().lstrip("|").strip().lower()
        clean = strip_markup(value)
        clean = re.sub(r"\{\{PAGENAME.*?\}\}", "", clean).strip()
        if key and key not in fields:
            fields[key] = clean
    return name, fields


def extract_summary(wikitext: str, limit: int = 420) -> str:
    """First real prose paragraph of the article, stripped of markup."""
    text = str(wikitext or "")
    # Drop HTML comments (editing notes often sit right after the infobox header).
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    # Drop the infobox and leading hatnotes/templates entirely.
    text = _INFobox.sub("\n", text, count=1)
    for raw_block in re.split(r"\n\s*==+[^=\n]+==+\s*\n", text):
        for line in raw_block.split("\n"):
            stripped = line.strip()
            if not stripped or stripped.startswith(("{{", "[[File", "|", "!", "{|", "*", "#", ";", "==")):
                continue
            prose = strip_markup(stripped)
            if len(prose) < 40 or _LOW_QUALITY.search(prose):
                continue
            return _clip(prose, limit)
    return ""


class MediaWikiClient:
    """Tiny MediaWiki API client with retry and polite pacing."""

    def __init__(self, api_url: str = "", *, fetcher: Callable[[dict], dict] | None = None) -> None:
        self.api_url = api_url
        self._fetcher = fetcher or self._request
        self._last_call = 0.0

    def _request(self, params: dict) -> dict:
        if not self.api_url:
            raise RuntimeError("MediaWikiClient needs an api_url")
        query = dict(params, format="json")
        url = self.api_url + "?" + urllib.parse.urlencode(query)
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        last_error: Exception | None = None
        for attempt in range(3):
            wait = REQUEST_DELAY_SECONDS - (time.time() - self._last_call)
            if wait > 0:
                time.sleep(wait)
            try:
                with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_SECONDS) as response:  # nosec B310
                    payload = json.loads(response.read().decode("utf-8"))
                self._last_call = time.time()
                if isinstance(payload, dict):
                    return payload
                last_error = ValueError("API returned a non-object payload")
            except (urllib.error.URLError, OSError, ValueError, json.JSONDecodeError) as exc:
                last_error = exc
                self._last_call = time.time()
                time.sleep(1.5 * (attempt + 1))
        raise RuntimeError(f"wiki request failed: {last_error}")

    def paginate(self, params: dict, list_key: str, field: str = "title", cap: int = 6000) -> list[str]:
        values: list[str] = []
        page = dict(params)
        while True:
            data = self._fetcher(page)
            for row in data.get("query", {}).get(list_key, []):
                title = row.get(field)
                if title:
                    values.append(str(title))
                if len(values) >= cap:
                    return values
            cont = data.get("continue")
            if not cont:
                return values
            page = {**page, **cont}

    def upstream_marker(self) -> str:
        """Newest content revision on the wiki — cheap probe, no page bodies."""
        try:
            data = self._fetcher(
                {
                    "action": "query",
                    "list": "recentchanges",
                    "rcnamespace": "0",
                    "rctype": "revision",
                    "rclimit": "1",
                    "rcprop": "timestamp",
                }
            )
        except Exception:  # noqa: BLE001 - a failed probe just means "unknown"
            return ""
        rows = data.get("query", {}).get("recentchanges", [])
        return str(rows[0].get("timestamp") or "") if rows else ""

    def imageinfo(self, file_names: list[str], *, width: int = 128) -> dict[str, dict]:
        """Thumbnail info for a batch of wiki image names, keyed by ``normalize_name('File:'+name)``.

        Values carry ``url`` (full size), ``thumburl`` (width-scaled rendition),
        ``width`` and ``size``. Missing or unreadable files are omitted.
        """
        names = [str(name).strip() for name in file_names if str(name).strip()]
        if not names:
            return {}
        data = self._fetcher(
            {
                "action": "query",
                "titles": "|".join(f"File:{name}" for name in names),
                "prop": "imageinfo",
                "iiprop": "url|size",
                "iiurlwidth": str(int(width)),
                "redirects": "1",
            }
        )
        out: dict[str, dict] = {}
        for page in data.get("query", {}).get("pages", {}).values():
            if "missing" in page:
                continue
            infos = page.get("imageinfo") or []
            if not infos:
                continue
            info = infos[0]
            key = normalize_name(str(page.get("title") or ""))
            if not key:
                continue
            out[key] = {
                "url": str(info.get("url") or ""),
                "thumburl": str(info.get("thumburl") or ""),
                "width": int(info.get("thumbwidth") or 0),
                "size": int(info.get("size") or 0),
            }
        return out

    def pages(self, titles: list[str]) -> dict[str, dict]:
        """Fetch revision content for a batch of titles; returns ``{title: record}``."""
        out: dict[str, dict] = {}
        if not titles:
            return out
        data = self._fetcher(
            {
                "action": "query",
                "titles": "|".join(titles),
                "prop": "revisions",
                "rvprop": "content|timestamp",
                "rvslots": "main",
                "redirects": "1",
            }
        )
        query = data.get("query", {})
        # MediaWiki keys the page map by page id, so index the records by title instead.
        by_norm = {normalize_name(str(page.get("title") or "")): page for page in query.get("pages", {}).values()}
        for step in query.get("normalized", []) + query.get("redirects", []):
            origin = normalize_name(str(step.get("from", "")))
            target = by_norm.get(normalize_name(str(step.get("to", ""))))
            if origin and target is not None:
                by_norm[origin] = target
        for title in titles:
            page = by_norm.get(normalize_name(title))
            if not page or "missing" in page:
                continue
            revisions = page.get("revisions") or []
            if not revisions:
                continue
            revision = revisions[0]
            content = (revision.get("slots") or {}).get("main", {}).get("*", "")
            if not content:
                continue
            out[str(page.get("title") or title)] = {
                "wikitext": content,
                "revision": str(revision.get("timestamp") or ""),
                "pageid": page.get("pageid"),
            }
        return out
