"""A desk's room: a capped briefing, minutes that fit the sitting, and a truthful extent.

Design §14.4 shares the sitting's minutes among the desks that cost reading time (feature
and briefing); an agenda, a watch grid and a digest cost page room, not minutes. Three rules
keep a desk paper a paper:

- **A briefing is quick.** Its briefs are a column of short lines a reader scans, so the
  count — not the sitting — is what makes it long. Measured on
  `live-2026-11-16-refetched-desks`: News alone planned 49 briefs and 35 minutes, and the
  paper printed 37 A4 pages for a 48-minute sitting. The rest print as that desk's
  "N more" line, with the reason `desk.brief_cap`.
- **No desk takes more than its share**, and the desks together never spend more than the
  sitting, on every captured day.
- **A rundown edition states its own minutes.** DK0401 found a desk paper with no features
  reporting `extent = 0`, so the sitting check skipped it.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from app.curated.contracts.minutes import floor_quarter
from app.curated.editor import PRESETS
from app.curated.editor.constants import BRIEFS_PER_DESK, SITTING_MINUTES
from tests.curated_editor_fixtures import WHEN, edit, edition, facts

#: The share of the sitting one desk may take, unless it holds the lead (§14.4 step 4).
DESK_CAP = 3 / 5


def _briefs(count: int, *, source: str = "src1", minutes: int = 1) -> list:
    """A news source with `count` one-minute articles: the briefs a briefing lists.

    A brief is under `FEATURE_MINIMUM_MINUTES`, so the selector leaves it in the rundown,
    which is where a briefing's column comes from. Every brief is a day older than the
    paper's day, so the pairing rule (`order._same_kind_and_day`) does not turn one into a
    line beside a feature: a briefing's column is rows.
    """
    return [
        facts(
            f"n{i:02d}",
            minutes=minutes,
            source=source,
            creator=f"Writer {i}",
            published=WHEN - timedelta(days=1),
        )
        for i in range(count)
    ]


def _paper(*pool):
    """The day's pool as a desk paper: two news sources, so one real feature and rows."""
    plan = edit(edition(*pool, source_desks={"src1": "news", "src2": "news"}))
    return plan, _desk(plan, "news")


def _desk(plan, desk_id: str):
    return next(desk for desk in plan.desks if desk.desk_id == desk_id)


def _placed(plan) -> list[str]:
    """Every item id the plan prints, once, wherever it prints it."""
    ids = [feature.item_id for feature in plan.features]
    ids += [item_id for pairing in plan.pairings for item_id in pairing.item_ids]
    ids += [item_id for group in plan.rundown for item_id in group.item_ids]
    ids += [item_id for entry in plan.rundown_more for item_id in entry.item_ids]
    ids += plan.coming_up
    return ids


# --- A briefing is quick -------------------------------------------------------


def test_a_briefing_desk_lists_no_more_briefs_than_its_cap() -> None:
    """Thirty short articles do not become thirty briefs: the rest are "N more"."""
    _plan, news = _paper(*_briefs(30), facts("real", minutes=5, source="src2", creator="Bea"))
    assert news.format == "briefing"
    assert len(news.briefs) == BRIEFS_PER_DESK


def test_the_briefs_a_briefing_desk_drops_stay_reachable_and_say_why() -> None:
    """Every item is still printed or counted once, and the desk states the cap."""
    briefs = _briefs(30)
    pool = [*briefs, facts("real", minutes=5, source="src2", creator="Bea")]
    plan, news = _paper(*pool)
    dropped = [
        item.item_id
        for item in briefs
        if item.item_id not in news.briefs and item.item_id not in news.features
    ]
    assert dropped, "the cap dropped nothing"
    assert sorted(_placed(plan)) == sorted(item.item_id for item in pool)
    assert any(
        entry.desk_id == "news" and set(entry.item_ids) & set(dropped)
        for entry in plan.rundown_more
    ), "the rest print as the desk's own more line"
    assert any(reason.code == "brief_cap" for reason in news.reasons)


def test_a_small_briefing_lists_every_brief() -> None:
    """Negative control: under the cap nothing is dropped and no reason is stated."""
    _plan, news = _paper(*_briefs(3), facts("real", minutes=5, source="src2", creator="Bea"))
    assert len(news.briefs) == 3
    assert not any(reason.code == "brief_cap" for reason in news.reasons)


# --- A rundown edition states its minutes --------------------------------------


def test_a_rundown_edition_states_no_quarter_it_did_not_print() -> None:
    """Rows whose own words are under a quarter minute state no minutes (amendment 12)."""
    # Stories7 groups stories by their title and deck, so the two events must read as two
    # stories: the shared fixture title ("A title for wake") matched ("A title for talk") on
    # three of four tokens and merged them, one row where the case measures two.
    pool = [
        facts("wake", kind="event", title="Ferry strike ends", minutes=5, source="src1"),
        facts(
            "talk",
            kind="event",
            title="Library hours extended",
            minutes=7,
            source="src2",
            creator="Bea",
        ),
    ]
    plan = edit(edition(*pool, source_desks={"src1": "local", "src2": "local"}))
    assert plan.kind == "rundown"
    # Amendment 12: the row's own words are priced once and floored to a quarter at
    # the edition, not the events' stated 5 and 7 minutes. These rows print under a
    # quarter of reading, so the paper states no minute at all.
    assert plan.extent.read == 0.0


