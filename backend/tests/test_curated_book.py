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
from app.curated.flow.furniture.head import inset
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


@pytest.mark.parametrize("edition", sorted(EDITIONS))
def test_a_printed_page_number_is_the_page_the_item_prints_on(edition: str) -> None:
    """The cover and the contents print these numbers for a reader (`check.mjs`'s refs row).

    A page reference is measured off the finished body, never off the page the section
    starts on: the rundown often runs onto a further page, and a number a reader cannot turn
    to is the one wrong thing a contents page can do.
    """
    plan_ed = next(e for e in load_editions() if e.edition_id == EDITIONS[edition])
    made = compose(style=style(), plan=plan_ed, facts=load_facts(), frame_id="a4")
    where: dict[str, int] = {}
    for page in made.pages:
        if page.role != "body":
            continue
        for primitive in page.primitives:
            item_id = primitive.item_id
            starts = primitive.block_index is not None or primitive.group_id is not None
            if item_id is not None and primitive.note_n is None and starts:
                where.setdefault(item_id, page.n)
    wrong = [
        (page.n, item_id, printed, where.get(item_id))
        for page in made.pages
        for item_id, printed in page.refs.items()
        if item_id in where and where[item_id] != printed
    ]
    assert not wrong, f"{edition}: (on page, item, printed, prints on) {wrong[:4]}"


def test_the_end_panel_closes_the_last_page() -> None:
    """§7.6: the panel ends the edition, on the last page or on a stock back cover."""
    last = plan().pages[-1]
    assert _has_panel(last), "the end panel is not on the edition's last page"
    if last.section == "end":
        assert last.stock is True, "a back cover is on the stock colour"


def test_the_panel_never_stands_in_less_room_than_it_needs() -> None:
    """§7.6: the room the panel is given is enough for the panel it chose.

    A form taller than the room it stands in would print past the foot of the page, which is
    the one thing a panel may never do: the smallest form and then the back cover are the ways
    out, and the record says which was taken.
    """
    for record in _panel_records(plan().pages[-1]):
        assert record.params["panel_px"] <= record.params["room_px"], record


def _panel_records(page: Any) -> list[Any]:
    """The page's end-panel fit records, which say the room, the form and the panel's height."""
    return [record for record in page.fit if record.code.startswith("fit.end_panel")]


def _has_panel(page: Any) -> bool:
    return bool(_panel(page))


def _panel(page: Any) -> list[Any]:
    """The primitives the end panel prints: its computed number lines carry a group."""
    return [p for p in page.primitives if (p.group_id or "").startswith("numbers:")]


#: The content box a page stands in, by what kind of page it is (page kit §2, §7.7).
ROLE = {"cover": "cover", "contents": "contents", "back cover": "back-cover"}


def role_of(page: Any) -> str:
    """Which content box this page stands in: a body page's flow, or a page with no head."""
    if page.section == "end":
        return ROLE["back cover"]
    return ROLE.get(page.role, "body")


@pytest.mark.parametrize("edition", sorted(EDITIONS))
def test_every_edition_ends_inside_its_page(edition: str) -> None:
    """Nothing a page prints leaves the box its role gives it: the flow, or the whole page.

    A page that prints no running head — the cover, the back cover — may use the page's own
    inset, 56 px from the top and 30 px from the foot; every other page lives in the flow.
    """
    plan_ed = next(e for e in load_editions() if e.edition_id == EDITIONS[edition])
    composed = compose(style=style(), plan=plan_ed, facts=load_facts(), frame_id="a4")
    past: list[tuple[int, str, int]] = []
    for page in composed.pages:
        if page.finding is not None:
            continue
        box = inset(style(), frame(), role_of(page))
        deepest = max((p.y_px + p.h_px for p in page.primitives), default=0)
        if deepest > box.bottom_px:
            past.append((page.n, role_of(page), deepest))
    assert not past, f"{edition}: (page, role, deepest) past its box: {past}"
