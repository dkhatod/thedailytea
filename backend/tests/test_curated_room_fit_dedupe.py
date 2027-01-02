"""RC5/RC6: a room prints one title per story and keeps its lead inside its box.

The stored reader's Space Exploration room exposed two pre-existing defects the blind
composer pass reported (F-057/F-058 duplicate heading, F-059 phone p22 clipped past the
page). These tests state the rules that close both: a normalized-title duplicate in a room
is dropped with a structured reason and the higher-ranked story is kept (and accounted for
once), and the lead's title, summary, gauge and note never draw below the content box.
"""

from __future__ import annotations

from app.curated.contracts.desk_records import RoomSpec
from app.curated.contracts.shapes import Coverage
from app.curated.critic import art
from app.curated.flow import book, cuts_for
from app.curated.flow.desk_forms import content_box
from app.curated.flow.topic_room import room
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts
from tests.test_curated_room import _room_pages, _story

P22_TITLE = "SpaceX (SPCX.US) Intensifies Lunar Communications"
EIGHT_OUTLETS = (
    "The Globe and Mail",
    "Reuters",
    "AP",
    "BBC",
    "CNN",
    "NPR",
    "Bloomberg",
    "The Guardian",
)
LONG_BRIEF = (
    "The filing asks regulators to approve a constellation that would carry lunar "
    "communications for a decade and names three launch windows in its public schedule."
)


def _lead_with(title: str, brief: str = "", *, outlets: tuple[str, ...] = ("Moomoo",)):
    one = facts("lead", minutes=1, words=12, source="src1", title=title)
    return one.model_copy(
        update={
            "topics": ("world",),
            "brief": brief,
            "coverage": Coverage(outlets=outlets, position=1),
        }
    )


def _composed_room(style, title: str, *, frame_id: str, brief: str = "", items: int = 14):
    pool = [_story(n, 1) for n in range(1, items)]
    lead = _lead_with(title, brief)
    plan = edit(edition(lead, *pool, source_desks={"src1": "world", "wire": "world"}), style=style)
    by_id = {one.item_id: one for one in (lead, *pool)}
    return book.compose(
        style=style,
        plan=plan,
        facts=by_id,
        cuts=cuts_for(style),
        frame_id=frame_id,
    )


def _content_foot(style, frame_id: str) -> int:
    frame = next(one for one in style.frames if one.frame_id == frame_id)
    return frame.height_px - frame.margin_bottom_px


def test_a_phone_room_lead_and_lower_blocks_never_draw_below_the_content_box() -> None:
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == "phone")
    foot = _content_foot(style, "phone")
    titles = (P22_TITLE, " ".join([P22_TITLE] * 12))
    for title in titles:
        for brief in ("", LONG_BRIEF):
            paper = _composed_room(style, title, frame_id="phone", brief=brief)
            page = _room_pages(paper)[0]
            outside = [
                (one.role, one.group_id, one.y_px + one.h_px)
                for one in page.primitives
                if one.role not in ("folio", "credit")
                and one.type != "picture"
                and (one.y_px + one.h_px > foot or one.y_px < 0)
            ]
            assert not outside, (len(title), bool(brief), outside[:4], foot)
            assert all(
                one.x_px >= 0 and one.x_px + one.w_px <= frame.width_px for one in page.primitives
            ), (len(title), bool(brief))
            folio_y = min(
                (one.y_px for one in page.primitives if one.role == "folio"),
                default=frame.height_px,
            )
            assert all(
                one.y_px + one.h_px <= folio_y for one in page.primitives if one.role != "folio"
            ), (len(title), bool(brief), folio_y)


