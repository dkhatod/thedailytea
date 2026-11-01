"""AllEvents city plugin — first-party, operator-trusted (docs/plugins.md).

Renders one city listing, `https://allevents.in/<city>/all` (`config["city"]`),
through `ctx.render` — the site sits behind a Cloudflare wall, so `ctx.http`
cannot reach it (ADR-0036) — and returns one `event@1` item per event card.
The `/all` view is the full expanded listing; the city home view shows only
a partial set.

The listing is server-rendered HTML with a stable card shape:

    <li data-link="https://allevents.in/<city>/<slug>/<id>"
        data-eid="<id>" class="event-card event-card-link">
        ... <div class="date">Fri, 06 Nov • 10:00 AM</div>
        ... <a ...><h3>Title</h3></a>
        ... <div class="location">Venue, City</div>

`external_id` is the numeric `data-eid`, so the same event never forks
across listings. `published_at` is absent: a listing has no publish time,
only the event start, which goes in the payload.

This module may import `app.plugins.sdk` and the standard library, nothing
else (AGENTS.md hard invariant: plugin boundary). Parsing uses the standard
library's HTMLParser; a card whose shape drifted is dropped and counted,
not fatal.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser
from urllib.parse import urlsplit

from app.plugins.sdk import FetchResult, Item, TypedFailure

_DATE_RE = re.compile(
    r"(?P<dow>[A-Z][a-z]{2}),\s*(?P<day>\d{1,2})\s+(?P<mon>[A-Z][a-z]{2})"
    r"(?:,\s*(?P<year>\d{4}))?\s*[•-]\s*(?P<h>\d{1,2}):(?P<m>\d{2})\s*(?P<am>AM|PM)"
)
_MONTHS = {
    "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
    "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
}
_HOURS = {"AM": 0, "PM": 12}


def _parse_start(text: str | None, now: datetime) -> datetime | None:
    """'Fri, 06 Nov • 10:00 AM' or 'Fri, 13 Nov, 2026 - 07:00 PM' -> UTC.

    The city home omits the year; the /all listing includes it. When absent,
    take the current year; if that puts the event in the past, assume it
    rolls into next year. A wrong guess costs one sort position, never a
    wrong item id.
    """
    if not text:
        return None
    m = _DATE_RE.search(text)
    month = _MONTHS.get(m.group("mon")) if m else None
    if not m or month is None:
        return None
    try:
        hour = int(m.group("h")) % 12 + _HOURS[m.group("am")]
        year = int(m.group("year")) if m.group("year") else now.year
        starts = datetime(year, month, int(m.group("day")), hour, int(m.group("m")), tzinfo=UTC)
    except ValueError:
        return None
    if starts < now - timedelta(days=1):
        starts = starts.replace(year=starts.year + 1)
    return starts


class _CardParser(HTMLParser):
    """Collects one dict per `li.event-card[data-eid]` from the listing."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.cards: list[dict[str, str | None]] = []
        self._card: dict[str, str | None] | None = None
        self._cap: tuple[str, list[str]] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: (v or "") for k, v in attrs}
        if tag == "li":
            if "event-card" in a.get("class", "").split() and a.get("data-eid"):
                self._card = {
                    "eid": a["data-eid"].strip(),
                    "url": a.get("data-link", "").strip(),
                    "title": None,
                    "date": None,
                    "location": None,
                }
                self.cards.append(self._card)
            else:
                self._card = None
            return
        if self._card is None or self._cap is not None:
            return
        if tag == "h3":
            self._cap = ("title", [])
        elif tag == "div" and a.get("class") in ("date", "location"):
            self._cap = (a["class"], [])

    def handle_data(self, data: str) -> None:
        if self._cap is not None:
            self._cap[1].append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._cap is None or self._card is None:
            return
        key, buf = self._cap
        self._card[key] = " ".join("".join(buf).split()) or None
        self._cap = None


def _clean_url(url: str) -> str:
    """The event page without tracking query (`?ref=...`, `?af...`)."""
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}{parts.path}"


def extract_events(html: str, now: datetime) -> list[Item]:
    """The `event@1` items in a rendered listing. Cards that drifted are dropped."""
    parser = _CardParser()
    parser.feed(html)
    items: list[Item] = []
    seen: set[str] = set()
    for card in parser.cards:
        eid = card["eid"] or ""
        url = _clean_url(card["url"]) if card["url"] else ""
        title = card["title"] or ""
        if not eid or not url or not title or eid in seen:
            continue
        seen.add(eid)
        starts = _parse_start(card["date"], now)
        items.append(
            Item(
                type="event",
                schema_version=1,
                external_id=eid,
                title=title,
                url=url,
                published_at=None,
                payload={
                    "starts_at": starts.isoformat() if starts else None,
                    "date_text": card["date"],
                    "location": card["location"],
                },
            )
        )
    items.sort(key=lambda i: str(i["payload"].get("starts_at") or ""))
    return items


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    city = config.get("city")
    if not isinstance(city, str) or not city:
        return TypedFailure("schema_violation", "config.city is missing")
    url = f"https://allevents.in/{city}/all"
    page = await ctx.render(url)
    if page.status >= 400:
        return TypedFailure("unreachable", f"http {page.status}")
    if "Just a moment" in page.html[:4000]:
        return TypedFailure("unreachable", "cloudflare challenge page")
    items = extract_events(page.html, ctx.now())
    if not items:
        return TypedFailure("parse_error", "no event cards found")
    return items
