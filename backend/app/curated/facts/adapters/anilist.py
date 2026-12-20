"""An AniList entry: an episode notice, a listings box, or a trending title.

AniList is the one source that states the reader's **own progress**, so an episode is
the only item that can say "you've seen six of these". That number is a fact the engine
ranks on (continuity: the next episode of a show the reader follows, ADR-0088 §6b), and
it is read in this order:

1. **The plugin's keys** — `payload.media_id`, `episode`, `of`, `watched` and
   `aired_at`, which the plugin has written since DK0465. They are structured, so they
   win.
2. **The address and the sentences**, for every stored version older than that:
   `/anime/<media_id>` in `payload.url` gives `series_id`; `?episode=<n>`, else a title
   ending `: Episode <n>`, gives `episode`; `Episode <n> of <total>` gives `of`; and
   `You've watched <n>.` gives `watched`. A pattern that does not match states nothing.

No media path and no `media_id` means no series id, and an item without a series id
cannot be an episode (the contract says so: a favourite names an id, never a name).
`You're caught up.` states **no** count: the sentence says the reader is at the episode,
not how many they watched before it, and the engine never invents a number.

AniList states **no person maker**: 0 of 208 stored versions carry an author or a channel.
The paper's creator slot is required, so an episode states the show it belongs to and a
listing states the outlet — the most specific name the record holds. The *studio* is a
different credit, not the creator: the plugin writes the one AniList calls main, and this
adapter states it as `ItemFacts.studio` for the page's credit block. It also states no
length and no picture size (0 of 205).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.curated.contracts.facts import Picture
from app.curated.contracts.picture_facts import of
from app.curated.facts.adapter_types import Draft, StoredVersion
from app.curated.facts.adapters.capabilities import Capabilities
from app.curated.facts.body import cleaned, extent
from app.curated.facts.body_summary import summary_of
from app.curated.facts.entries import MEDIA_PREFIX, build_entries, relations_of
from app.curated.facts.pictures import lead_picture, sized
from app.curated.facts.shape_facts import declared, ranking
from app.curated.facts.values import positive, text

PLUGIN = "anilist"

#: Many title-only items print as one keyed line on the back. The engine reads this, not the name.
CAPABILITIES = Capabilities(group_rows=True)

#: The media a title page is about: `https://anilist.co/anime/154587`.
_MEDIA = re.compile(r"^https://anilist\.co/(?:anime|manga)/(\d+)")

#: The episode an address names: `?episode=5`.
_ADDRESS_EPISODE = re.compile(r"[?&]episode=(\d+)")

#: The episode a title names: `Frieren: Episode 5`.
_TITLE_EPISODE = re.compile(r":\s*Episode\s+(\d+)\s*$")

#: The total an episode's own sentence states: `Episode 5 of 28 aired …`.
_SUMMARY_TOTAL = re.compile(r"^Episode\s+\d+\s+of\s+(\d+)\b")

#: How far the reader had watched, as the sentence older versions carry: `You've watched 6.`
_SUMMARY_WATCHED = re.compile(r"You've watched (\d+)\.")

#: The prefix a series id carries, so two sources' ids cannot collide.
SERIES_PREFIX = MEDIA_PREFIX


def draft(version: StoredVersion) -> Draft:
    """An AniList entry, with its episode facts read from the payload first."""
    payload = version.payload
    picture = _series_cover(payload)
    body = cleaned(payload.get("body"), lead=picture.url if picture is not None else None)
    summary = summary_of(payload)
    title = text(payload.get("title")) or version.title or ""
    url = text(payload.get("url")) or version.url
    series_id, series, episode, of, watched = _episode(url, title, summary, payload)
    shape = declared(payload)
    ordinal, ranked_of, scaled = ranking(payload)
    entries = build_entries(payload)
    if episode is not None and series_id:
        aired = build_entries(
            {
                "next": [
                    {
                        "media_id": series_id.removeprefix(SERIES_PREFIX),
                        "episode": episode,
                        "airs_at": payload.get("aired_at") or payload.get("airs_at"),
                        "series": series,
                        "image": payload.get("image"),
                        "banner_image": payload.get("banner_image"),
                        "color": payload.get("color"),
                        # The episode's own credits, so the row a band prints states them
                        # (`flow/form_primitives._meta`, `_native`) and not only the item.
                        "titles": payload.get("titles"),
                        "studio": payload.get("studio"),
                    }
                ]
            }
        )
        entries = (*aired, *entries)
    if shape == "ranking" and ordinal is None:
        shape = None
    # A listings box states its rows instead of one episode number. The declared
    # shape survives when those rows exist (ADR-0097 decisions 4 and 22); a band
    # with no rows has no programme to print.
    if shape == "programme" and episode is None and not entries:
        shape = None
    # Design §13, "Anime shows what aired": an episode is what aired; a card with nothing aired
    # and no richer shape of its own is a LISTING of what is to come, never a piece to read. The
    # shape is the adapter's own word and the engine's length rule reads it
    # (`facts/build.py::_length`), so no engine line names a source.
    if episode is None and shape is None:
        shape = "listing"
    return Draft(
        kind="episode" if episode is not None else "article",
        native_title=_native_title(payload),
        studio=text(payload.get("studio")),
        shape=shape or "story",
        ordinal=ordinal if shape == "ranking" else None,
        score=scaled if shape == "ranking" else None,
        source_label="AniList",
        body=body.blocks,
        body_edits=body.edits,
        body_end=body.ending,
        creator=series or version.outlet,
        text_extent=extent(body, summary, whole=None),
        summary=summary,
        series=series,
        series_id=series_id,
        episode=episode,
        entries=entries,
        relations=relations_of(payload.get("relations")),
        of=ranked_of if shape == "ranking" else of,
        watched=watched,
        picture=picture,
    )


def _native_title(payload: Mapping[str, Any]) -> str | None:
    """The work's own title in its own script, from the variants the plugin stored."""
    titles = payload.get("titles")
    native = titles.get("native") if isinstance(titles, Mapping) else None
    return native.strip() if isinstance(native, str) and native.strip() else None


