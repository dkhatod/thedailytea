"""The shape a subscription article has, whatever served it.

A Substack post and an RSS entry are the same item: an author, a body, a summary
and a lead picture, keyed the same way (`payload.author`, `payload.body`,
`payload.summary`, `payload.image`). One function reads that shape, so a third
feed-shaped source is a registry entry and nothing more.

They differ in one fact: whether the source can prove the stored text is the
whole article. Only Substack classifies its own posts (`payload.paywall`,
`app.core.paywall`), so only Substack can turn a body into an excerpt.
"""

from __future__ import annotations

from app.curated.facts.adapter_types import Draft, StoredVersion
from app.curated.facts.body import cleaned, extent
from app.curated.facts.body_summary import summary_of
from app.curated.facts.pictures import lead_picture
from app.curated.facts.values import text


def feed_draft(version: StoredVersion, *, whole: bool | None) -> Draft:
    """An article from a feed payload; `whole` says whether the body is provably whole."""
    payload = version.payload
    picture = lead_picture(payload)
    body = cleaned(payload.get("body"), lead=picture.url if picture is not None else None)
    summary = summary_of(payload)
    return Draft(
        kind="article",
        body=body.blocks,
        body_edits=body.edits,
        body_end=body.ending,
        creator=text(payload.get("author")),
        language=text(payload.get("language")),
        text_extent=extent(body, summary, whole=whole),
        summary=summary,
        picture=picture,
    )
