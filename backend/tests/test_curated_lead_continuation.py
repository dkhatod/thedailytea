"""Oversized lead words reach the actual composed phone pages in order."""

from __future__ import annotations

import pytest

from app.curated.critic import check
from app.curated.flow import compose
from app.curated.flow.furniture.head import RUNNING_HEAD_GROUP
from app.curated.probes.review import real_day_plans
from app.curated.styles import load_style
from tests.test_curated_exhibit import STYLE, _plan, _story_facts


@pytest.mark.parametrize(("title_count", "deck_count"), [(30, 20), (80, 45)])
def test_a_long_phone_lead_continues_without_crossing_the_foot(
    title_count: int, deck_count: int
) -> None:
    source = next((row for row in real_day_plans() if row[0] == "live-2026-11-16-desks"), None)
    if source is None:
        pytest.skip("the captured live corpus is not in this checkout")
    _, plan, pool = source
    facts = {item.item_id: item for item in pool}
    assert plan.lead is not None
    lead = facts[plan.lead]
    title = " ".join(["Democracy"] * title_count)
    deck = " ".join(["Evidence"] * deck_count)
    facts[lead.item_id] = lead.model_copy(update={"title": title, "deck": deck})
    style = load_style()
    frame = next(frame for frame in style.frames if frame.frame_id == "phone")
    result = compose(style=style, plan=plan, facts=facts, frame_id="phone")
    pages = [page for page in result.pages if page.role == "body"]
    primitives = [(page.n, part) for page in pages for part in page.primitives]
    words = [
        (n, part)
        for n, part in primitives
        if part.role in ("title", "deck")
        and any(line.text.startswith(("Democracy", "Evidence")) for line in part.lines)
        # The paper's own "from More" band lists a printed story again, title and length, and
        # GAP-09 records that band as accepted (ADR-0114's tail pool). This oracle is about the
        # lead's HEAD: that it splits across pages in order and never crosses the foot. A row in
        # the tail is the band's business, not the head's, so it is not counted here.
        and not str(part.group_id or "").startswith("more:")
    ]
    assert (
        " ".join(line.text for _, part in words if part.role == "title" for line in part.lines)
        == title
    )
    assert (
        " ".join(line.text for _, part in words if part.role == "deck" for line in part.lines)
        == deck
    )
    assert [part.role for _, part in words] == sorted(
        (part.role for _, part in words), key=lambda role: role != "title"
    )
    # Re-pinned at 2f5f8628, the BodyCut merge dc340399's first measured change:
    # accepted ADR-0088 amendment 13 §4 prints `full`, not `preview`, so the phone's
    # token sheet fitted 30 title + 20 deck words on page 11. ADR-0088 amendment 20
    # then gives the lead its own 2-3 minute window; the shorter body moves the last
    # line to page 12. The word-order, type-size, body-order and no-overprint checks
    # below still hold on both pages.
    if (title_count, deck_count) == (30, 20):
        assert len({n for n, _ in words}) == 2
    else:
        assert len({n for n, _ in words}) > 1
    lead_pages = {n for n, _ in words}
    assert not [
        (row.page, row.code)
        for row in check(result, plan, facts, style)
        if row.page in lead_pages and row.code in {"frame.outside", "furniture.overprint"}
    ]
    body = [
        (n, part) for n, part in primitives if part.role == "body" and part.item_id == lead.item_id
    ]
    assert body and body[0][0] >= words[-1][0]
    # Re-pinned by the token sheet (D2): the phone's lead title is its own cell (30/32), not
    # 75 % of A4's 52. The floor is the sheet's phone cell for the role.
    floor = frame.type_scale.spec("lead-title", style.types["lead-title"]).size_px
    assert all(
        part.size_px is not None and part.size_px >= floor
        for _, part in words
        if part.role == "title"
    )
    foot = frame.height_px - frame.margin_bottom_px
    assert not [
        (n, part.role, part.y_px + part.h_px - foot)
        for n, part in primitives
        if part.role != "folio"
        and part.group_id != RUNNING_HEAD_GROUP
        and part.y_px + part.h_px > foot
    ]


def test_oversized_lead_keeps_a_three_picture_plate_usable_and_together() -> None:
    """Three pictures, one page, numbered — and the title never rides the plate.

    **This retires the plate's key register as an oracle** (`2dc94ab4`): the plate prints its
    frames, a badge on each and its closing rule, and states nothing else. The register it used
    to print was named by the story's own title, so an oversized lead was the case that broke it;
    the ruling that removed it is the same one that left `_register` unreferenced here. What
    survives is what a reader still needs from a plate: the pictures on ONE page, big enough to
    see, numbered in reading order, inside the frame, with the head's words printed above it.
    """
    plan = _plan("reading")
    assert plan.lead is not None
    facts = _story_facts()
    facts[plan.lead] = facts[plan.lead].model_copy(
        update={
            "title": " ".join(["Democracy"] * 30),
            "deck": " ".join(["Evidence"] * 20),
        }
    )
    result = compose(style=STYLE, plan=plan, facts=facts, frame_id="phone")
    pictures = [
        (page.n, part)
        for page in result.pages
        for part in page.primitives
        if part.type == "picture" and part.group_id == "exhibit:story"
    ]
    assert len(pictures) == 3
    assert all(part.h_px >= 32 and part.item_id == plan.lead for _, part in pictures)
    assert len({page for page, _ in pictures}) == 1
    page_number = pictures[0][0]
    page = next(page for page in result.pages if page.n == page_number)
    plate = [part for part in page.primitives if part.group_id == "exhibit:story"]
    badges = [line.text for part in plate if part.role == "label" for line in part.lines]
    assert badges == ["1", "2", "3"]
    # The plate states its pictures' identity: every frame is the lead's own, and no part of the
    # plate carries another item's words.
    assert {part.item_id for part in plate if part.item_id} == {plan.lead}
    frame = next(frame for frame in STYLE.frames if frame.frame_id == "phone")
    foot = frame.height_px - frame.margin_bottom_px
    assert all(part.y_px >= frame.margin_top_px and part.y_px + part.h_px <= foot for part in plate)
    assert not [
        (row.page, row.code)
        for row in check(result, plan, facts, STYLE)
        if row.page == page_number and row.code in {"frame.outside", "furniture.overprint"}
    ]
    title_pages = [
        page.n
        for page in result.pages
        for part in page.primitives
        if part.role == "title" and any("Democracy" in line.text for line in part.lines)
    ]
    assert title_pages and max(title_pages) < page_number