def test_a_long_lead_is_bounded_on_a4_and_phone_and_states_what_it_clamped() -> None:
    """Second consumer: the same room fit law holds on a4 and phone, by data alone."""
    style = load_style()
    title = " ".join([P22_TITLE] * 14)
    for frame_id in ("a4", "phone"):
        foot = _content_foot(style, frame_id)
        paper = _composed_room(style, title, frame_id=frame_id, brief=LONG_BRIEF)
        page = _room_pages(paper)[0]
        assert not [
            one
            for one in page.primitives
            if one.role not in ("folio", "credit")
            and one.type != "picture"
            and one.y_px + one.h_px > foot
        ], frame_id
        stepped = [one for one in page.reasons if one.code == "room.head_stepped"]
        assert stepped and stepped[0].params["parameter"] == "box_height", (frame_id, page.reasons)
        assert stepped[0].params["to_px"] < stepped[0].params["from_px"], stepped[0].params
        assert stepped[0].params["box_px"] > 0, stepped[0].params
        dropped = {
            one.params["block"]
            for one in page.reasons
            if one.code == "room.block_dropped" and one.params.get("why") == "no_room"
        }
        assert {"note", "gauge", "summary"} <= dropped, (frame_id, dropped, page.reasons)


def _duplicate_paper(style):
    title = "Is SpaceX the Best Space Stock for 2027? Not So Fast"
    keep = _story(0, 8).model_copy(
        update={
            "title": title,
            "brief": "Two brokerages disagree about the same rocket company.",
            "coverage": Coverage(outlets=EIGHT_OUTLETS, position=1),
        }
    )
    drop = _story(1, 1).model_copy(
        update={
            "title": f"  {title.upper()}  ",
            "brief": "A second outlet frames the same headline differently.",
            "coverage": Coverage(outlets=("The Motley Fool",), position=5),
        }
    )
    other = _story(2, 3).model_copy(
        update={
            "title": "A genuinely different space story",
            "coverage": Coverage(outlets=("WESH",), position=3),
        }
    )
    lead = facts("lead", minutes=8, words=1600, source="src1", title="The pier reopens")
    plan = edit(
        edition(lead, keep, drop, other, source_desks={"src1": "news", "wire": "world"}),
        style=style,
    )
    return plan, {one.item_id: one for one in (lead, keep, drop, other)}


def test_a_room_title_duplicate_prints_once_and_keeps_the_higher_ranked_story() -> None:
    style = load_style()
    plan, pool = _duplicate_paper(style)
    paper = book.compose(style=style, plan=plan, facts=pool, cuts=cuts_for(style), frame_id="a4")
    room_pages = _room_pages(paper)
    headings = [
        " ".join(line.text for line in one.lines)
        for page in room_pages
        for one in page.primitives
        if one.role in ("title", "heading")
        and "space stock" in " ".join(line.text for line in one.lines).casefold()
    ]
    assert len(headings) == 1, headings
    printed = {one.item_id for page in room_pages for one in page.primitives if one.item_id}
    assert "w00" in printed, "the higher-ranked item is the one the room keeps"
    assert "w01" not in printed, "the normalized-title duplicate is dropped"
    assert "w02" in printed, "a genuinely different story still prints"
    stated = [
        reason
        for desk in plan.desks
        for reason in desk.reasons
        if reason.code == "duplicate" and reason.params.get("kept") == "w00"
    ]
    assert stated, plan.desks
    assert "title_key" in str(stated[0].params["rule"])
    accounted = [item_id for more in plan.rundown_more for item_id in more.item_ids]
    assert "w01" in accounted, "the dropped duplicate is counted once in More"
    assert "w01" not in [item for one in plan.desks for item in one.item_ids]


def test_the_room_itself_drops_a_normalized_title_duplicate_with_a_reason() -> None:
    style = load_style()
    record = style.desk_row("world")
    assert record is not None
    spec = next(
        one.room
        for one in record.compositions
        if one.form == "room" and isinstance(one.room, RoomSpec) and one.room.mode == "room"
    )
    frame = next(one for one in style.frames if one.frame_id == "phone")
    title = "Is SpaceX the Best Space Stock for 2027? Not So Fast"
    high = _story(0, 8).model_copy(
        update={
            "title": title,
            "brief": "One summary.",
            "coverage": Coverage(outlets=EIGHT_OUTLETS, position=1),
        }
    )
    low = _story(1, 1).model_copy(
        update={
            "title": f" {title.casefold()} ",
            "brief": "Another summary.",
            "coverage": Coverage(outlets=("The Motley Fool",), position=5),
        }
    )
    drawn = room(
        style,
        {one.item_id: one for one in (high, low)},
        [low.item_id, high.item_id],
        box=content_box(frame),
        spec=spec,
        frame=frame,
        topic="World",
    )
    assert drawn.placed == ["w00"], drawn.placed
    assert "w01" not in drawn.left
    dropped = [one for one in drawn.reasons if one.code == "room.title_duplicate"]
    assert len(dropped) == 1
    assert dropped[0].params == {
        "dropped": "w01",
        "kept": "w00",
        "parameter": "title_key",
    }


