"""A video: a stated length, a 16:9 still, and a description as its body.

Measured on the store (15 Nov 2026): 281 of 281 versions state a thumbnail size,
211 of 281 state `video.duration_s` (the rest were fetched without the watch
page), and none states a series or an episode. The description is the body the
source publishes for the video — complete, if often promotional (DK0368: a Vox
video's description is subscribe copy and a catalogue link).
"""

from __future__ import annotations

from app.curated.facts.adapter_types import Draft, StoredVersion
from app.curated.facts.adapters.capabilities import Capabilities
from app.curated.facts.body import cleaned, extent
from app.curated.facts.body_summary import summary_of
from app.curated.facts.pictures import video_still
from app.curated.facts.shape_facts import declared, metrics
from app.curated.facts.values import mapping, positive, text

PLUGIN = "youtube"

#: A video's payload states its channel (`video.channel_title`): the publisher's own name, and a
#: maker rather than a publication. The engine reads this instead of the plugin id.
CAPABILITIES = Capabilities(own_channel=True)


def draft(version: StoredVersion) -> Draft:
    """A video: its stated length in seconds, and its channel as the maker."""
    payload = version.payload
    video = mapping(payload.get("video"))
    picture = video_still(payload, video)
    body = cleaned(payload.get("body"), lead=picture.url if picture is not None else None)
    summary = summary_of(payload)
    return Draft(
        kind="video",
        shape=declared(payload) or "story",
        metrics=metrics({"metrics": _stated(video.get("stats"))}),
        body=body.blocks,
        body_edits=body.edits,
        body_end=body.ending,
        creator=text(payload.get("author")) or text(video.get("channel_title")),
        language=text(payload.get("language")) or text(video.get("default_language")),
        text_extent=extent(body, summary, whole=None),
        summary=summary,
        stated_seconds=positive(video.get("duration_s")),
        stated_unit="watch",
        picture=picture,
    )


#: The names `video.stats` states, in the order a page may print them.
_STAT_NAMES = ("views", "likes", "comments")


def _stated(stats: object) -> list[dict[str, object]]:
    """`video.stats` as metric entries; one bad value states no metric, never a guess."""
    fields = mapping(stats)
    as_of = fields.get("as_of")
    if not isinstance(as_of, str) or not as_of:
        return []
    kept: list[dict[str, object]] = []
    for name in _STAT_NAMES:
        value = fields.get(name)
        if isinstance(value, bool) or not isinstance(value, int):
            continue
        kept.append({"metric": name, "value": value, "unit": name, "as_of": as_of})
    return kept
