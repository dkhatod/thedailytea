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

- **This plugin decides which events the listing yields** (the past filter,
  the window filter, the sort, the limit). An event past the composer's 12 h
  grace is not emitted; `PAST_GRACE` mirrors `app.composition.itemtime` because
  a plugin may not import it, and a test asserts the two stay equal.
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

import base64
import binascii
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
_CSS_URL = re.compile(r"url\(([^)]*)\)", re.IGNORECASE)
_NATIVE_SIZE = re.compile(r"-w(\d{2,5})-h(\d{2,5})")
_URL_EXTENSION = re.compile(r"\.[A-Za-z0-9]+$")
_MIN_BANNER_PX = 64

# A mirror of app.composition.itemtime.ITEM_TIME_GRACE (ADR-0037). The plugin
# boundary forbids importing that module; test_past_grace_matches_the_composers_constant
# is the guard against drift. Never raise this without the composer's owner.
PAST_GRACE = timedelta(hours=12)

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


def _has_class(attrs: dict[str, str], prefix: str) -> bool:
    """A class *token* equals or starts with the prefix; exact strings drift."""
    return any(
        name == prefix or name.startswith(prefix)
        for name in attrs.get("class", "").split()
    )


def _positive_int(value: object, minimum: int = 1) -> int | None:
    """A stated integer at or above ``minimum``, never a guessed dimension."""
    if isinstance(value, bool):
        return None
    try:
        number = int(str(value))
    except (TypeError, ValueError):
        return None
    return number if number >= minimum else None


def _native_size(url: str) -> tuple[int, int] | None:
    """The original asset size encoded in a CDN URL, if the page states one.

    The `rs:fill:500:250` transform is the rendered box, not the native size.
    The base64 segment carries the source filename (`…-w1200-h675-…`), so read
    that instead. A failed decode leaves size absent, never guessed.
    """
    for segment in urlsplit(url).path.split("/"):
        if len(segment) < 30:
            continue
        # The CDN appends `.avif` to some encoded names and not to others;
        # padding depends on whether that suffix is present.
        variants = (segment, _URL_EXTENSION.sub("", segment))
        for variant in variants:
            padded = variant + "=" * (-len(variant) % 4)
            for candidate in (padded, padded.replace("-", "+").replace("_", "/")):
                try:
                    raw = base64.b64decode(candidate, validate=False).decode(
                        "utf-8", errors="ignore"
                    )
                except (binascii.Error, ValueError):
                    continue
                match = _NATIVE_SIZE.search(raw)
                if match is not None:
                    return int(match.group(1)), int(match.group(2))
    return None


def _css_url(style: str) -> str | None:
    match = _CSS_URL.search(style)
    return match.group(1).strip().strip("'\"") if match is not None else None


def _split_location(line: str) -> tuple[str | None, str | None]:
    """Venue and address from a stated separator; no separator, no address."""
    match = re.search(r"\s+(?:-|\u2013|\u2014|\||\u00b7)\s+|,", line)
    if match is None:
        return (line or None), None
    venue = line[: match.start()].strip()
    address = line[match.end() :].strip()
    return (venue or None), (address or None)


class _CardParser(HTMLParser):
    """Collects one dict per `li.event-card[data-eid]` from the listing.

    Every match is on a class *token* prefix, because the live card has already
    moved from `location` to `location dotdotted`, and image banners move
    between `img`, `data-src` and CSS. The first usable candidate wins.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.cards: list[dict[str, object]] = []
        self._card: dict[str, object] | None = None
        self._cap: tuple[str, str, list[str]] | None = None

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
                    "image_url": None,
                    "image_width": None,
                    "image_height": None,
                    "price": None,
                }
                self.cards.append(self._card)
            else:
                self._card = None
            return
        if self._card is None:
            return
        if self._cap is None and (
            _has_class(a, "banner") or (tag == "img" and not self._is_icon(a))
        ):
            self._capture_image(a)
        if self._cap is not None:
            return
        if tag == "h3":
            self._cap = ("title", tag, [])
        elif tag == "div" and _has_class(a, "date"):
            self._cap = ("date", tag, [])
        elif tag == "div" and _has_class(a, "location"):
            self._cap = ("location", tag, [])
        elif tag == "div" and _has_class(a, "price"):
            self._cap = ("price", tag, [])

    @staticmethod
    def _is_icon(a: dict[str, str]) -> bool:
        classes = a.get("class", "").split()
        if any(name.startswith(("avatar", "label", "icon")) for name in classes):
            return True
        wide = _positive_int(a.get("width"))
        tall = _positive_int(a.get("height"))
        return bool(
            wide and tall and (wide < _MIN_BANNER_PX or tall < _MIN_BANNER_PX)
        )

    def _capture_image(self, a: dict[str, str]) -> None:
        if self._card is None or self._card.get("image_url"):
            return
        url = a.get("data-src") or a.get("src") or a.get("data-original")
        if not url:
            url = _css_url(a.get("style", ""))
        if not url:
            return
        wide = _positive_int(a.get("width"))
        tall = _positive_int(a.get("height"))
        if not (wide and tall):
            native = _native_size(url)
            if native is not None:
                wide, tall = native
        self._card["image_url"] = url
        self._card["image_width"] = wide
        self._card["image_height"] = tall

    def handle_data(self, data: str) -> None:
        if self._cap is not None:
            self._cap[2].append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._cap is None or self._card is None:
            return
        key, cap_tag, buf = self._cap
        if tag != cap_tag:
            return
        value = " ".join("".join(buf).split()) or None
        # An empty price-container is chrome; it never clears a stated price.
        if value is not None or key != "price":
            self._card[key] = value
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
        eid = str(card["eid"] or "")
        url = _clean_url(str(card["url"])) if card["url"] else ""
        title = str(card["title"] or "")
        if not eid or not url or not title or eid in seen:
            continue
        seen.add(eid)
        starts = _parse_start(
            str(card["date"]) if card["date"] else None, now, zone
        )
        payload: dict[str, object] = {
            "starts_at": starts.isoformat() if starts else None,
            "date_text": card["date"],
            "location": card["location"],
            "timezone": timezone,
        }
        location = str(card["location"]) if card["location"] else None
        if location:
            venue, address = _split_location(location)
            if venue:
                payload["venue"] = venue
            if address:
                payload["address"] = address
        image_url = card["image_url"]
        if isinstance(image_url, str) and image_url:
            image: dict[str, object] = {"url": image_url}
            wide, tall = card["image_width"], card["image_height"]
            if isinstance(wide, int) and isinstance(tall, int):
                image["width"], image["height"] = wide, tall
            payload["image"] = image
        price = str(card["price"]) if card["price"] else None
        if price:
            payload["price"] = price
        items.append(
            Item(
                type="event",
                schema_version=1,
                external_id=eid,
                title=title,
                url=url,
                published_at=None,
                payload=payload,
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

    "Over" is decided here for the fetch: an event past the composer's grace
    is never emitted (ADR-0037). A start that cannot be parsed is not called
    past; the composer still ages what reaches it by the same 12 h rule.
    """
    def start_of(item: Item) -> str | None:
        value = item["payload"].get("starts_at")
        return value if isinstance(value, str) else None

    def over(item: Item) -> bool:
        value = start_of(item)
        if value is None:
            return False
        try:
            started = datetime.fromisoformat(value)
        except ValueError:
            return False
        return started < now - PAST_GRACE

    items = sorted(items, key=lambda i: start_of(i) or "")
    items = [item for item in items if not over(item)]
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
