"""An AniList entry: an episode notice, a listings box, or a trending title.

AniList is the one source that answers with prose. An episode arrives as
`article@1` whose only episode facts are the title `"<show>: Episode 5"` and the
sentence `"Episode 5 of 28 aired Mon 10 Nov · 18:00."`, so the builder reads the
address first and the sentences only where the pattern is exact:

1. **`series_id`** — `/anime/<media_id>` in `payload.url`, which is structured.
   No media path means no series id, and an item without a series id cannot be
   an episode (the contract says so: a favourite names an id, never a name).
2. **`episode`** — `?episode=<n>` in the address, else a title ending
   `: Episode <n>`.
3. **`of`** — the total, only from `Episode <n> of <total>` in the summary.

AniList states **no maker**: 0 of 208 stored versions carry an author or a
channel. The paper's creator slot is required, so an episode states the show it
belongs to and a listing states the outlet — the most specific name the record
holds. It also states no length and no picture size (0 of 205).
"""

from __future__ import annotations

import re

from app.curated.facts.body import cleaned, extent
from app.curated.facts.body_summary import summary_of
from app.curated.facts.pictures import lead_picture
from app.curated.facts.types import Draft, StoredVersion
from app.curated.facts.values import positive, text

PLUGIN = "anilist"

#: The media a title page is about: `https://anilist.co/anime/154587`.
_MEDIA = re.compile(r"^https://anilist\.co/(?:anime|manga)/(\d+)")

#: The episode an address names: `?episode=5`.
_ADDRESS_EPISODE = re.compile(r"[?&]episode=(\d+)")

#: The episode a title names: `Frieren: Episode 5`.
_TITLE_EPISODE = re.compile(r":\s*Episode\s+(\d+)\s*$")

#: The total an episode's own sentence states: `Episode 5 of 28 aired …`.
_SUMMARY_TOTAL = re.compile(r"^Episode\s+\d+\s+of\s+(\d+)\b")

#: The prefix a series id carries, so two sources' ids cannot collide.
SERIES_PREFIX = "anilist:"


def draft(version: StoredVersion) -> Draft:
    """An AniList entry, with its episode facts read from the address first."""
    payload = version.payload
    picture = lead_picture(payload)
    body = cleaned(payload.get("body"), lead=picture.url if picture is not None else None)
    summary = summary_of(payload)
    title = text(payload.get("title")) or version.title or ""
    url = text(payload.get("url")) or version.url
    series_id, series, episode, of = _episode(url, title, summary)
    return Draft(
        kind="episode" if episode is not None else "article",
        body=body.blocks,
        body_edits=body.edits,
        creator=series or version.outlet,
        text_extent=extent(body, summary, whole=None),
        summary=summary,
        series=series,
        series_id=series_id,
        episode=episode,
        of=of,
        picture=picture,
    )


def _group(match: re.Match[str] | None) -> int | None:
    """The number a regex captured, when the pattern matched one."""
    return positive(int(match.group(1))) if match is not None else None


def _episode(
    url: str | None, title: str, summary: str
) -> tuple[str | None, str | None, int | None, int | None]:
    """`(series_id, series, episode, of)`, each stated only where the record states it."""
    media = _MEDIA.match(url or "")
    if media is None:
        return None, None, None, None
    series_id = f"{SERIES_PREFIX}{media.group(1)}"
    from_address = _ADDRESS_EPISODE.search(url or "")
    from_title = _TITLE_EPISODE.search(title)
    episode = _group(from_address)
    if episode is None:
        episode = _group(from_title)
    series = title[: from_title.start()].strip() if from_title else title.strip()
    if episode is None:
        return series_id, series or None, None, None
    of = _group(_SUMMARY_TOTAL.match(summary.strip()))
    if of is not None and of < episode:
        of = None
    return series_id, series or title.strip(), episode, of