def media_id_of(payload: object) -> int | None:
    """The work's AniList id: the plugin's own key, else the address it wrote.

    A re-fetch asks the source about the works these stored versions name, and a version
    stored before the plugin wrote `media_id` still states the work's own address
    (`https://anilist.co/anime/195516`). One reader for both, so the id is never re-parsed
    twice (`scripts/refetch_predating.py`).
    """
    key = _key(payload, "media_id")
    if key is not None:
        return key
    url = payload.get("url") if isinstance(payload, Mapping) else None
    found = _MEDIA.match(url if isinstance(url, str) else "")
    return int(found.group(1)) if found else None


def _series_cover(payload: Mapping[str, Any]) -> Picture | None:
    """The largest cover the source states: its extraLarge wins over its large.

    AniList writes both addresses. The extraLarge is the same show's own art at
    print size, so a band inherits it instead of stretching the small card.
    """
    picture = lead_picture(payload)
    extra = payload.get("image_extra_large")
    if not isinstance(extra, dict):
        return picture
    candidate = sized(
        url=extra.get("url"),
        label=extra.get("alt"),
        width=extra.get("width"),
        height=extra.get("height"),
        picture_facts=extra.get("picture_facts"),
        colour=extra.get("colour"),
        palette=extra.get("palette"),
        ink=extra.get("ink"),
        flat=extra.get("flat"),
        edge=extra.get("edge"),
        missing=extra.get("missing"),
        credit=extra.get("credit"),
    )
    if candidate is None or extra.get("missing") is True:
        return picture
    # A cover nobody has decoded yet is not a broken cover. `missing_file` is also the code
    # for "holds no number" (ADR-0094 amendment 02 §2), and at this point no decode has run:
    # the ingest desk measures the address the page will print. So a stated larger address
    # outranks the smaller card here and the measurement decides later; only a gone file or
    # a refusal about the address itself (chrome, a headshot, a beacon) loses.
    if of(candidate).affordance.refusal not in (None, "missing_file"):
        return picture
    if picture is None or _cover_rank(candidate) > _cover_rank(picture):
        return candidate
    return picture


def _cover_rank(picture: Picture) -> tuple[int, int, int]:
    """Stated pixels first, then the address's own size word; never a guess."""
    capacity = of(picture).capacity
    width = capacity.px_w or 0
    address = picture.url or ""
    size_word = int("/cover/large/" in address)
    return (1 if width else 0, width, size_word)


def _group(match: re.Match[str] | None) -> int | None:
    """The number a regex captured, when the pattern matched one."""
    return positive(int(match.group(1))) if match is not None else None


def _key(payload: object, name: str) -> int | None:
    """A number the plugin wrote as a payload key, or None when it wrote none."""
    value = payload.get(name) if isinstance(payload, dict) else None
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if value >= 0 else None


def _episode(
    url: str | None, title: str, summary: str, payload: object = None
) -> tuple[str | None, str | None, int | None, int | None, int | None]:
    """`(series_id, series, episode, of, watched)`, from the keys, else the address."""
    media = _MEDIA.match(url or "")
    media_id = _key(payload, "media_id") or (int(media.group(1)) if media else None)
    if media_id is None:
        return None, None, None, None, None
    series_id = f"{SERIES_PREFIX}{media_id}"
    from_title = _TITLE_EPISODE.search(title)
    series = title[: from_title.start()].strip() if from_title else title.strip()
    episode = _key(payload, "episode") or _group(_ADDRESS_EPISODE.search(url or ""))
    if episode is None:
        episode = _group(from_title)
    if episode is None:
        return series_id, series or None, None, None, None
    of = _key(payload, "of") or _group(_SUMMARY_TOTAL.match(summary.strip()))
    watched = _key(payload, "watched")
    if watched is None:
        watched = _group(_SUMMARY_WATCHED.search(summary))
    # A rewatch can pass the series' total, and the contract refuses `watched > of`
    # (contracts/facts.py). The reader's count is the load-bearing fact, so it stays
    # and a total it contradicts goes.
    if of is not None and (of < episode or (watched is not None and watched > of)):
        of = None
    return series_id, series or title.strip(), episode, of, watched