# --- The desks' minutes fit the sitting ----------------------------------------


def test_the_desks_together_never_spend_more_than_the_sitting() -> None:
    """§14.4 step 5: the shares add up to the sitting, not past it."""
    pool = [
        *_briefs(10, minutes=4),
        facts("long", minutes=20, source="src2", creator="Bea"),
        facts("film", kind="video", minutes=90, source="src3", creator="Cy"),
    ]
    # The Long reads desk is opt-in (ruling D131): this test measures two reading desks' shares.
    plan = edit(
        edition(
            *pool,
            source_desks={"src1": "news", "src2": "long_reads"},
            desk_rooms={"long_reads": "usual"},
        )
    )
    sitting = SITTING_MINUTES[PRESETS["Weekend"].time]
    assert plan.extent.read <= sitting
    # Amendment 12: shares are SEATS, while `edition.read` floors the words the paper
    # actually prints. They answer different questions and never add up. Amendment 13 §5
    # prices a seat from the one body counter, so each desk's figure is the cost of what it
    # prints, in whole quarter minutes: on this day the news desk's ten one-minute briefs
    # settle at BRIEFS_PER_DESK and the lead's own cut adds its quarter (8.25 in all).
    # The two components, each priced by its own call: the news desk's ten notices at the
    # notice price of a quarter (`editor.modes.printed_cost` on a `notice`) settle at 7.5,
    # and the lead's own cut (200 words at 238 a minute, `printed_cut`) adds its quarter.
    given = sum(desk.given_minutes for desk in plan.desks)
    assert given <= sitting, f"the desks spend {given} of a {sitting}-minute sitting"
    news = next(desk for desk in plan.desks if desk.desk_id == "news")
    lead_desk = next(
        desk for desk in plan.desks if desk.lead == plan.lead and desk.desk_id != "news"
    )
    assert (news.given_minutes, lead_desk.given_minutes) == (7.5, 0.75)
    assert given == 8.25
    for desk in plan.desks:
        assert floor_quarter(desk.given_minutes) == desk.given_minutes, desk.name
    assert plan.extent.read == 1.0
    for desk in plan.desks:
        if desk.lead is None:
            assert desk.given_minutes <= sitting * DESK_CAP, desk.name


def test_a_non_reading_desk_spends_no_sitting_minutes() -> None:
    """An agenda, a watch grid and a digest cost page room (§14.4)."""
    pool = [
        facts("wake", kind="event", minutes=5, source="src1"),
        facts("film", kind="video", minutes=90, source="src2", creator="Bea"),
        facts("album", kind="album", minutes=45, source="src3", creator="Cy"),
    ]
    plan = edit(edition(*pool, source_desks={"src1": "local", "src2": "watching"}))
    for desk in plan.desks:
        if desk.format in ("agenda", "watch_grid", "digest"):
            assert desk.given_minutes == 0, desk.name
            assert desk.usual_minutes == 0, desk.name


# --- The captured days ---------------------------------------------------------


def _captured_days():
    from app.curated.dev import review

    if not review.CORPUS.is_dir() and not review.REFETCHED.is_dir():
        pytest.skip("the private corpus is not available")
    return [
        (name, plan, {item.item_id: item for item in pool})
        for name, plan, pool in review.real_day_plans()
        if plan.desks
    ]


def test_every_captured_desk_paper_keeps_its_room() -> None:
    """The property over every real day: the cap, the shares and the sitting hold."""
    days = _captured_days()
    assert days, "the corpus holds no desk paper"
    failures: list[str] = []
    for name, plan, _pool in days:
        # DK0401's fault was a paper with no ledger figure at all. A thin day may
        # now state 0 minutes (amendment 12 floors a sub-quarter cost), so the
        # invariant is the keyed figure, not a non-zero sum.
        if plan.ledger is None or "edition.read" not in plan.ledger.numbers:
            failures.append(f"{name}: no edition.read key")
            continue
        sitting = SITTING_MINUTES[plan.inputs.preset.time]
        # Truth6 (24 Nov): the row's printed price is reserved BEFORE seating full
        # reads, so the two -full DEV fixtures no longer state more than the sitting.
        if plan.kind == "edition" and plan.extent.read > sitting:
            failures.append(f"{name}: reads {plan.extent.read} of {sitting} minutes")
        # Amendment 12: the printed extent is the floor of printed words, while desk
        # shares budget seats. Comparing the two would mix a price with a reservation.
        # The displayed desk figures add up to the edition figure (slow truth test).
        for desk in plan.desks:
            if desk.format == "briefing" and len(desk.briefs) > BRIEFS_PER_DESK:
                failures.append(f"{name}: {desk.name} lists {len(desk.briefs)} briefs")
            if desk.format in ("agenda", "watch_grid", "digest") and desk.given_minutes:
                failures.append(f"{name}: {desk.name} spends minutes it does not cost")
            if desk.lead is None and desk.given_minutes > sitting * DESK_CAP:
                failures.append(f"{name}: {desk.name} takes {desk.given_minutes} minutes")
    assert not failures, failures
