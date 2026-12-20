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
from app.curated.contracts.picture_facts import (
    PictureCutout,
    PicturePalette,
    PictureSubject,
    facts_for,
)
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
    # One measured figure: the row asks a count, so the fixture states the count a decode
    # writes (a banner is two, and two faces are not one figure on a page).
    # A decode measures the palette too, and the row reads it: a frame whose colour is quiet
    # earns the move (`vivid_share <= 0.2`). A fixture that states no palette is not a picture
    # a decode produced, it is a picture nothing measured.
    measured = measured.model_copy(
        update={
            "palette": PicturePalette(
                night="#101418",
                accent="#8a6b3a",
                ink="#1b221f",
                chroma=0.18,
                vivid_share=0.06,
                white_share=0.11,
            ),
            "capacity": measured.capacity.model_copy(
                update={
                    "subject": PictureSubject(
                        box=(0.0, 0.0, 1.0, 1.0),
                        source="subject.mask.matte",
                        count=1,
                        # The row asks how much of the frame the figure takes: a matte that holds
                        # the print size but fills a twentieth of the frame is an icon, not a
                        # figure, and the row refuses it by measure rather than by taste.
                        coverage=0.34,
                    )
                }
            ),
        }
    )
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


def test_the_part_prints_the_figure_and_its_clip() -> None:
    """The whole chain at the part: a measured matte becomes a clipped picture, not a rectangle.

    This is the link that was missing for a year of mockups: the style's move is chosen by the
    facts, carried on the scale, and the part keeps its clip, so `draw` resolves the matte and the
    writer states it. It fails if the move stops travelling with the part.
    """
    from app.curated.contracts.picture_facts import PictureAffordance
    from app.curated.contracts.style import Primitive as StylePrimitive
    from app.curated.flow.block_parts import BlockContext
    from app.curated.flow.picture_part import picture_part

    facts = _facts(728)
    assert facts.picture is not None
    measured = facts.picture.facts.model_copy(
        update={
            "affordance": PictureAffordance(measured=True, usable_work_art=True, refusal=None),
        }
    )
    picture = facts.picture.model_copy(update={"kind": "photograph", "facts": measured})
    item = facts.model_copy(update={"picture": picture})
    style = _style()
    part = picture_part(
        style,
        StylePrimitive(type="picture", tone="soft", scale_step=0),
        BlockContext(values={"item.title": "T"}, item=item, picture=picture),
        470,
        0,
    )
    assert part is not None, "a measured photograph prints in its column"
    assert part.picture_scale is not None
    assert part.picture_scale.treatment == "on_paper"
    assert part.picture_scale.clip == "cutout", "the part carries the ink its move asked for"
    assert part.w_px == 470
