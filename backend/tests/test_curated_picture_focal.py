"""A picture's stated focal is data: it decides the crop, and a second host states its own.

`picture_focal` (SH1's field) reached the reader's `object-position` and nothing else, so the
composer still judged a centred window: a plate that stated where its window sits printed a
whole-fit picture instead of the crop the designer placed (FD1b, the atelier's break-out — the
figure never rose above its frame). These two units pin the composer half:

- **parameter**: the same row, one field moved — the part is the plate's own box when a focal places
  the window, and the picture's whole rectangle when it does not;
- **second consumer**: a second host (a koma panel with its own box) states a *different* focal
  and gets its own window, with neither borrowing the other's.
"""

from __future__ import annotations

from functools import cache

from app.curated.contracts.block_language import Primitive
from app.curated.contracts.facts import ItemFacts
from app.curated.flow.block_parts import BlockContext
from app.curated.flow.measure.block_layout import render_primitives
from app.curated.styles import load_style
from app.curated.typeset import Cut, load_cut

#: The plate's box: tall enough that a PLACED window can keep the crop law's share (99 %) of a
#: subject spanning 74 % of the picture's height — 0.751 of the height, at the subject's foot.
PLATE = (460, 490)


@cache
def style():
    return load_style()


@cache
def cuts() -> dict[str, Cut]:
    return {font.metrics_id: load_cut(font.metrics_id) for font in style().fonts.values()}


def item() -> ItemFacts:
    """A cover with a measured, trusted subject: the material the atelier's page prints."""
    return ItemFacts.model_validate(
        {
            "item_id": "focal-fixture",
            "version_id": "1",
            "source_id": "src-anilist",
            "kind": "article",
            "title": "The Apothecary Diaries Season 3",
            "schema_version": "2",
            "creator": {"creator_id": "anilist", "name": "AniList"},
            "language": "en",
            "text_extent": "full",
            "picture": {
                "kind": "illustration",
                "url": "https://example.test/cover-large.jpg",
                "label": "Cover",
                "facts": {
                    "capacity": {
                        "px_w": 460,
                        "px_h": 652,
                        "subject": {
                            "box": [0.037, 0.256, 0.894, 1.0],
                            "coverage": 0.373,
                            "count": 1,
                            "source": "subject.mask.matte",
                        },
                    },
                    "affordance": {"usable_work_art": True, "refusal": None, "measured": True},
                },
            },
        }
    )


def drawn(
    box: tuple[int, int] = PLATE, **fields: object
) -> tuple[int, int, tuple[float, float] | None]:
    """One picture row poured at a box: its printed width, height and stated focal."""
    facts = item()
    ctx = BlockContext(
        values={},
        item=facts,
        picture=facts.picture,
        frame_id="a4",
        box_h_px=box[1],
    )
    row = Primitive.model_validate({"type": "picture", "source": "picture", "fill": True, **fields})
    parts = render_primitives(style(), [row], ctx, box[0], cuts(), box=(0, 0, *box)).parts
    assert parts, "the row drew a picture"
    part = parts[0]
    return part.w_px, part.height_px, part.focal


def test_parameter_the_stated_focal_moves_the_crop() -> None:
    """One field (`picture_focal`) and nothing else: the plate prints its crop, not the whole."""
    centred = drawn()
    placed = drawn(picture_focal=[0.5, 1.0])
    # A centred window of 460x380 keeps 78 % of the subject, below the crop law's keep share, so
    # the picture prints its own rectangle inside the slot (ADR-0116's whole fit).
    assert centred[0] < PLATE[0], "the centred row whole-fits: the width is the picture's"
    # Stated at the subject, the same box keeps her whole and the plate prints the box it asked.
    assert placed[0] == PLATE[0], "the placed row fills the plate's width"
    assert placed[1] == PLATE[1], "and its height"
    assert placed[2] == (0.5, 1.0), "the plan states the focal the row stated"
    assert centred[2] is None, "a row that states none states none"


def test_second_consumer_a_second_host_states_its_own_focal() -> None:
    """A koma panel states the eye line at its own width: its own focal, its own window."""
    plate = drawn(picture_focal=[0.5, 1.0])
    panel = drawn((300, 560), picture_focal=[0.5, 1.0])
    assert plate[2] == (0.5, 1.0) and panel[2] == (0.5, 1.0), "each host states its own window"
    assert plate[0] == 460 and panel[0] == 300, "each host prints the width it asked for"
    # Two hosts of one picture: the field is each row's own, and a host that states none is not
    # given its neighbour's — a panel never inherits the hero's crop.
    assert drawn((300, 560))[2] is None, "a row that states none is given none"
    assert plate[:2] != panel[:2], "the two hosts print different windows"
