"""AniList plugin: first-party, operator-trusted (docs/plugins.md, docs/plugins.md).

Follows one public AniList user (`config["username"]`) through AniList's
public GraphQL API, `POST https://graphql.anilist.co`, which needs no key.
Three parts, each turned on by a setting:

- **New episodes** (`new_episodes`): episodes that aired in the last 7 days,
  for the shows on the user's Watching (or Rewatching) list. One `article@1`
  item per episode, published when it aired.
- **Coming up** (`upcoming_days`): episodes of the same shows that air in the
  next days, as one "Coming up on your list" listings box per day
  (`article@1`, published at the start of the reader's day). Not one item per
  episode: the front page ranks newest first, and an item timed by when it
  airs would outrank all of today's news.
- **Trending** (`trending_anime`, `trending_manga`): the titles AniList ranks
  as trending, one `article@1` item each. AniList has no chapter release
  dates, so manga appears only here.

Adult titles are always left out. Only parts that are turned on are asked
for, and the whole fetch is at most about seven small requests (AniList
allows 30 a minute).

A problem reading the user's list (a private or unknown profile, a rate
limit) fails the run, so the source shows it. A trending query that fails
while the episodes came through keeps the episodes.

This module may import `app.plugins.*` (the SDK) and the standard library,
nothing else (AGENTS.md hard invariant: plugin boundary).
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.plugins.feedparse import html_to_blocks, http_failure
from app.plugins.sdk import FetchResult, Item, TypedFailure

API_URL = "https://graphql.anilist.co"

# "New episodes" looks back this far: one paper week.
NEW_EPISODE_DAYS = 7
MAX_UPCOMING_DAYS = 14
MAX_TRENDING = 25
# Airing schedules come 50 to a page; four pages cover any real Watching list
# for a fortnight, and keep the fetch inside AniList's rate limit.
PAGE_SIZE = 50
MAX_PAGES = 4
_SUMMARY_MAX = 500

DEFAULTS: dict[str, object] = {
    "new_episodes": True,
    "upcoming_days": 7,
    "trending_anime": True,
    "trending_manga": False,
    "trending_limit": 10,
    "timezone": "UTC",
}

_USERNAME = re.compile(r"^[a-z0-9_-]{1,20}$")
# AniList ends many descriptions with a credit line: "(Source: WEBTOON)".
_SOURCE_CREDIT = re.compile(r"^\(\s*source:.*\)$", re.IGNORECASE)
_HEX_COLOR = re.compile(r"^#?[0-9a-fA-F]{6}$")
# Only these relations can supply art for a show with no banner of its own.
# Eight is enough for a chain of them and keeps the item payload bounded.
_ART_RELATIONS = frozenset({"PARENT", "PREQUEL", "SEQUEL", "SOURCE"})
MAX_ART_RELATIONS = 8

LIST_QUERY = """
query ($user: String) {
  MediaListCollection(userName: $user, type: ANIME, status_in: [CURRENT, REPEATING]) {
    lists { entries { progress media { id isAdult } } }
  }
}
"""

AIRING_QUERY = """
query ($ids: [Int], $from: Int, $to: Int, $page: Int) {
  Page(page: $page, perPage: 50) {
    pageInfo { hasNextPage }
    airingSchedules(
      mediaId_in: $ids, airingAt_greater: $from, airingAt_lesser: $to, sort: TIME
    ) {
      episode
      airingAt
      media {
        id isAdult episodes siteUrl title { english romaji native }
        coverImage { large color }
        bannerImage
        relations { edges { relationType node { id title { english romaji } } } }
        # The studio is the source's own statement: `isMain` is what makes the name a
        # fact. An unfiltered list is every committee member in an undocumented order.
        studios(isMain: true) { nodes { id name isAnimationStudio } }
        season
        seasonYear
        nextAiringEpisode { episode airingAt }
      }
    }
  }
}
"""

TRENDING_QUERY = """
query ($type: MediaType, $perPage: Int) {
  Page(perPage: $perPage) {
    media(sort: TRENDING_DESC, type: $type, isAdult: false) {
      id
      isAdult
      siteUrl
      title { english romaji native }
      coverImage { large extraLarge color }
      bannerImage
      studios(isMain: true) { nodes { name isAnimationStudio } }
      season
      seasonYear
      nextAiringEpisode { episode airingAt }
      description(asHtml: true)
    }
  }
}
"""

#: A stored version is append-only, so a key this plugin began writing later is absent from
#: every older version for ever. This query answers those keys for the media those versions
#: name, and nothing else: the same art statement `art_of` writes for a fetch.
RESTATE_QUERY = """
query ($ids: [Int]) {
  Page(perPage: 50) {
    media(id_in: $ids, type: ANIME) {
      id
      isAdult
      title { english romaji native }
      coverImage { large extraLarge color }
      bannerImage
      studios(isMain: true) { nodes { id name isAnimationStudio } }
      season
      seasonYear
      nextAiringEpisode { episode airingAt }
      relations { edges { relationType node { id title { english romaji } } } }
    }
  }
}
"""

#: How many media one re-fetch page asks about: the source's own page size, so a re-fetch of
#: 200 versions costs four requests and the policy's cap bounds them (`facts/predates.json`).
RESTATE_PAGE = 50


@dataclass(frozen=True)
class Config:
    """The settings this fetch will use, already validated."""

    username: str
    new_episodes: bool
    upcoming_days: int
    trending_anime: bool
    trending_manga: bool
    trending_limit: int
    zone: ZoneInfo

    @property
    def wants_episodes(self) -> bool:
        return self.new_episodes or self.upcoming_days > 0


def _config(config: dict[str, object]) -> Config | TypedFailure:
    """The validated config, or the typed reason it is not usable.

    An absent key takes the schema's default; a key that is present and wrong
    is a typed failure, never a silent guess (as in `all_events`).
    """
    username = config.get("username")
    if not isinstance(username, str) or not _USERNAME.match(username):
        return TypedFailure("schema_violation", "config.username is missing or not a username")
    values = {key: config.get(key, default) for key, default in DEFAULTS.items()}
    for key in ("new_episodes", "trending_anime", "trending_manga"):
        if not isinstance(values[key], bool):
            return TypedFailure("schema_violation", f"config.{key} is not true or false")
    upcoming = _int_in(values["upcoming_days"], 0, MAX_UPCOMING_DAYS)
    if upcoming is None:
        return TypedFailure("schema_violation", "config.upcoming_days is out of range")
    limit = _int_in(values["trending_limit"], 1, MAX_TRENDING)
    if limit is None:
        return TypedFailure("schema_violation", "config.trending_limit is out of range")
    zone = _zone(values["timezone"])
    if zone is None:
        return TypedFailure("schema_violation", "config.timezone is not an IANA zone")
    return Config(
        username=username,
        new_episodes=bool(values["new_episodes"]),
        upcoming_days=upcoming,
        trending_anime=bool(values["trending_anime"]),
        trending_manga=bool(values["trending_manga"]),
        trending_limit=limit,
        zone=zone,
    )


def _int_in(value: object, low: int, high: int) -> int | None:
    """`value` when it is a whole number in `low..high` (a bool is not), else `None`."""
    if isinstance(value, int) and not isinstance(value, bool) and low <= value <= high:
        return value
    return None


def _zone(name: object) -> ZoneInfo | None:
    if not isinstance(name, str) or not name:
        return None
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return None


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    clean = _config(config)
    if isinstance(clean, TypedFailure):
        return clean
    now = ctx.now()
    items: list[Item] = []

    if clean.wants_episodes:
        episodes = await _episodes(ctx, clean, now)
        if isinstance(episodes, TypedFailure):
            return episodes  # the user's own list: a problem here must show
        items.extend(episodes)

    kinds = [
        kind
        for kind, on in (("ANIME", clean.trending_anime), ("MANGA", clean.trending_manga))
        if on
    ]
    failures: list[TypedFailure] = []
    for kind in kinds:
        trending = await _trending(ctx, kind, clean.trending_limit)
        if isinstance(trending, TypedFailure):
            failures.append(trending)
        else:
            items.extend(trending)
    if failures and not clean.wants_episodes and len(failures) == len(kinds):
        return failures[0]  # nothing that was asked for came through
    return items


# --- AniList requests ----------------------------------------------------------


async def _query(ctx, query: str, variables: dict[str, object]) -> dict | TypedFailure:
    """One GraphQL request: its `data`, or the typed reason there is none.

    AniList answers a private or unknown user with HTTP 404 *and* a GraphQL
    error saying which, so the body is read before the status.
    """
    response = await ctx.http.post(
        API_URL,
        json={"query": query, "variables": variables},
        headers={"Accept": "application/json"},
    )
    if response.status_code == 429:
        return TypedFailure("rate_limited", "http 429")
    try:
        document = json.loads(response.content)
    except ValueError:
        document = None
    if isinstance(document, dict):
        failure = _graphql_failure(document.get("errors"))
        if failure is not None:
            return failure
    status = http_failure(response.status_code)
    if status is not None:
        return status
    data = document.get("data") if isinstance(document, dict) else None
    if not isinstance(data, dict):
        return TypedFailure("parse_error", "anilist answer has no data")
    return data


def _graphql_failure(errors: object) -> TypedFailure | None:
    if not isinstance(errors, list) or not errors:
        return None
    messages = [str(e.get("message", "")) for e in errors if isinstance(e, dict)]
    statuses = [e.get("status") for e in errors if isinstance(e, dict)]
    if any(m.strip().lower() == "private user" for m in messages):
        return TypedFailure("auth_required", "anilist profile is private")
    if 429 in statuses:
        return TypedFailure("rate_limited", "anilist rate limit")
    if 404 in statuses or any(m.strip().lower().startswith("not found") for m in messages):
        return TypedFailure("not_found", "anilist user not found")
    return TypedFailure("parse_error", "anilist refused the query")


# --- Episodes ------------------------------------------------------------------


@dataclass(frozen=True)
class Airing:
    """One usable airing-schedule row."""

    media_id: int
    show: str
    site_url: str
    episode: int
    total: int | None
    airs: datetime
    image: dict[str, object] | None
    media: dict[str, object]
    banner: str | None
    titles: dict[str, str]
    cover_color: str | None
    relations: list[dict[str, object]]
    studios: list[dict[str, object]]


async def _episodes(ctx, config: Config, now: datetime) -> list[Item] | TypedFailure:
    data = await _query(ctx, LIST_QUERY, {"user": config.username})
    if isinstance(data, TypedFailure):
        return data
    progress = watching(data)
    if progress is None:
        return TypedFailure("parse_error", "anilist list has an unexpected shape")
    if not progress:
        return []

    start = now - timedelta(days=NEW_EPISODE_DAYS) if config.new_episodes else now
    end = now + timedelta(days=config.upcoming_days)
    rows: list[dict] = []
    for page in range(1, MAX_PAGES + 1):
        data = await _query(
            ctx,
            AIRING_QUERY,
            {
                "ids": sorted(progress),
                "from": int(start.timestamp()),
                "to": int(end.timestamp()),
                "page": page,
            },
        )
        if isinstance(data, TypedFailure):
            return data
        block = data.get("Page")
        if not isinstance(block, dict) or not isinstance(block.get("airingSchedules"), list):
            return TypedFailure("parse_error", "anilist schedule has an unexpected shape")
        rows.extend(s for s in block["airingSchedules"] if isinstance(s, dict))
        info = block.get("pageInfo")
        if not (isinstance(info, dict) and info.get("hasNextPage") is True):
            break

    airings: dict[tuple[int, int], Airing] = {}
    for row in rows:
        airing = airing_of(row)
        if airing is not None:
            airings.setdefault((airing.media_id, airing.episode), airing)
    ordered = sorted(airings.values(), key=lambda a: (a.airs, a.show))
    aired = [a for a in ordered if a.airs <= now]
    coming = [a for a in ordered if a.airs > now]

    items: list[Item] = []
    if config.new_episodes:
        items.extend(episode_item(a, progress.get(a.media_id, 0), config.zone) for a in aired)
    if config.upcoming_days > 0 and coming:
        items.append(schedule_item(coming, config, now))
    return items


def watching(data: dict) -> dict[int, int] | None:
    """`media id -> episodes watched` for the non-adult shows on the list.

    `None` when the answer does not have the expected shape.
    """
    collection = data.get("MediaListCollection")
    if not isinstance(collection, dict) or not isinstance(collection.get("lists"), list):
        return None
    progress: dict[int, int] = {}
    for group in collection["lists"]:
        entries = group.get("entries") if isinstance(group, dict) else None
        for entry in entries if isinstance(entries, list) else []:
            media = entry.get("media") if isinstance(entry, dict) else None
            if not isinstance(media, dict) or media.get("isAdult") is not False:
                continue
            media_id = media.get("id")
            if isinstance(media_id, int):
                watched = entry.get("progress")
                progress[media_id] = watched if isinstance(watched, int) else 0
    return progress


def airing_of(row: dict) -> Airing | None:
    """A schedule row as an `Airing`, or `None` when it is unusable or adult."""
    media = row.get("media")
    if not isinstance(media, dict) or media.get("isAdult") is not False:
        return None
    media_id = media.get("id")
    episode = _int_in(row.get("episode"), 1, 100_000)
    airing_at = row.get("airingAt")
    if not isinstance(media_id, int) or episode is None:
        return None
    if not isinstance(airing_at, int) or isinstance(airing_at, bool):
        return None
    show = title_of(media)
    url = media.get("siteUrl")
    if not show or not isinstance(url, str) or not url.startswith("https://anilist.co/"):
        return None
    total = media.get("episodes")
    return Airing(
        media_id=media_id,
        show=show,
        site_url=url,
        episode=episode,
        total=total if isinstance(total, int) and total > 0 else None,
        airs=datetime.fromtimestamp(airing_at, tz=UTC),
        image=cover_of(media, show),
        media=media,
        banner=banner_of(media),
        titles=titles_of(media),
        cover_color=color_of(media),
        relations=relations_of(media),
        studios=studios_of(media),
    )


def _when(moment: datetime, zone: ZoneInfo) -> str:
    return moment.astimezone(zone).strftime("%a %d %b · %H:%M")


def episode_item(airing: Airing, watched: int, zone: ZoneInfo) -> Item:
    """An episode that has aired, as `article@1` published when it aired."""
    of_total = f" of {airing.total}" if airing.total else ""
    title = f"{airing.show}: Episode {airing.episode}"
    # One address per episode: the composer hides an item whose canonical URL
    # already printed (the fragment is dropped, the query is kept), so the
    # shared show page would hide next week's episode behind this week's.
    # AniList ignores the query.
    url = f"{airing.site_url}?episode={airing.episode}"
    summary = f"Episode {airing.episode}{of_total} aired {_when(airing.airs, zone)}."
    if watched >= airing.episode:
        summary += " You're caught up."
    elif watched:
        summary += f" You've watched {watched}."
    payload: dict[str, object] = {
        "title": title,
        "url": url,
        "summary": summary,
        "published_at": airing.airs.isoformat(),
        # The same facts as numbers, so the engine can rank an episode without
        # reading the sentence above (ADR-0045 amendment, ADR-0088 §6b).
        "shape": "programme",
        "source_name": "AniList",
        "media_id": airing.media_id,
        "episode": airing.episode,
        "watched": watched,
        "aired_at": airing.airs.isoformat(),
    }
    if airing.total is not None:
        payload["of"] = airing.total
    if airing.image is not None:
        payload["image"] = airing.image
    # Additive typed facts. Today's prose and picture keys above stay as they were;
    # FormRoute will consume these instead of the sentence.
    payload.update(art_of(airing.media, airing.show))
    # The schedule row's instant wins over the media's next airing.
    payload["airs_at"] = airing.airs.isoformat()
    # The art lane's keys are additive and absent when the source gave nothing:
    # the renderer owns the parent-banner fallback, so relation ids travel here.
    if airing.banner is not None:
        payload["banner"] = airing.banner
    if airing.cover_color is not None:
        payload["cover_color"] = airing.cover_color
    if airing.relations:
        payload["relations"] = airing.relations
    if airing.studios:
        payload["studios"] = airing.studios
    return Item(
        type="article",
        schema_version=1,
        external_id=f"episode:{airing.media_id}:{airing.episode}",
        title=title,
        url=url,
        published_at=airing.airs,
        payload=payload,
    )


def schedule_item(coming: list[Airing], config: Config, now: datetime) -> Item:
    """The episodes coming up, as one `article@1` listings box for the reader's day.

    One box, not one item per episode: the front page ranks newest first, and
    an item timed by when it *airs* would outrank all of today's news. The
    box is published at the start of the reader's day, so it never outranks a
    story published later that day, and each day has its own box (its own id
    and address), so a daily paper prints today's schedule.
    """
    local = now.astimezone(config.zone)
    day = local.date().isoformat()
    published = local.replace(hour=0, minute=0, second=0, microsecond=0)
    lines = [
        f"{_when(a.airs, config.zone)} — {a.show}, episode {a.episode}"
        + (f" of {a.total}" if a.total else "")
        for a in coming
    ]
    days = config.upcoming_days
    span = "tomorrow" if days == 1 else f"the next {days} days"
    one = len(coming) == 1
    count = f"{len(coming)} episode{'' if one else 's'}"
    verb = "airs" if one else "air"
    title = "Coming up on your list"
    first = coming[0]
    url = f"https://anilist.co/user/{config.username}/animelist?coming={day}"
    # The summary says how many and which is next; the body is the listings.
    # A paragraph repeating the count printed it twice under the headline.
    body: list[dict[str, object]] = [{"kind": "list", "ordered": False, "items": lines}]
    return Item(
        type="article",
        schema_version=1,
        external_id=f"schedule:{day}",
        title=title,
        url=url,
        published_at=published,
        payload={
            "title": title,
            "url": url,
            "summary": f"{count} {verb} in {span}. Next: {first.show}, episode {first.episode},"
            f" {_when(first.airs, config.zone)}.",
            "body": body,
            "published_at": published.isoformat(),
            # Additive declaration: the facts adapter decides whether the rows
            # are eligible. This prose box prints exactly as before today.
            "shape": "programme",
            "next": [_next_row(a) for a in coming],
        },
    )


# --- Trending ------------------------------------------------------------------


async def _trending(ctx, kind: str, limit: int) -> list[Item] | TypedFailure:
    data = await _query(ctx, TRENDING_QUERY, {"type": kind, "perPage": limit})
    if isinstance(data, TypedFailure):
        return data
    block = data.get("Page")
    media = block.get("media") if isinstance(block, dict) else None
    if not isinstance(media, list):
        return TypedFailure("parse_error", "anilist trending has an unexpected shape")
    returned = media[:limit]
    items = [
        trending_item(entry, kind, ordinal=index, of=len(returned))
        for index, entry in enumerate(returned, start=1)
        if isinstance(entry, dict)
    ]
    return [item for item in items if item is not None]


def trending_item(media: dict, kind: str, *, ordinal: int, of: int) -> Item | None:
    """One trending title as `article@1`, or `None` if unusable.

    The fetch order is the only order AniList states (`TRENDING_DESC`), so it is kept as
    `ordinal`/`of` (ADR-0097 §8, owner decision 22), not derived from `trending` or
    `popularity`. A moved ordinal versions the title on the next fetch; that is the cost
    of a stated fact, and movement stays ours (the previous edition's ordinal).
    """
    if media.get("isAdult") is not False:
        return None
    media_id = media.get("id")
    title = title_of(media)
    url = media.get("siteUrl")
    if not isinstance(media_id, int) or not title:
        return None
    if not isinstance(url, str) or not url.startswith("https://anilist.co/"):
        return None
    description = media.get("description")
    body = description_blocks(description) if isinstance(description, str) else []
    label = "anime" if kind == "ANIME" else "manga"
    payload: dict[str, object] = {
        "title": title,
        "url": url,
        "summary": _summary(body) or f"Trending {label} on AniList.",
        "shape": "ranking",
        "source_name": "AniList",
        "ordinal": ordinal,
        "of": of,
    }
    if body:
        payload["body"] = body
    image = cover_of(media, title)
    if image is not None:
        payload["image"] = image
    payload.update(art_of(media, title))
    return Item(
        type="article",
        schema_version=1,
        external_id=f"trending:{label}:{media_id}",
        title=title,
        url=url,
        published_at=None,
        payload=payload,
    )


def description_blocks(html: str) -> list[dict[str, object]]:
    """AniList's description as body blocks, without the trailing source credit."""
    blocks = html_to_blocks(html)
    while blocks and _SOURCE_CREDIT.match(str(blocks[-1].get("text", "")).strip()):
        blocks.pop()
    return [block for block in blocks if block.get("kind") != "image"]


async def restate(ctx, media_ids: Sequence[int]) -> dict[int, dict[str, object]] | TypedFailure:
    """The keys this plugin writes for these media, as the source states them now.

    A stored version is append-only (`docs/data-model.md`), so a key this plugin began writing
    after that version was stored is absent from it for ever; only a new version carries it.
    This answers the art statement (`art_of`) and the relations per media id, in pages of
    `RESTATE_PAGE`, and states nothing for a medium the source refuses or marks adult — the
    caller's policy rows decide which absence is worth a re-fetch.
    """
    wanted = sorted(
        {one for one in media_ids if isinstance(one, int) and not isinstance(one, bool)}
    )
    out: dict[int, dict[str, object]] = {}
    for start in range(0, len(wanted), RESTATE_PAGE):
        answer = await _query(ctx, RESTATE_QUERY, {"ids": wanted[start : start + RESTATE_PAGE]})
        if isinstance(answer, TypedFailure):
            return answer
        page = answer.get("Page")
        rows = page.get("media") if isinstance(page, dict) else None
        for media in rows if isinstance(rows, list) else []:
            if not isinstance(media, dict) or media.get("isAdult") is not False:
                continue
            media_id = media.get("id")
            if not isinstance(media_id, int):
                continue
            stated = art_of(media, title_of(media))
            relations = relations_of(media)
            if relations:
                stated["relations"] = relations
            out[media_id] = stated
    return out


# --- Shared pieces -------------------------------------------------------------


def title_of(media: dict) -> str:
    """The English title, else the romaji one; "" when neither is there."""
    titles = media.get("title")
    if not isinstance(titles, dict):
        return ""
    for key in ("english", "romaji"):
        value = titles.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def cover_of(media: dict, title: str) -> dict[str, object] | None:
    cover = media.get("coverImage")
    url = cover.get("large") if isinstance(cover, dict) else None
    if isinstance(url, str) and url.startswith("https://"):
        return {"url": url, "alt": f"Cover of {title}"}
    return None


def _utc_iso(epoch: object) -> str | None:
    """An AniList epoch as a UTC ISO instant, or None when it is not one."""
    if not isinstance(epoch, int) or isinstance(epoch, bool):
        return None
    return datetime.fromtimestamp(epoch, tz=UTC).isoformat()


def art_of(media: dict, title: str) -> dict[str, object]:
    """The new art and time keys the source states, and no invented ones.

    Additive by design: `image` (large) is left alone so today's output cannot
    change, and `image_extra_large` is a separate key for the art lane.
    """
    stated: dict[str, object] = {}
    cover = media.get("coverImage")
    if isinstance(cover, dict):
        large = cover.get("extraLarge")
        if isinstance(large, str) and large.startswith("https://"):
            stated["image_extra_large"] = {"url": large, "alt": f"Cover of {title}"}
        color = cover.get("color")
        if isinstance(color, str) and color.strip():
            stated["color"] = color.strip()
    banner = media.get("bannerImage")
    if isinstance(banner, str) and banner.startswith("https://"):
        stated["banner_image"] = {"url": banner, "alt": f"Banner of {title}"}
    studios = media.get("studios")
    nodes = studios.get("nodes") if isinstance(studios, dict) else None
    if isinstance(nodes, list):
        for studio in nodes:
            if (
                isinstance(studio, dict)
                and studio.get("isAnimationStudio") is True
                and isinstance(studio.get("name"), str)
                and studio["name"].strip()
            ):
                stated["studio"] = studio["name"].strip()
                break
    if titles := titles_of(media):
        stated["titles"] = titles
    season = media.get("season")
    if isinstance(season, str) and season.strip():
        stated["season"] = season.strip()
    year = media.get("seasonYear")
    if isinstance(year, int) and not isinstance(year, bool):
        stated["season_year"] = year
    next_airing = media.get("nextAiringEpisode")
    if isinstance(next_airing, dict):
        airs = _utc_iso(next_airing.get("airingAt"))
        if airs is not None:
            stated["airs_at"] = airs
    return stated


def _next_row(a: Airing) -> dict[str, object]:
    """One schedule entry, with its UTC instant and stated art, in source order."""
    row: dict[str, object] = {
        "media_id": a.media_id,
        "series": a.show,
        "episode": a.episode,
        "airs_at": a.airs.isoformat(),
        "url": a.site_url,
    }
    if a.total is not None:
        row["of"] = a.total
    if a.image is not None:
        row["image"] = a.image
    row.update(art_of(a.media, a.show))
    # The schedule row's own airingAt is the fact; a media's next airing can be
    # a later episode, so it never replaces this entry's instant.
    row["airs_at"] = a.airs.isoformat()
    return row


def titles_of(media: dict) -> dict[str, str]:
    """The title variants the source gave, in english/romaji/native order."""
    titles = media.get("title")
    if not isinstance(titles, dict):
        return {}
    return {
        key: value.strip()
        for key in ("english", "romaji", "native")
        if isinstance((value := titles.get(key)), str) and value.strip()
    }


def banner_of(media: dict) -> str | None:
    banner = media.get("bannerImage")
    return banner if isinstance(banner, str) and banner.startswith("https://") else None


def color_of(media: dict) -> str | None:
    cover = media.get("coverImage")
    color = cover.get("color") if isinstance(cover, dict) else None
    return color if isinstance(color, str) and _HEX_COLOR.fullmatch(color) else None


def relations_of(media: dict) -> list[dict[str, object]]:
    """Up to eight art-bearing relations, in the order AniList gave them."""
    wrapper = media.get("relations")
    edges = wrapper.get("edges") if isinstance(wrapper, dict) else None
    kept: list[dict[str, object]] = []
    for edge in edges if isinstance(edges, list) else []:
        if not isinstance(edge, dict) or edge.get("relationType") not in _ART_RELATIONS:
            continue
        node = edge.get("node")
        if not isinstance(node, dict):
            continue
        media_id = node.get("id")
        if not isinstance(media_id, int) or isinstance(media_id, bool):
            continue
        entry: dict[str, object] = {
            "relation_type": edge["relationType"],
            "media_id": media_id,
        }
        name = title_of(node)
        if name:
            entry["title"] = name
        kept.append(entry)
        if len(kept) == MAX_ART_RELATIONS:
            break
    return kept


def studios_of(media: dict) -> list[dict[str, object]]:
    """Studio nodes by id: a repeated id is one studio, a false flag is data."""
    wrapper = media.get("studios")
    nodes = wrapper.get("nodes") if isinstance(wrapper, dict) else None
    kept: list[dict[str, object]] = []
    seen: set[int] = set()
    for node in nodes if isinstance(nodes, list) else []:
        if not isinstance(node, dict):
            continue
        studio_id, name = node.get("id"), node.get("name")
        if (
            not isinstance(studio_id, int)
            or isinstance(studio_id, bool)
            or not isinstance(name, str)
            or not name.strip()
            or studio_id in seen
        ):
            continue
        seen.add(studio_id)
        kept.append(
            {
                "id": studio_id,
                "name": name.strip(),
                "is_animation_studio": node.get("isAnimationStudio") is True,
            }
        )
    return kept


def _summary(body: list[dict[str, object]]) -> str:
    for block in body:
        text = block.get("text")
        if isinstance(text, str) and text.strip():
            return text.strip()[:_SUMMARY_MAX]
    return ""
