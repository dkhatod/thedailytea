"""Reading-page foot holes: counted More rows and the unmarked-hole floor.

The RC3 fixture gaps are reading pages whose run ended without an end mark. A page-end band
may fill them from More when the style states its counted-row fallback; the unmarked hole
floor is a style word row, never a code constant. A band also never repeats a normalized title
already on its page or elsewhere in the same band. The non-owner body isolation of D59 §13
stays strict: own_end still refuses another piece's body lines on a page that already prints a
body.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from app.curated.contracts.editorial import RundownMore
from app.curated.contracts.page_plan import Page, PagePlan, Primitive, TextLine
from app.curated.flow.book import cuts_for
from app.curated.flow.columns import Item
from app.curated.flow.page_end_band import counted_rows, title_rows
from app.curated.flow.pages import page_end
from app.curated.flow.pour.pour_membership import own_end
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts

STYLE = load_style()
CUTS = cuts_for(STYLE)
BRIEF = "A harbour crew counted the boats that came home. The pier was rebuilt the next spring."


def _style(base: Any = STYLE, *, labels: dict[str, str] | None = None) -> Any:
    shape = base.pages.shape("long")
    forms = [
        one.model_copy(update={"min_share": 0.10}) if one.name == "briefs" else one
        for one in shape.band_forms
    ]
    shape = shape.model_copy(
        update={"band_forms": forms, "band_max_per_edition": 8, "band_spread_gap": 0}
    )
    return base.model_copy(
        update={
            "labels": {**base.labels, **(labels or {})},
            "pages": base.pages.model_copy(update={"shapes": {**base.pages.shapes, "long": shape}}),
        }
    )


def _line(item_id: str, bottom: int) -> Primitive:
    return Primitive(
        type="text",
        role="body",
        x_px=74,
        y_px=bottom - 54,
        w_px=646,
        h_px=54,
        cut=STYLE.fonts[STYLE.types["body"].cut].metrics_id,
        size_px=18.0,
        line_px=27.0,
        lines=[TextLine(text="the words this line sets", width_px=646)],
        item_id=item_id,
        group_id="body:0",
    )


def _more_plan(onpage: Any, spare: Any) -> Any:
    plan = edit(edition(onpage, spare))
    desks: Any = [SimpleNamespace(desk_id="news", item_ids=[onpage.item_id, spare.item_id])]
    more = RundownMore(
        source_id=spare.source_id,
        source_name=spare.outlet or spare.source_id,
        desk_id="news",
        count=1,
        item_ids=[spare.item_id],
        capped_count=0,
    )
    return plan.model_copy(
        update={
            "desks": desks,
            "order": [onpage.item_id, spare.item_id],
            "rundown_more": (*plan.rundown_more, more),
        }
    )


def _hole_plan(*, air: bool = False) -> tuple[PagePlan, Any, dict[str, Any], str]:
    spare = facts("spare", minutes=6, words=600, title="A spare reading").model_copy(
        update={"brief": None, "deck": None, "body": ()}
    )
    onpage = facts("onpage", minutes=6, words=600)
    plan = _more_plan(onpage, spare)
    frame = next(one for one in STYLE.frames if one.frame_id == "a4")
    foot = frame.height_px - frame.margin_bottom_px
    bottom = round(foot * 0.83)
    page = Page(
        n=3,
        role="body",
        slack_px=5,
        desk="news",
        air=air,
        primitives=[_line("onpage", bottom)],
    )
    paper = PagePlan.model_construct(
        edition_id="slack",
        frame_id="a4",
        pages=[page],
        printed_bodies={},
        findings=[],
    )
    return paper, plan, {item.item_id: item for item in (onpage, spare)}, "spare"


def _bands(closed: PagePlan) -> list[Primitive]:
    return [
        one
        for page in closed.pages
        for one in page.primitives
        if (one.group_id or "").startswith(("preview:band:", "band:"))
    ]


def test_a_small_unmarked_reading_hole_takes_counted_more_rows() -> None:
    paper, plan, known, spare = _hole_plan()
    closed = page_end.fill_last_page(paper, plan, _style(), known, CUTS)
    bands = _bands(closed)
    assert bands, "the style's counted fallback bids in the small unmarked reading hole"
    assert {one.item_id for one in bands if one.item_id} == {spare}
    chosen = [
        one
        for one in closed.findings
        if one.code == "page_end.band_form" and one.params.get("cause") == "chosen_counted"
    ]
    assert chosen and chosen[0].params["form"] == "briefs"
    assert chosen[0].params["page"] == 3


def test_the_unmarked_floor_and_counted_rows_are_style_rows() -> None:
    paper, plan, known, _spare = _hole_plan()
    no_floor = _style(labels={"page_end.band.unmarked_floor_share": "0.18"})
    closed = page_end.fill_last_page(paper, plan, no_floor, known, CUTS)
    assert not _bands(closed), (
        "the shape floor refuses a 0.17 hole when the word row does not lower it"
    )
    no_counted = _style(labels={"page_end.band.counted_rows": "no"})
    refused = page_end.fill_last_page(paper, plan, no_counted, known, CUTS)
    assert not _bands(refused), "the words row turns the counted fallback off"
    assert any(
        one.code == "page_end.band_form" and one.params.get("page") == 3 for one in refused.findings
    )


def test_an_unmarked_air_page_can_still_be_offered_a_band() -> None:
    paper, plan, known, _spare = _hole_plan(air=True)
    closed = page_end.fill_last_page(paper, plan, _style(), known, CUTS)
    assert _bands(closed), "a stock/lead reading page whose run ended is offered its own band"


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_the_unmarked_floor_and_counted_rows_serve_a_second_frame(frame_id: str) -> None:
    style = _style()
    frame = next(one for one in style.frames if one.frame_id == frame_id)
    foot = frame.height_px - frame.margin_bottom_px
    bottom = round(foot * 0.83)
    spare = facts("spare", minutes=6, words=600, title="A spare reading").model_copy(
        update={"brief": None, "deck": None, "body": ()}
    )
    onpage = facts("onpage", minutes=6, words=600)
    plan = _more_plan(onpage, spare)
    page = Page(n=3, role="body", slack_px=5, desk="news", primitives=[_line("onpage", bottom)])
    paper = PagePlan.model_construct(
        edition_id="slack", frame_id=frame_id, pages=[page], printed_bodies={}, findings=[]
    )
    known = {item.item_id: item for item in (onpage, spare)}
    closed = page_end.fill_last_page(paper, plan, style, known, CUTS)
    assert _bands(closed), f"{frame_id}: the same two word rows fill the same share hole"
    assert any(
        one.code == "page_end.band_form" and one.params.get("cause") == "chosen_counted"
        for one in closed.findings
    )


def test_the_same_rows_serve_the_evening_tabloid_consumer() -> None:
    from app.curated.style_packs import PACKS, pack_style

    base = pack_style(PACKS / "evening_paper")
    style = _style(base)
    frame = next(one for one in style.frames if one.frame_id == "tabloid")
    bottom = round((frame.height_px - frame.margin_bottom_px) * 0.83)
    spare = facts("spare", minutes=6, words=600, title="A spare reading").model_copy(
        update={"brief": None, "deck": None, "body": ()}
    )
    onpage = facts("onpage", minutes=6, words=600)
    plan = _more_plan(onpage, spare)
    page = Page(n=3, role="body", slack_px=5, desk="news", primitives=[_line("onpage", bottom)])
    paper = PagePlan.model_construct(
        edition_id="slack", frame_id="tabloid", pages=[page], printed_bodies={}, findings=[]
    )
    known = {item.item_id: item for item in (onpage, spare)}
    closed = page_end.fill_last_page(paper, plan, style, known, CUTS)
    assert _bands(closed), "tabloid takes the same rows as the a4 and phone frames"


def test_counted_rows_take_only_stories_with_no_summary_words() -> None:
    bare = facts("bare", minutes=5, words=500).model_copy(
        update={"brief": None, "deck": None, "body": ()}
    )
    briefed = facts("briefed", minutes=5, words=500).model_copy(update={"brief": BRIEF})
    known = {one.item_id: one for one in (bare, briefed)}
    assert counted_rows(STYLE, known, ["bare", "briefed"]) == ["bare"]
    assert title_rows(STYLE, known, ["bare", "briefed"]) == ["bare", "briefed"]
    off = _style(labels={"page_end.band.counted_rows": "no"})
    assert counted_rows(off, known, ["bare", "briefed"]) == []


def test_a_band_never_repeats_a_title_already_on_its_page() -> None:
    onpage = facts("onpage", minutes=6, words=600, title="Harbour Wall Report")
    same = facts("same", minutes=6, words=600, title="Harbour Wall Report").model_copy(
        update={"brief": BRIEF}
    )
    fresh = facts("fresh", minutes=6, words=600, title="Lifeboat Paint Order").model_copy(
        update={"brief": BRIEF}
    )
    plan = edit(edition(onpage, same, fresh))
    desks: Any = [SimpleNamespace(desk_id="news", item_ids=["onpage", "same", "fresh"])]
    plan = plan.model_copy(update={"desks": desks, "order": ["onpage", "same", "fresh"]})
    frame = next(one for one in STYLE.frames if one.frame_id == "a4")
    bottom = round((frame.height_px - frame.margin_bottom_px) * 0.83)
    page = Page(n=3, role="body", slack_px=5, desk="news", primitives=[_line("onpage", bottom)])
    paper = PagePlan.model_construct(
        edition_id="dup", frame_id="a4", pages=[page], printed_bodies={}, findings=[]
    )
    known = {one.item_id: one for one in (onpage, same, fresh)}
    closed = page_end.fill_last_page(paper, plan, _style(), known, CUTS)
    assert {one.item_id for one in _bands(closed) if one.item_id} == {"fresh"}
    duplicates = [one for one in closed.findings if one.code == "page_end.band_title_duplicate"]
    assert duplicates
    assert duplicates[0].params == {
        "item": "same",
        "page": 3,
        "cause": "title_duplicate",
        "matches": "onpage",
    }


def test_a_band_never_repeats_a_title_inside_itself() -> None:
    onpage = facts("onpage", minutes=6, words=600, title="Open Thread")
    first = facts("first", minutes=6, words=600, title="Night Bus Notes").model_copy(
        update={"brief": BRIEF}
    )
    second = facts("second", minutes=6, words=600, title="Night Bus Notes").model_copy(
        update={"brief": BRIEF}
    )
    plan = edit(edition(onpage, first, second))
    desks: Any = [SimpleNamespace(desk_id="news", item_ids=["onpage", "first", "second"])]
    plan = plan.model_copy(update={"desks": desks, "order": ["onpage", "first", "second"]})
    frame = next(one for one in STYLE.frames if one.frame_id == "a4")
    bottom = round((frame.height_px - frame.margin_bottom_px) * 0.83)
    page = Page(n=3, role="body", slack_px=5, desk="news", primitives=[_line("onpage", bottom)])
    paper = PagePlan.model_construct(
        edition_id="dup2", frame_id="a4", pages=[page], printed_bodies={}, findings=[]
    )
    known = {one.item_id: one for one in (onpage, first, second)}
    closed = page_end.fill_last_page(paper, plan, _style(), known, CUTS)
    printed = {one.item_id for one in _bands(closed) if one.item_id}
    assert printed == {"first"}
    duplicates = [one for one in closed.findings if one.code == "page_end.band_title_duplicate"]
    assert duplicates and duplicates[0].params["item"] == "second"
    assert duplicates[0].params["matches"] == "first"


def test_another_piece_s_body_still_never_enters_an_owned_reading_page() -> None:
    own = Item(kind="line", height_px=24, group_id="body:0", item_id="a")
    other = Item(kind="line", height_px=24, group_id="body:0", item_id="b")
    assert own_end([own, other], 0, "a") == 1
    assert own_end([own, other], 0, "") == 1
