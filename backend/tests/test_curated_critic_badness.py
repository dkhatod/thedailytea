"""Badness and the report: one number that moves when a page gets worse.

The number exists so step 3 can compare two editions without reading either. So these
tests are about the number's own arithmetic — its parts add up to its whole, a defect
costs exactly its weight, a style's penalties win over the provisional ones — and about
the report saying which rule and page the number came from.
"""

from __future__ import annotations

import json

from app.curated.critic import report
from app.curated.critic.badness import (
    PAGE_COST,
    PROVISIONAL_WEIGHTS,
    SCALE_COST,
    badness,
    finding_cost,
    fit_cost,
    page_badness,
    slack_cost,
    unweighted,
    weights_for,
    with_badness,
)
from app.curated.critic.rules import RULES, check
from tests.test_curated_critic_fixture import (
    LEFT,
    PLENTY,
    TOP,
    page,
    plenty,
    text,
    world_of,
)


def _rows(world) -> list:
    return check(world.plan, world.editorial, world.facts, world.style)


def test_every_rule_has_a_weight() -> None:
    """A rule with no weight costs nothing, which reads as a pass."""
    assert unweighted(PROVISIONAL_WEIGHTS) == set()
    assert set(PROVISIONAL_WEIGHTS) == set(RULES)


def test_the_provisional_weights_are_named_provisional() -> None:
    """No owner has ruled on them, so the name says so and a style may replace them."""
    assert PROVISIONAL_WEIGHTS["overlap"] > PROVISIONAL_WEIGHTS["picfill"]


def test_a_style_s_penalties_win_over_the_provisional_ones() -> None:
    """`style.fit.penalties` is how a designer corrects the guess."""
    world = world_of(PLENTY)
    stricter = world.style.model_copy(
        update={"fit": world.style.fit.model_copy(update={"penalties": {"hole": 999}})}
    )
    weights = weights_for(stricter)
    assert weights["hole"] == 999
    assert weights["overlap"] == PROVISIONAL_WEIGHTS["overlap"]
    assert weights_for(None) == dict(PROVISIONAL_WEIGHTS)


def test_a_defect_costs_exactly_its_weight() -> None:
    """One text over another is one overlap, and it costs the overlap's weight."""
    clean = world_of(PLENTY)
    broken = world_of(
        [
            plenty(1).model_copy(
                update={"primitives": [*PLENTY[0].primitives, text(LEFT, TOP, w=200)]}
            ),
            plenty(2),
        ]
    )
    weights = PROVISIONAL_WEIGHTS
    found = [row for row in _rows(broken) if row not in _rows(clean)]
    assert [row.code for row in found] == ["overlap.two_boxes"]
    assert (
        badness(_rows(broken), weights, broken.plan) - badness(_rows(clean), weights, clean.plan)
        == weights["overlap"]
    )


def test_the_parts_add_up_to_the_whole() -> None:
    """A total and its per-page costs can never disagree, or a report lies about a page."""
    world = world_of(PLENTY)
    weights = weights_for(world.style)
    rows = _rows(world)
    parts = sum(page_badness(one, rows, weights) for one in world.plan.pages) + finding_cost(
        rows, weights, None
    )
    assert parts + len(world.plan.pages) * PAGE_COST == badness(rows, weights, world.plan)


def test_the_fit_cost_counts_pages_scales_and_feet() -> None:
    """`|g| * 1500 + pages * 200 + sum(slack^2 / 10)`, the plan's own §5."""
    world = world_of(PLENTY)
    scaled = world.plan.model_copy(update={"scale_step": 1.0})
    assert fit_cost(scaled) - fit_cost(world.plan) == SCALE_COST
    assert fit_cost(world.plan) == len(world.plan.pages) * PAGE_COST


def test_a_short_foot_costs_more_than_a_little_one() -> None:
    """The square is the point: a small slack is cheap, half a page is not."""
    assert slack_cost(24) < slack_cost(152)
    assert slack_cost(0) == 0


def test_badness_is_recorded_on_the_plan() -> None:
    """`PagePlan.badness` is where the number lives, so a reader can compare editions."""
    world = world_of(PLENTY)
    weights = weights_for(world.style)
    marked = with_badness(world.plan, _rows(world), weights)
    assert marked.badness == badness(_rows(world), weights, world.plan)
    assert marked.pages == world.plan.pages


def test_a_page_costs_only_its_own_findings() -> None:
    """A per-page cost that counted the edition's findings would blame page 2 for page 1.

    Restated at gate 23: ADR-0113 §4 says "the judge reports `rhythm.repeat` when two
    neighbours share a signature", so two identical pages are not a neutral control — page
    2 earns a finding of its own and the case stopped measuring the overlap. Page 2 now
    prints one column instead of two, which is its own signature and no finding, so the
    only cost in the paper is page 1's overlap.
    """
    world = world_of(
        [
            plenty(1).model_copy(
                update={"primitives": [*PLENTY[0].primitives, text(LEFT, TOP, w=200)]}
            ),
            plenty(2, right=TOP),
        ]
    )
    rows = _rows(world)
    weights = weights_for(world.style)
    assert world.plan.pages[0].shape != world.plan.pages[1].shape, "the control repeats nothing"
    assert page_badness(world.plan.pages[1], rows, weights) == 0
    assert page_badness(world.plan.pages[0], rows, weights) >= weights["overlap"]


def test_the_report_tallies_by_rule_and_by_page() -> None:
    """What a lane posts: which rule, how often, and the page that costs most."""
    world = world_of([page_one(), plenty(2)])
    rows = _rows(world)
    tallied = report.build(world.plan, rows, style=world.style)
    assert tallied.total == len(rows)
    assert sum(tallied.by_rule.values()) == len(rows)
    assert set(tallied.by_page) == {1, 2}
    assert tallied.rules_failed and "overlap" in tallied.rules_failed
    assert tallied.worst_page == 1


def page_one():
    """A page with two texts in one place: one overlap, and nothing else wrong with it."""
    return page(1, [text(LEFT, TOP, w=200), text(LEFT, TOP)])


def test_the_report_is_plain_data() -> None:
    """`as_dict` is what a caller stores and compares, so it is JSON and it is stable."""
    world = world_of(PLENTY)
    tallied = report.build(world.plan, _rows(world), style=world.style)
    stored = report.as_dict(tallied)
    assert json.loads(json.dumps(stored)) == stored
    assert stored["edition_id"] == world.plan.edition_id
    assert set(stored) == {
        "edition_id",
        "pages",
        "badness",
        "findings",
        "by_rule",
        "by_page",
        "worst_page",
        "stated",
    }


def test_the_report_names_the_rules_that_failed() -> None:
    """A line a lane can post without a reader opening the findings."""
    world = world_of([page_one(), plenty(2)])
    text_of_report = report.format_report(report.build(world.plan, _rows(world), style=world.style))
    assert text_of_report.startswith("probe:")
    assert "overlap: 1 (page 1)" in text_of_report
    assert "finding(s) over 2 page(s)" in text_of_report


def test_critique_is_check_and_build_in_one_call() -> None:
    """The two steps a caller always runs together, and the same answer either way."""
    world = world_of([page_one(), plenty(2)])
    one = report.critique(world.plan, world.editorial, world.facts, world.style)
    two = report.build(world.plan, _rows(world), style=world.style)
    assert report.as_dict(one) == report.as_dict(two)
