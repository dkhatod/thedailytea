"""The move that stands a figure on the paper earns on the matte, and carries its own ink.

The style has stated eight picture moves since ADR-0113 and the build drew one, so a reader never
saw a figure cut from its ground. The row's old predicate asked how white the photograph is
(`palette.white_share >= 0.4`) — a proxy from before any matte was measured, and the day's real
values run 0.0 to 0.20, so the row could never hold while the mattes it needs were healthy.

These are the two sentences the move has to keep:
- a picture with a matte that holds the print size earns `on_paper`;
- the row states the ink (`clip: cutout`), so no page has to remember which move needs a matte.
"""

from __future__ import annotations

from app.curated.contracts.facts import Picture
from app.curated.contracts.picture_facts import PictureCutout, facts_for
from app.curated.contracts.style import Style
from app.curated.facts import StoredVersion, build_facts
from app.curated.flow.picture_moves import picture_treatment
from app.curated.styles import load_style

#: A still with no stated cut-out: the day's ordinary photograph.
STILL = "https://example.invalid/news/photo.jpg"


def _facts(matte: int | None):
    """One item's facts with a lead picture whose matte holds `matte` pixels, or none.

    The payload is the day's ordinary article (no picture at all); the picture is then the one a
    decode measures, because `picture_facts` reach the facts from the ingest pass, not from the
    source's words.
    """
    version = StoredVersion(
        item_id="i1",
        version_id="v1",
        source_id="src1",
        plugin_id="feeds",
        type="article",
        title="A figure stands on the page",
        url="https://example.invalid/news/story",
        outlet="The Example",
        payload={
            "url": "https://example.invalid/news/story",
            "title": "A figure stands on the page",
            "author": "A Reporter",
            "summary": "A sentence the card prints.",
            "body": [{"type": "paragraph", "text": "The body states one true sentence."}],
        },
    )
    facts = build_facts(version)
    measured = facts_for(url=STILL)
    if matte is not None:
        measured = measured.model_copy(
            update={
                "cutout": PictureCutout(
                    url="/cutouts/deadbeef.webp",
                    kind="portrait",
                    px_w=1600,
                    px_h=900,
                    model="birefnet",
                    holds_px=matte,
                )
            }
        )
    return facts.model_copy(update={"picture": Picture(url=STILL, facts=measured)})


def _style() -> Style:
    return load_style()


def test_a_matte_that_holds_the_print_earns_the_figure() -> None:
    """728 px of matte is a column figure; the row takes it and states the cut."""
    style = _style()
    treatment, reason = picture_treatment(style, _facts(728))
    assert treatment == "on_paper"
    assert reason is not None and reason.code == "picture.on_paper"
    row = next(one for one in style.picture_treatments if one.treatment == "on_paper")
    assert row.clip == "cutout", "the move states the ink it needs, as data"


def test_no_matte_keeps_the_column() -> None:
    """Without a matte the move is not offered, and the picture prints in its column."""
    style = _style()
    treatment, _reason = picture_treatment(style, _facts(None))
    assert treatment == "column"


def test_a_thumbnail_matte_does_not_earn_it() -> None:
    """A matte under the floor is refused by the row, not by a size the page discovers late."""
    style = _style()
    treatment, _reason = picture_treatment(style, _facts(120))
    assert treatment == "column"
