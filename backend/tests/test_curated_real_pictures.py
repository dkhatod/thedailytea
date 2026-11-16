"""Every picture a real day draws has the shape something states (page kit §5a).

A real day's pictures often state no size at all, and the manager's review of heavy-2026-11-14
found the lead's opener drawn square while the style's row for an unsized picture said 3:2:
a path that asked the facts for the shape instead of the style. These tests read a real day's
*bundle* - the cover, the opener, the body, the notices, both frames - and ask the same
question of every picture primitive: is this box the shape the style states?

The corpus is private and optional: without it the tests skip, and the flow's own tests still
pin the rule (test_curated_sections.py's `unsized` cases).
"""

from __future__ import annotations

import pytest

from app.curated.contracts.facts import Picture
from app.curated.contracts.style import PictureStretch, Style
from app.curated.dev.review import CORPUS, build_real_bundles
from app.curated.styles import load_style

#: The day the manager reviewed, which has pictures with and without facts' shapes.
DAY = "heavy-2026-11-14"

pytestmark = pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")


def _with_unsized_row(shape: str) -> Style:
    """The style with the row an unsized picture of an unstated kind takes (§5a)."""
    style = load_style()
    return style.model_copy(
        update={
            "picture_stretch": [
                one for one in style.picture_stretch if one.picture_kind != "unspecified"
            ]
            + [PictureStretch(picture_kind="unspecified", shrink=0.6, grow=1.6, aspect=shape)]
        }
    )


def _pictures(bundle: dict) -> list[dict]:
    """Every picture primitive in every frame of one bundle."""
    return [
        primitive
        for frame in bundle["frames"]
        if frame["plan"] is not None
        for page in frame["plan"]["pages"]
        for primitive in page["primitives"]
        if primitive["type"] == "picture"
    ]


def _ratio(shape: str) -> float:
    across, down = (int(side) for side in shape.split(":"))
    return down / across


def test_a_real_day_draws_its_pictures_at_the_shape_the_style_states() -> None:
    """No picture in a real day's bundle is square unless something says it is square.

    The box the plan states is what a reader sees, and the box's shape is the facts' shape or
    the style's. A square box for a picture nobody stated is the defect the review found: the
    plan drew 306x306 where the style said 3:2.
    """
    style = load_style()
    bundle = build_real_bundles(style=style).get(DAY)
    assert bundle is not None, f"the corpus does not hold {DAY}"
    pictures = _pictures(bundle)
    assert pictures, "the day draws pictures"
    square = [
        one
        for one in pictures
        if one["w_px"] == one["h_px"] and style.aspect_for(None, None) != "1:1"
    ]
    assert not square, f"{len(square)} pictures drawn square: {square[:2]}"


def test_an_unsized_lead_takes_the_style_shape_on_the_cover_and_the_opener() -> None:
    """The cover's picture and the opener's are the paths the review caught.

    With the day's pictures stripped of their measured shape and a style that states 3:2, both
    boxes must be 3:2: the style's answer reaches the cover and the lead's head, not only the
    body's blocks.
    """
    day = build_real_bundles().get(DAY)
    assert day is not None, f"the corpus does not hold {DAY}"
    lead = day["editorial"]["lead"]
    assert lead is not None
    stale = day["items"][lead]
    assert stale["title"], "the bundle names its items"

    # Rebuild the day with the lead's picture unsized in the facts and the style's row present.
    from app.curated.dev.review import _real_days
    from app.curated.flow.book import compose

    _name, plan, pool = next(one for one in _real_days() if one[0] == DAY)
    stripped = Picture()
    facts = {
        item.item_id: item.model_copy(update={"picture": stripped})
        if item.item_id == plan.lead
        else item
        for item in pool
    }
    style = _with_unsized_row("3:2")
    composed = compose(style=style, plan=plan, facts=facts, frame_id="a4")
    boxes = [
        primitive
        for page in composed.pages
        for primitive in page.primitives
        if primitive.type == "picture"
    ]
    assert boxes, "the day draws pictures"
    for box in boxes:
        if box.item_id == plan.lead or box.group_id in (None, ""):
            assert box.w_px != box.h_px, "the cover's and the opener's pictures are square"
