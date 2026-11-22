"""A video: a stated length, a 16:9 still, and a description as its body.

Measured on the store (15 Nov 2026): 281 of 281 versions state a thumbnail size,
211 of 281 state `video.duration_s` (the rest were fetched without the watch
page), and none states a series or an episode. The description is the body the
source publishes for the video — complete, if often promotional (DK0368: a Vox
video's description is subscribe copy and a catalogue link).
"""

from __future__ import annotations

from app.curated.facts.body import cleaned, extent
from app.curated.facts.body_summary import summary_of
from app.curated.facts.pictures import video_still
from app.curated.facts.types import Draft, StoredVersion
from app.curated.facts.values import mapping, positive, text

PLUGIN = "youtube"


def draft(version: StoredVersion) -> Draft:
    """A video: its stated length in seconds, and its channel as the maker."""
    payload = version.payload
    video = mapping(payload.get("video"))
    picture = video_still(payload, video)
    body = cleaned(payload.get("body"), lead=picture.url if picture is not None else None)
    summary = summary_of(payload)
    return Draft(
        kind="video",
        body=body.blocks,
        body_edits=body.edits,
        creator=text(payload.get("author")) or text(video.get("channel_title")),
        language=text(payload.get("language")) or text(video.get("default_language")),
        text_extent=extent(body, summary, whole=None),
        summary=summary,
        stated_seconds=positive(video.get("duration_s")),
        stated_unit="watch",
        picture=picture,
    )