def test_a_ledger_page_drops_the_same_normalized_title_duplicate() -> None:
    style = load_style()
    record = style.desk_row("world")
    assert record is not None
    spec = next(
        one.room
        for one in record.compositions
        if one.form == "room" and isinstance(one.room, RoomSpec) and one.room.mode == "ledger"
    )
    frame = next(one for one in style.frames if one.frame_id == "phone")
    title = "Is SpaceX the Best Space Stock for 2027? Not So Fast"
    high = _story(0, 8).model_copy(
        update={
            "title": title,
            "brief": "One summary.",
            "coverage": Coverage(outlets=EIGHT_OUTLETS, position=1),
        }
    )
    low = _story(1, 1).model_copy(
        update={
            "title": f" {title.casefold()} ",
            "brief": "Another summary.",
            "coverage": Coverage(outlets=("The Motley Fool",), position=5),
        }
    )
    drawn = room(
        style,
        {one.item_id: one for one in (high, low)},
        [low.item_id, high.item_id],
        box=content_box(frame),
        spec=spec,
        frame=frame,
        topic="World",
    )
    assert drawn.placed == ["w00"], drawn.placed
    assert "w01" not in drawn.left
    assert any(one.code == "room.title_duplicate" for one in drawn.reasons)


def test_a_stored_room_model_with_duplicate_title_prints_it_once_across_room_and_ledger() -> None:
    """The stored reader's Space Exploration shape: long list, room and ledger pages."""
    style = load_style()
    title = "Is SpaceX the Best Space Stock for 2027? Not So Fast"
    keep = _story(0, 8).model_copy(
        update={
            "title": title,
            "brief": "Two brokerages disagree about the same rocket company.",
            "coverage": Coverage(outlets=("The Globe and Mail",), position=1),
        }
    )
    drop = _story(1, 1).model_copy(
        update={
            "title": title.casefold(),
            "brief": "A second outlet frames the same headline differently.",
            "coverage": Coverage(outlets=("The Motley Fool",), position=2),
        }
    )
    others = [
        _story(n, 1).model_copy(update={"title": f"Distinct story {n}"}) for n in range(2, 16)
    ]
    lead = _lead_with(P22_TITLE, LONG_BRIEF)
    plan = edit(
        edition(lead, keep, drop, *others, source_desks={"src1": "world", "wire": "world"}),
        style=style,
    )
    pool = {one.item_id: one for one in (lead, keep, drop, *others)}
    paper = book.compose(style=style, plan=plan, facts=pool, cuts=cuts_for(style), frame_id="phone")
    pages = _room_pages(paper)
    headings = [
        " ".join(line.text for line in one.lines)
        for page in pages
        for one in page.primitives
        if one.role in ("title", "heading")
        and "space stock" in " ".join(line.text for line in one.lines).casefold()
    ]
    assert len(headings) == 1, headings
    printed = {one.item_id for page in pages for one in page.primitives if one.item_id}
    assert "w00" in printed and "w01" not in printed
    assert all(
        one.y_px + one.h_px <= _content_foot(style, "phone")
        for page in pages
        for one in page.primitives
        if one.role not in ("folio", "credit") and one.type != "picture"
    )
    accounted = [item_id for more in plan.rundown_more for item_id in more.item_ids]
    assert "w01" in accounted


def test_the_fitted_room_has_no_off_page_art_finding() -> None:
    style = load_style()
    plan, pool = _duplicate_paper(style)
    paper = book.compose(style=style, plan=plan, facts=pool, cuts=cuts_for(style), frame_id="phone")
    reasons = art.reasons(paper, plan, pool, style)
    assert not [one for one in reasons if one.code == "off_page.past_foot"], [
        one for one in reasons if one.code == "off_page.past_foot"
    ]
