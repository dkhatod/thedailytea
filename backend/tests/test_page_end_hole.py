"""A page whose run has ended is a hole, whether or not it printed an end mark (owner).

1 Dec a4 p21 and p28 close on 479 and 539 px of air under their closing rules and print no end
mark: p21 carries an uncut read's last words, p28 a briefing's last row and its picture. Every
offer in the page-end ladder was gated on a story's end mark, so neither page was asked whether
it wanted a band, its own picture, or simply stated air. The ruling is that the constraint is
page-level: a page that would close with a trailing rule and no body under it, or with a foot
gap past the threshold, offers that space to the ladder.

These are the two proofs the widening needs: the page-level predicate itself (what a hole is,
and the four things that are not one), and a briefing page reaching the ladder in its own right.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from app.curated.contracts.minutes import LedgerNumber
from app.curated.contracts.page_plan import EndMark, Page, PagePlan, Primitive, TextLine
from app.curated.flow.book import cuts_for
from app.curated.flow.pages import page_end
from app.curated.flow.pages.page_end_hole import continues, page_holes, run_ended
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts

STYLE = load_style()
CUTS = cuts_for(STYLE)
FRAME = next(one for one in STYLE.frames if one.frame_id == "a4")
FOOT = FRAME.height_px - FRAME.margin_bottom_px


def _line(item_id: str, bottom: int, *, group: str = "body:0", mark: bool = False) -> Primitive:
    """One printed line of a story, its ink ending at `bottom` px."""
    return Primitive(
        type="text",
        role="body",
        x_px=74,
        y_px=bottom - 54,
        w_px=306,
        h_px=54,
        cut=STYLE.fonts[STYLE.types["body"].cut].metrics_id,
        size_px=18.0,
        line_px=27.0,
        lines=[TextLine(text="the words this line sets", width_px=306)],
        item_id=item_id,
        group_id=group,
        end_mark=EndMark(size_px=11.0) if mark else None,
    )


def _rule(bottom: int) -> Primitive:
    """The closing rule a run leaves at the foot of its page, across the measure."""
    return Primitive(type="rule", role="rule", x_px=74, y_px=bottom - 1, w_px=646, h_px=1)


def _page(n: int, primitives: list[Primitive], *, desk: str = "news", air: bool = False) -> Page:
    return Page(n=n, role="body", slack_px=0, primitives=primitives, desk=desk, air=air)


def _paper(*pages: Page) -> PagePlan:
    return PagePlan.model_construct(
        edition_id="hole", frame_id="a4", pages=list(pages), printed_bodies={}, findings=[]
    )


def test_a_page_is_a_hole_when_its_run_has_ended_and_no_mark_closed_it() -> None:
    """The predicate, on the five pages that decide it.

    p5 ends a briefing run under a closing rule and reaches 479 px of room (1 Dec a4 p21).
    p6 is continued by p7's body, so its run has not ended. p7 ends its run but keeps under
    `band_min_share` of the sheet. p8's story is quoted on the breather page p9 (`air:`), which
    re-uses it without continuing the run. p10 closed on an end mark: that is `page_end`'s own
    path, and it also offers the coda and the article's own picture.
    """
    paper = _paper(
        _page(5, [_line("brief", 539), _rule(540)]),
        _page(6, [_line("cont", 407)]),
        _page(7, [_line("cont", 1000)]),
        _page(8, [_line("quoted", 480)]),
        _page(9, [_line("quoted", 272, group="air:quoted")], desk="", air=True),
        _page(10, [_line("marked", 480, mark=True)]),
    )
    assert page_holes(paper, FRAME, 0.18) == {5: 540, 8: 480}


def test_a_run_that_goes_on_names_the_nearest_page_that_carries_it() -> None:
    """`continues` is the other half of `run_ended`, from one backward pass, so the two cannot
    disagree: a page is in one exactly when it is in the other's complement.

    p5 ends a briefing under its rule; p6's read is carried on by p7; p7 ends it; p8's story is
    quoted on the breather page p9 (`air:`), which re-uses it without continuing the run — 1 Dec
    a4 p28's briefing is quoted on p30 and its run still ended on p28.
    """
    paper = _paper(
        _page(5, [_line("brief", 539), _rule(540)]),
        _page(6, [_line("cont", 407)]),
        _page(7, [_line("cont", 1000)]),
        _page(8, [_line("quoted", 480)]),
        _page(9, [_line("quoted", 272, group="air:quoted")], desk="", air=True),
    )
    assert continues(paper) == {6: 7}
    assert run_ended(paper) == {5, 7, 8, 9}
    assert run_ended(paper) == {page.n for page in paper.pages if page.n not in continues(paper)}


def test_the_nearest_page_continues_a_run_and_not_the_last_one() -> None:
    """A reader turns to the next page, so p1's run goes on at p2 even though p3 carries it too."""
    paper = _paper(
        _page(1, [_line("long", 300)]),
        _page(2, [_line("long", 300)]),
        _page(3, [_line("long", 300)]),
    )
    assert continues(paper) == {1: 2, 2: 3}
    assert run_ended(paper) == {3}


