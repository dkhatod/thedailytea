"""A listing's reach is negotiated with the page, not fixed by the editor (ADR-0121).

The agenda prints the week ahead. The editor cannot know how much room the page will have, so a
short week left a half-empty Local page while the next fortnight's events waited in More (the
2 December night, a4 p16: 411 px of air, 43 events in More). The material offers (the editor
states the dated rows past the window, up to the format's reach) and the layout asks (the pour
prints whole days into the room the page leaves, never a page for them). Each test states one
rule of that negotiation:

- the editor offers what lies past the window and inside the reach, in time order, and only it;
- the pour prints whole days of the offer into the last page's room, opens no page for them,
  and states what it reached as a `layout.listing_reached` reason;
- the format's reach is a style row: with none, the paper is the old one (the knob test);
- a second listing format reaches with data alone (the second-consumer test).
"""

from __future__ import annotations

from datetime import timedelta

from app.curated.flow import book, cuts_for
from app.curated.flow.book import panel_reserve
from app.curated.styles import load_style
from tests.curated_editor_fixtures import DAY, edit, edition, facts
from tests.test_curated_agenda import _desk, _event


def _paper(style, *events):
    lead = facts("lead", minutes=8, words=1600, source="src1", title="The pier reopens")
    pool = (lead, *events)
    plan = edit(
        edition(*pool, source_desks={"src1": "news", "events": "local"}),
        style=style,
    )
    return plan, {item.item_id: item for item in pool}


def _week_and_fortnight():
    """Three shows today, then one show a day for the next fortnight (reach 28 holds them all)."""
    today = [_event(f"d{n}", day=DAY, hour=18 + n, title=f"Show {n}") for n in range(3)]
    later = [
        _event(f"x{n:02d}", day=DAY + timedelta(days=8 + n), title=f"Later {n:02d}")
        for n in range(14)
    ]
    return today, later


def _without_reach(style):
    agenda = style.formats["agenda"].model_copy(update={"listing_reach_days": None})
    return style.model_copy(update={"formats": {**style.formats, "agenda": agenda}})


def _local_pages(paper):
    """The sheets the Local desk prints on (More names the leftovers on its own pages)."""
    return [page for page in paper.pages if page.desk == "local"]


def _printed(paper) -> set[str]:
    return {
        primitive.item_id
        for page in _local_pages(paper)
        for primitive in page.primitives
        if primitive.item_id
    }


def test_the_editor_offers_what_lies_past_the_window_inside_the_reach() -> None:
    style = load_style()
    today, later = _week_and_fortnight()
    far = _event("far", day=DAY + timedelta(days=60), title="Far off")
    plan, _ = _paper(style, *today, *later, far)
    local = _desk(plan, "local")
    assert local.item_ids == ["d0", "d1", "d2"]
    # The reach is the style's row: 28 days holds the fortnight and refuses day 60.
    assert local.offers == [event.item_id for event in later]
    assert "far" not in local.offers


def test_the_pour_spends_the_pages_room_on_whole_days_and_opens_no_page() -> None:
    style = load_style()
    today, later = _week_and_fortnight()
    plan, pool = _paper(style, *today, *later)
    reached = book.compose(style=style, plan=plan, facts=pool, cuts=cuts_for(style))
    old_style = _without_reach(style)
    old_plan, old_pool = _paper(old_style, *today, *later)
    old = book.compose(style=old_style, plan=old_plan, facts=old_pool, cuts=cuts_for(old_style))

    offered = [event.item_id for event in later]
    printed = [one for one in offered if one in _printed(reached)]
    assert printed, "the page left room and the material offered rows: some must print"
    # Whole days, in time order: what printed is a prefix of what was offered.
    assert printed == offered[: len(printed)]
    # The room is the page's own: no page was opened for the offered days.
    assert len(reached.pages) == len(old.pages)
    # What printed leaves the page's foot spent: under one day's block (110 px) of air, once
    # the room the end panel keeps is taken out (Local is the last desk of this small paper).
    frame = next(one for one in style.frames if one.frame_id == "a4")
    panel = panel_reserve(style, plan, pool, cuts_for(style), frame)
    last = _local_pages(reached)[-1]
    assert last.slack_px - panel < 110, (last.slack_px, panel)
    assert not set(offered) & _printed(old)


def test_the_reach_states_its_reason_and_its_knob() -> None:
    style = load_style()
    today, later = _week_and_fortnight()
    plan, pool = _paper(style, *today, *later)
    paper = book.compose(style=style, plan=plan, facts=pool, cuts=cuts_for(style))
    stated = [one for one in paper.findings if one.code == "layout.listing_reached"]
    assert len(stated) == 1
    assert stated[0].kind == "layout"
    params = stated[0].params
    assert params["desk"] == "local"
    assert params["window_days"] == 7
    assert params["reach_days"] == 28
    assert params["rows"] >= 1
    assert params["rows"] == len([e for e in later if e.item_id in _printed(paper)])


def test_without_a_reach_the_paper_is_the_old_paper() -> None:
    """The knob test: only the style row changes, and the later days stay in More."""
    style = _without_reach(load_style())
    today, later = _week_and_fortnight()
    plan, pool = _paper(style, *today, *later)
    assert _desk(plan, "local").offers == []
    paper = book.compose(style=style, plan=plan, facts=pool, cuts=cuts_for(style))
    assert not [one for one in paper.findings if one.code == "layout.listing_reached"]
    assert not {event.item_id for event in later} & _printed(paper)


def test_a_second_listing_desk_reaches_on_data_alone() -> None:
    """The second consumer: a desk and a format that exist only as style rows reach the same way.

    Nothing in the editor, the build or the pour names `local` or `agenda`: a "gigs" desk claims
    events from its own source, prints in a "calendar" format with a shorter window and reach,
    and the page asks the material for whole days exactly as Local does.
    """
    base = load_style()
    agenda = base.formats["agenda"]
    calendar = agenda.model_copy(update={"listing_days": 3, "listing_reach_days": 20})
    local = next(row for row in base.desks if row.id == "local")
    gigs = local.model_copy(
        update={"id": "gigs", "name": "Gigs", "format": "calendar", "position": 3, "claim": ()}
    )
    desks = tuple(row for row in base.desks if row.id != "local") + (gigs,)
    style = base.model_copy(
        update={"formats": {**base.formats, "calendar": calendar}, "desks": desks}
    )
    today = [_event(f"g{n}", day=DAY, hour=18 + n, source="gigs", title=f"Gig {n}") for n in range(3)]
    later = [
        _event(f"y{n:02d}", day=DAY + timedelta(days=4 + n), source="gigs", title=f"Next {n:02d}")
        for n in range(12)
    ]
    lead = facts("lead", minutes=8, words=1600, source="src1", title="The pier reopens")
    pool = (lead, *today, *later)
    plan = edit(edition(*pool, source_desks={"src1": "news", "gigs": "gigs"}), style=style)
    desk = _desk(plan, "gigs")
    assert desk.offers == [one.item_id for one in later]
    paper = book.compose(
        style=style, plan=plan, facts={one.item_id: one for one in pool}, cuts=cuts_for(style)
    )
    stated = [one for one in paper.findings if one.code == "layout.listing_reached"]
    assert [one.params["desk"] for one in stated] == ["gigs"]
    assert stated[0].params["window_days"] == 3
    assert stated[0].params["reach_days"] == 20
