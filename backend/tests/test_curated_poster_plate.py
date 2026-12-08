"""A short is portrait inside its video; a poster plate hangs it off the foot and the right edge.

Each test states one link of that chain:

- the video's pillar survives every form the page may print (`stated_at`), so a portrait stays
  a portrait whichever file holds it;
- a head part that claims trim edges runs out to them, in width as well as height;
- a folio part that would print on a foot plate is left out, and the page says so.
"""

from __future__ import annotations

from app.curated.contracts.blocks import Picture
from app.curated.contracts.page_plan import Page, Primitive, TextLine
from app.curated.contracts.picture_facts import (
    PictureCapacity,
    content_size,
    facts_for,
    of,
)
from app.curated.flow.folios import clear_folios_under_plates
from app.curated.flow.picture_width import stated_at
from app.curated.styles import load_style
from tests.test_curated_picture_renditions import FORMS


def _short() -> Picture:
    """A 16:9 still whose content is the middle third: a vertical short."""
    return Picture(
        kind="video still",
        url=FORMS[0].url,
        facts=facts_for(
            url=FORMS[0].url,
            capacity=PictureCapacity(
                px_w=320, px_h=180, frame=(0.342, 0.0, 0.658, 1.0), bars="pillar"
            ),
            renditions=FORMS,
        ),
    )


def test_a_pillar_survives_every_form_the_page_may_print() -> None:
    for form in FORMS:
        wide, tall = content_size(of(stated_at(_short(), form)).capacity)
        assert wide and tall and tall / wide > 1.5, f"{form.url} printed a landscape"


def test_a_four_by_three_form_holds_the_portrait_at_full_height() -> None:
    hq = next(one for one in FORMS if one.url.endswith("/hqdefault.jpg"))
    capacity = of(stated_at(_short(), hq)).capacity
    assert capacity.bars == "pillar"
    x0, y0, x1, y1 = capacity.frame or (0, 0, 0, 0)
    assert (y0, y1) == (0.0, 1.0), "a short is not letterboxed in a 4:3 form"
    assert abs(x0 - 0.29) < 0.01 and abs(x1 - 0.71) < 0.01, "the same clip over 42 % of 4:3"


def test_a_form_without_a_pillar_is_stated_as_before() -> None:
    plain = Picture(
        kind="video still",
        url=FORMS[0].url,
        facts=facts_for(
            url=FORMS[0].url,
            capacity=PictureCapacity(px_w=320, px_h=180),
            renditions=FORMS,
        ),
    )
    maxres = FORMS[-1]
    assert of(stated_at(plain, maxres)).capacity.frame is None


def _folio(x: int) -> Primitive:
    return Primitive(
        type="text",
        x_px=x,
        y_px=1080,
        w_px=120,
        h_px=12,
        role="folio",
        cut="newsreader-400-opsz16",
        lines=[TextLine(text="x", width_px=8)],
    )


def _plate(x: int, foot: int) -> Primitive:
    return Primitive(type="picture", x_px=x, y_px=foot - 600, w_px=300, h_px=600, role="picture")


def test_a_folio_part_under_a_foot_plate_is_dropped_and_stated() -> None:
    from app.curated.contracts.page_plan import PagePlan

    frame = next(f for f in load_style().frames if f.frame_id == "a4")
    page = Page(
        n=3,
        role="body",
        slack_px=0,
        primitives=[_folio(74), _folio(458), _plate(400, frame.height_px)],
    )
    kept = clear_folios_under_plates(PagePlan.model_construct(pages=[page]), frame).pages[0]
    assert [one.x_px for one in kept.primitives if one.role == "folio"] == [74]
    assert [move.code for move in kept.fit] == ["fit.folio_under_plate"]


def test_a_plate_that_stops_above_the_foot_leaves_the_folio_alone() -> None:
    from app.curated.contracts.page_plan import PagePlan

    frame = next(f for f in load_style().frames if f.frame_id == "a4")
    page = Page(
        n=3, role="body", slack_px=0, primitives=[_folio(74), _folio(458), _plate(400, 900)]
    )
    kept = clear_folios_under_plates(PagePlan.model_construct(pages=[page]), frame).pages[0]
    assert len([one for one in kept.primitives if one.role == "folio"]) == 2
    assert not kept.fit


def test_a_phone_cast_story_is_a_row_not_a_thumbnail_stack() -> None:
    """The phone's second and third stories sit picture beside words (`suite.sub.block.phone`).

    A stacked thumbnail left a third story alone on a page: 549 px of foot on 2 Dec p28. A row
    keeps the picture readable and the suite on one page. The block is data: a designer can
    name another block and the paper changes.
    """
    style = load_style()
    block = style.blocks[style.labels["suite.sub.block.phone"]]
    (row,) = block.primitives
    assert row.type == "row"
    kinds = [child.type for child in row.children]
    assert kinds == ["picture", "stack"]
