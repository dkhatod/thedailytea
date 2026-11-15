"""The book: the edition as one page plan, cover to end panel (plan step 2).

`pour.py` decides where a section's lines go; this file decides what stands around them —
the cover, the contents, the room kept for the end panel, and the back cover it takes when
the edition's last page cannot hold it (page kit §7.6). The seven editions' page-by-page
oracle is `test_curated_parity.py`; these tests pin the book's own rules on one edition.
"""

from __future__ import annotations

from functools import cache
from typing import Any

import pytest

from app.curated.contracts.page_plan import PagePlan
from app.curated.flow import compose
from app.curated.styles import load_style
from app.curated.typeset import Cut, load_cut
from tests.curated_fixture import EDITIONS, load_editions, load_facts

#: The edition this file reads: five features, so it has a contents page and a back cover.
EDITION = "reading"


@cache
def style() -> Any:
    return load_style()


@cache
def frame() -> Any:
    return next(f for f in style().frames if f.frame_id == "a4")


@cache
def cuts() -> dict[str, Cut]:
    return {font.metrics_id: load_cut(font.metrics_id) for font in style().fonts.values()}


@cache
def plan() -> PagePlan:
    edition = next(e for e in load_editions() if e.edition_id == EDITIONS[EDITION])
    return compose(style=style(), plan=edition, facts=load_facts(), frame_id="a4")


def bottom() -> int:
    """The foot of the flow, where a page's content may end."""
    return frame().height_px - frame().margin_bottom_px


def page_of(plan_: PagePlan, n: int) -> Any:
    return next(page for page in plan_.pages if page.n == n)


def test_the_cover_lists_the_other_features_with_the_page_they_print_on() -> None:
    """§5: the cover names the other features with the page each one starts on.

    A cover with a 3:2 picture cannot hold every feature inside the frame's content box: the
    mockup's own page is `data-inset="56 74 30 74"` (1037 px), and the cover prints no
    running head, while paper.json's a4 frame is 136 + 75 = 912. Lane B therefore lists what
    fits and records the cut as `Page.finding` (`fit.cover_list_cut`); this test asks for the
    prefix and the record, and `test_curated_furniture` owns the finding itself.
    """
    edition = next(e for e in load_editions() if e.edition_id == EDITIONS[EDITION])
    cover = plan().pages[0]
    assert cover.role == "cover" and cover.n == 1
    printed = {
        primitive.item_id
        for primitive in cover.primitives
        if primitive.item_id is not None and primitive.note_n is None
    }
    others = [feature.item_id for feature in edition.features[1:]]
    listed = [item_id for item_id in others if item_id in printed]
    assert listed == others[: len(listed)], "the cover skips a feature"
    assert listed, "the cover lists no other feature"
    if len(listed) < len(others):
        assert cover.finding is not None, "a cut list must say why (Page.finding)"
        assert cover.finding.params["listed"] == len(listed)
    assert edition.lead not in others


def test_the_contents_names_every_feature_with_its_page() -> None:
    """§5: the contents lists the features in reading order; the reader can turn to them."""
    edition = next(e for e in load_editions() if e.edition_id == EDITIONS[EDITION])
    contents = plan().pages[1]
    assert contents.role == "contents" and contents.n == 2
    printed = {
        primitive.item_id
        for primitive in contents.primitives
        if primitive.item_id is not None and primitive.note_n is None
    }
    assert {feature.item_id for feature in edition.features} <= printed


def test_the_end_panel_closes_the_edition_on_a_stock_page() -> None:
    """§7.6: the edition ends on its stock colour, with the panel that closes it."""
    last = plan().pages[-1]
    assert last.stock is True
    assert last.section == "end"
    assert last.primitives, "the end panel prints nothing"


def test_the_panel_shares_the_last_page_only_when_the_room_allows_it() -> None:
    """§7.6: the panel takes whatever room the last page leaves, or the back cover.

    It stands on the edition's last page when the room under the last row is at least the
    band's; otherwise the panel opens a page of its own, on the stock colour.
    """
    last = plan().pages[-1]
    assert _has_panel(last), "the end panel is not on the edition's last page"
    if last.section == "end":
        assert last.stock is True, "the back cover is on the stock colour"
        return
    room = _room_recorded(last)
    assert room >= style().pages.end.min_band_px, room


def _room_recorded(page: Any) -> int:
    """The room the book says the panel took, off the page's fit record."""
    for record in page.fit:
        if record.code == "fit.end_panel_closes_the_page":
            return int(record.params["room_px"])
    raise AssertionError(f"page {page.n} prints the panel with no record of its room")


def _has_panel(page: Any) -> bool:
    return bool(_panel(page))


def _panel(page: Any) -> list[Any]:
    """The primitives the end panel prints: its computed number lines carry a group."""
    return [p for p in page.primitives if (p.group_id or "").startswith("numbers:")]


@pytest.mark.parametrize("edition", sorted(EDITIONS))
def test_every_edition_ends_inside_the_frame(edition: str) -> None:
    """Nothing a page prints reaches past the foot of the flow."""
    plan_ed = next(e for e in load_editions() if e.edition_id == EDITIONS[edition])
    composed = compose(style=style(), plan=plan_ed, facts=load_facts(), frame_id="a4")
    past = [
        (page.n, deepest)
        for page in composed.pages
        if page.finding is None
        and (deepest := max((p.y_px + p.h_px for p in page.primitives), default=0)) > bottom()
    ]
    assert not past, f"{edition}: (page, deepest) past {bottom()}: {past}"