def test_a_page_no_desk_owns_offers_nothing() -> None:
    """A rundown page is two departments' page (`Page.desk` is empty): it is not one desk's
    material to spend, so the band is never offered it."""
    paper = _paper(_page(5, [_line("row", 480)], desk=""))
    assert page_holes(paper, FRAME, 0.18) == {}


def _briefing_paper() -> PagePlan:
    """1 Dec a4 p21 as the pour leaves it: a closing rule pair at 540, and 479 px of air."""
    page = _page(5, [_line("onpage", 491), _rule(491), _rule(539)])
    total: LedgerNumber = LedgerNumber(
        key="item.onpage.cut.c1.total", value=5.0, unit="minutes", sitting_minutes=5
    )
    record = SimpleNamespace(
        item_id="onpage", printed_number=total, total_number=total, end_block=2
    )
    return _paper(page).model_copy(update={"printed_bodies": {"onpage": record}})


#: A brief with sentences: the band prints a line it can cut at a full stop (§15 rule 10).
BRIEF = "A harbour crew counted the boats that came home. The pier was rebuilt the next spring."


def _known() -> dict[str, Any]:
    """The three stories' facts, each with a line a band cell can print."""
    return {
        name: facts(name, minutes=6, words=600).model_copy(update={"brief": BRIEF})
        for name in ("onpage", "spare", "foreign")
    }


def _briefing_plan() -> Any:
    """The news desk owns the page's story and the spare one; another desk owns the foreign one."""
    items = [_known()[name] for name in ("onpage", "spare", "foreign")]
    plan = edit(edition(*items))
    desks = [
        SimpleNamespace(desk_id="news", item_ids=["onpage", "spare"]),
        SimpleNamespace(desk_id="other", item_ids=["foreign"]),
    ]
    return plan.model_copy(update={"desks": desks, "order": [one.item_id for one in items]})


def test_a_briefing_page_that_ends_its_run_is_offered_the_band() -> None:
    """The 1 Dec a4 p21 case: no end mark, so the ladder never saw the hole. It sees it now."""
    paper = _briefing_paper()
    known = _known()
    closed = page_end.fill_last_page(paper, _briefing_plan(), STYLE, known, CUTS)
    page = closed.pages[0]
    band = [one for one in page.primitives if "band:desk:news" in (one.group_id or "")]
    assert band, "a page whose run has ended offers its room to the band"
    seat = [reason for reason in closed.findings if reason.code == "page_end.band_form"]
    assert seat and seat[-1].params["item"] == "desk:news"
    assert seat[-1].params["page"] == 5
    assert seat[-1].params["cause"] == "chosen"


def test_a_band_on_a_briefing_page_names_only_that_desk_s_own_unprinted_story() -> None:
    """The page keeps its own items: the spare news story may bid, another desk's may not.

    A briefing page's band is still 'From More' inside one desk's ownership, so the foreign
    story — unprinted and in the same pool — is never offered to the news desk's page.
    """
    paper = _briefing_paper()
    known = _known()
    closed = page_end.fill_last_page(paper, _briefing_plan(), STYLE, known, CUTS)
    printed = {
        one.item_id
        for one in closed.pages[0].primitives
        if "band:desk:news" in (one.group_id or "") and one.item_id
    }
    assert printed == {"spare"}


def test_a_feature_opener_page_carries_a_run_to_its_body_page() -> None:
    """A page whose title/plate opens a story is not a hole; its body page continues it."""
    title = _line("x", 160).model_copy(
        update={"role": "title", "item_id": None, "open_item_id": "film", "group_id": None}
    )
    plate = _line("film", 600).model_copy(update={"group_id": "exhibit:story"})
    paper = _paper(
        _page(7, [title, plate]),
        _page(8, [_line("film", 600, group="body:1")]),
        _page(9, [_line("film", 600, group="body:2")]),
    )
    assert continues(paper) == {7: 8, 8: 9}
    assert run_ended(paper) == {9}
    assert 7 not in page_holes(paper, FRAME, 0.18)
