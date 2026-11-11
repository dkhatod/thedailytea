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
only the event start, which goes in the payload as `starts_at`. That key is
the item's **time axis** (`app.composition.itemtime`, ADR-0037): the composer
ages an event by when it happens, not by when this plugin first saw it.

Two layering rules shape this module:

- **This plugin decides which events the listing yields** (the window filter,
  the sort, the limit). **The composer decides what "over" means** — one
  constant in the composition layer, not a second copy here.
- The listing date is the *site's* wall clock. `config["timezone"]` says which
  zone that is, so `starts_at` is a truthful instant and "today" means the
  city's day, not UTC's. Absent, the wall clock is read as UTC (the documented
  fallback), so an unset zone degrades to "may be a few hours off", never to a
  wrong item id.

This module may import `app.plugins.sdk` and the standard library, nothing
else (AGENTS.md hard invariant: plugin boundary). Parsing uses the standard
library's HTMLParser; a card whose shape drifted is dropped and counted,
not fatal.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.plugins.feedparse import http_failure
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

# The schema's defaults (config.schema.json). The API materialises them when it
# creates a source, so these serve configs stored before that rule existed.
DEFAULT_WINDOW = "all"
DEFAULT_LIMIT = 50
DEFAULT_TIMEZONE = "UTC"
MAX_LIMIT = 500


def zone_of(name: str) -> ZoneInfo | None:
    """The IANA zone the listing's wall clock is written in, or None."""
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return None


def _parse_start(text: str | None, now: datetime, zone: ZoneInfo) -> datetime | None:
    """'Fri, 06 Nov • 10:00 AM' or 'Fri, 13 Nov, 2026 - 07:00 PM' -> UTC.

    The city home omits the year; the /all listing includes it. An explicit
    year is believed (a past date is a past event). Without one, take the
    current year in the site's zone; if that puts the event in the past,
    assume it rolls into next year (a recurring listing). A wrong guess costs
    one sort position, never a wrong item id.
    """
    if not text:
        return None
    m = _DATE_RE.search(text)
    month = _MONTHS.get(m.group("mon")) if m else None
    if not m or month is None:
        return None
    local_now = now.astimezone(zone)
    try:
        hour = int(m.group("h")) % 12 + _HOURS[m.group("am")]
        explicit = m.group("year") is not None
        year = int(m.group("year")) if explicit else local_now.year
        starts = datetime(
            year, month, int(m.group("day")), hour, int(m.group("m")), tzinfo=zone
        ).astimezone(UTC)
    except ValueError:
        return None
    if not explicit and starts < now - timedelta(days=1):
        try:
            starts = starts.replace(year=starts.year + 1)
        except ValueError:  # 29 February in a non-leap year
            return None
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


def extract_events(html: str, now: datetime, timezone: str = DEFAULT_TIMEZONE) -> list[Item]:
    """The `event@1` items in a rendered listing. Cards that drifted are dropped."""
    zone = zone_of(timezone) or ZoneInfo(DEFAULT_TIMEZONE)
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
        starts = _parse_start(card["date"], now, zone)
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
                    "timezone": timezone,
                },
            )
        )
    items.sort(key=lambda i: str(i["payload"].get("starts_at") or ""))
    return items


def select(
    items: list[Item],
    window: str,
    limit: int,
    now: datetime,
    timezone: str = DEFAULT_TIMEZONE,
) -> list[Item]:
    """One fetch's output: the window's events, soonest first, then the limit.

    `today` keeps the events whose start *date* is today **in the site's
    zone**: the paper is read in the city's day, not UTC's. Items without a
    parsed start are kept in `all` (a drifted date is not an excuse to drop
    the event) and dropped in `today` (the window cannot be told). An empty
    window is not an error: a quiet day is a normal answer.

    "Over" is not decided here: the composer's time axis owns that rule
    (`app.composition.itemtime`, ADR-0037), so the two cannot disagree.
    """
    def start_of(item: Item) -> str | None:
        value = item["payload"].get("starts_at")
        return value if isinstance(value, str) else None

    items = sorted(items, key=lambda i: start_of(i) or "")
    if window == "today":
        zone = zone_of(timezone) or ZoneInfo(DEFAULT_TIMEZONE)
        day = now.astimezone(zone).date()
        items = [
            i
            for i in items
            if (start := start_of(i)) is not None
            and datetime.fromisoformat(start).astimezone(zone).date() == day
        ]
    return items[:limit]


@dataclass(frozen=True)
class Config:
    """The settings this fetch will use, already validated."""

    city: str
    window: str
    limit: int
    timezone: str


def _config(config: dict[str, object]) -> Config | TypedFailure:
    """The validated config, or the typed reason it is not usable.

    An absent key takes the schema's default (a row stored before the API
    materialised defaults); a key that is *present and wrong* is a typed
    failure, never a silent guess — the failure lands in `source_runs` where
    the user can see it.
    """
    city = config.get("city")
    if not isinstance(city, str) or not city:
        return TypedFailure("schema_violation", "config.city is missing")

    window = config.get("window", DEFAULT_WINDOW)
    if not isinstance(window, str) or window not in ("all", "today"):
        return TypedFailure("schema_violation", "config.window is not all or today")

    limit = config.get("limit", DEFAULT_LIMIT)
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= MAX_LIMIT:
        return TypedFailure("schema_violation", "config.limit is out of range")

    timezone = config.get("timezone", DEFAULT_TIMEZONE)
    if not isinstance(timezone, str) or zone_of(timezone) is None:
        return TypedFailure("schema_violation", "config.timezone is not an IANA zone")

    return Config(city=city, window=window, limit=limit, timezone=timezone)


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    clean = _config(config)
    if isinstance(clean, TypedFailure):
        return clean
    page = await ctx.render(f"https://allevents.in/{clean.city}/all")
    head = page.html[:4000].lower()
    if "just a moment" in head or "cf challenge" in head or "cloudflare" in head:
        return TypedFailure("unreachable", "cloudflare challenge page")
    failure = http_failure(page.status)
    if failure is not None:
        return failure
    now = ctx.now()
    items = extract_events(page.html, now, clean.timezone)
    if not items:
        return []  # a quiet city day is a normal answer, not a parse error
    return select(items, clean.window, clean.limit, now, clean.timezone)
