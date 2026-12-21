"""Events print on the Local desk: the week's dates, each under its own day.

The engine already had the agenda's shape (a format that groups its rows under `facts.when`,
the day head's words, the row block). What it did not have is a way for an event to reach the
page at all: `modes.may_print` refuses an event as a feature, so an event was only ever a
rundown row, and `order.capped_rows` keeps 24 rows for the whole paper by reading weight. On
the live nights (29 November to 1 December 2026) all 45 to 60 London events lost that cut and
printed nowhere. These tests state the rules that fixed it:

- a format that names `listing_days` prints its desk's own dates inside that window, in the
  order their times give, and states the window it reached;
- a day head is the day the event's own clock states, not the machine's;
- an event outside the window, or one that states no time, stays in More, and a desk with no
  events prints nothing and says so.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from app.curated.contracts.facts import ItemFacts, When
from app.curated.flow import cuts_for
from app.curated.flow import desk_format as flow_desks
from app.curated.styles import load_style
from tests.curated_editor_fixtures import DAY, edit, edition, facts


def _event(
    item_id: str,
    *,
    day: date,
    hour: int = 19,
    minute: int = 30,
    zone: str | None = "Europe/London",
    place: str = "The O2",
    source: str = "events",
    at_utc: datetime | None = None,
    title: str | None = None,
) -> ItemFacts:
    """One listing as the source states it: a start, a room, and no body to read."""
    start = at_utc or datetime(day.year, day.month, day.day, hour, minute, tzinfo=UTC)
    listing = facts(
        item_id,
        kind="event",
        minutes=None,
        words=0,
        title=title or f"{item_id.capitalize()} at the hall",
        source=source,
        creator="London events",
        outlet="London events",
        published=None,
    )
    return listing.model_copy(
        update={
            "when": When(at=start, kind="starts", zone=zone),
            "place": place,
            "body": (),
            "text_extent": "absent",
            "length": None,
        }
    )


def _day(*pool: ItemFacts):
    """One day's paper with a lead to read, and its facts by id.

    The lead is what makes the edition a desk paper: a day of listings alone is a rundown
    edition, and a rundown edition prints no desks at all.
    """
    # A title the listings share no word with: two items of one tiny pool and one subject
    # read as one story, and a story's member leaves its desk for its principal's line.
    lead = facts("lead", minutes=8, words=1600, source="src1", title="The pier reopens")
    items = (lead, *pool)
    paper = edit(
        edition(*items, source_desks={"src1": "news", "events": "local"}),
    )
    return paper, {item.item_id: item for item in items}


def _desk(plan, desk_id: str):
    return next(desk for desk in plan.desks if desk.desk_id == desk_id)


def _printed(plan) -> list[str]:
    return [item_id for group in plan.rundown for item_id in group.item_ids]


def test_the_local_desk_prints_the_week_ahead_and_states_the_window() -> None:
    """The desk's own dates inside seven days print; a past or a later one stays in More."""
    paper, _facts = _day(
        _event("sun", day=DAY, hour=19),
        _event("mon", day=DAY + timedelta(days=1), hour=20),
        _event("past", day=DAY - timedelta(days=1)),
        _event("later", day=DAY + timedelta(days=9)),
    )
    local = _desk(paper, "local")
    assert local.item_ids == ["sun", "mon"]
    # The listing is the desk's own rows, in the order its dates give.
    assert local.rows == ["sun", "mon"]
    assert set(local.item_ids) <= set(_printed(paper))
    reason = next(reason for reason in local.reasons if reason.code == "desk.listing")
    assert reason.kind == "desk"
    assert reason.params == {"days": 7, "printed": 2, "claimed": 4, "untimed": 0}
    assert {"past", "later"}.isdisjoint(local.item_ids)


def test_a_day_with_no_events_prints_no_agenda_and_says_why() -> None:
    """Zero events is a desk with nothing new, not a page of empty day heads."""
    paper, _facts = _day()
    local = _desk(paper, "local")
    assert local.item_ids == []
    assert local.empty == "no_new_items"
    codes = [reason.code for reason in local.reasons]
    assert "no_new_items" in codes
    assert next(r for r in local.reasons if r.code == "desk.listing").params["printed"] == 0


def test_a_day_head_is_the_day_the_events_own_clock_states() -> None:
    """Two shows of one evening share one head, and a Tokyo show heads on Tokyo's day."""
    style = load_style()
    paper, pool = _day(
        _event("early", day=DAY, hour=19),
        _event("late", day=DAY, hour=22, minute=30),
        _event(
            "tokyo",
            day=DAY,
            zone="Asia/Tokyo",
            at_utc=datetime(DAY.year, DAY.month, DAY.day, 23, 30, tzinfo=UTC),
        ),
    )
    local = _desk(paper, "local")
    groups = flow_desks.listed(style, local, pool, local.item_ids)
    # 23:30 UTC on 15 November is 08:30 on the 16th in Tokyo: the head says the 16th.
    assert [label for label, _ids in groups] == ["Sunday 15 November", "Monday 16 November"]
    assert groups[0][1] == ["early", "late"]
    assert groups[1][1] == ["tokyo"]


def test_a_listing_row_prints_the_time_the_title_and_the_room() -> None:
    """The agenda's row block states when and where, so the reader can go."""
    style = load_style()
    paper, pool = _day(_event("gig", day=DAY, hour=18, minute=45, place="The O2"))
    local = _desk(paper, "local")
    groups = flow_desks.listed(style, local, pool, local.item_ids)
    rows = flow_desks.rows(style, local, pool, groups, width=520, cuts=cuts_for(style))
    printed = [line.text for row in rows for part in row.parts for line in part.lines]
    assert "Sunday 15 November" in printed
    assert any("18:45" in line for line in printed)
    assert "Gig at the hall" in printed
    assert "The O2" in printed


def test_one_night_two_listings_prints_once() -> None:
    """An aggregator sends one show twice with different seller words; the paper prints one."""
    paper, _facts = _day(
        _event(
            "one",
            day=DAY,
            hour=19,
            minute=30,
            place="The Lyceum Theatre",
            title="Disney's The Lion King",
        ),
        _event(
            "two",
            day=DAY,
            hour=19,
            minute=30,
            place="Lyceum Theatre",
            title="The Lion King at Lyceum Theatre - London",
        ),
        _event("three", day=DAY, hour=19, minute=30, place="Lyceum Theatre", title="The Lion King"),
    )
    local = _desk(paper, "local")
    assert len(local.item_ids) == 1, local.item_ids
    merged = [reason for reason in local.reasons if reason.code == "duplicate"]
    assert merged and merged[0].params["rule"] == "event_title+start"


def test_a_listing_that_states_no_clock_stays_in_more() -> None:
    """A date-only listing arrives at midnight; the agenda lists what is on at a time."""
    paper, _facts = _day(
        _event("timed", day=DAY, hour=19, minute=30),
        _event("midnight", day=DAY, hour=0, minute=0, title="FAQs"),
    )
    local = _desk(paper, "local")
    assert local.item_ids == ["timed"]
    reason = next(one for one in local.reasons if one.code == "desk.listing")
    assert reason.params["untimed"] == 1
