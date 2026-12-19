"""The desk paper's truth pins: the exact GAP-71/72 days and the cut items in More."""

from __future__ import annotations

from app.curated.critic import check
from app.curated.critic.rules.base import Context
from app.curated.critic.rules.membership import once
from app.curated.probes import review
from app.curated.flow import compose
from app.curated.styles import load_style
from tests.test_curated_more import STYLE as BUSY_STYLE
from tests.test_curated_more import _busy_plan

STYLE = load_style()


def _day(name: str):
    day = review.one_day_edition(name, desks=True)
    return day.plan, {item.item_id: item for item in day.pool}


def test_the_gap_days_print_every_desk_item_once_on_the_sheet() -> None:
    for name in ("fullstory-2026-11-16", "live-2026-11-16"):
        plan, by_id = _day(name)
        for frame in ("a4", "phone"):
            paper = compose(style=STYLE, plan=plan, facts=by_id, frame_id=frame)
            assert not once(Context.of(paper, plan, by_id, STYLE)), f"{name}/{frame}"


def test_the_sitting_days_do_not_print_more_than_their_sitting() -> None:
    for name in ("live-2026-11-28-events", "live-2026-11-28"):
        plan, by_id = _day(name)
        paper = compose(style=STYLE, plan=plan, facts=by_id, frame_id="a4")
        assert not [
            row for row in check(paper, plan, by_id, STYLE) if row.code == "length.over_sitting"
        ], name


def test_a_briefings_cut_stories_wait_in_more_with_handles() -> None:
    plan, facts = _busy_plan()
    paper = compose(style=BUSY_STYLE, plan=plan, facts=facts)
    handles = {
        part.item_id
        for page in paper.pages
        for part in page.primitives
        if (part.group_id or "").startswith("more:desk:") and part.role == "title"
    }
    left = set(plan.ledger.numbers["desk.news.left"].item_ids)
    assert left and handles & left
