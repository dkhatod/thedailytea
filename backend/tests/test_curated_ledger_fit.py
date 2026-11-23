"""The two-stage ledger: flow settles the estimate at each fit scale (DK0449).

The estimate is built by the editor at the style's base preview length. Flow then reports
the paragraphs it printed, and each item's printed credit is settled from those words. The
edition's reading minutes stay the estimate: the fit step depends on the frame, and one
edition must not state two reading times (OakNova, 23 November).
"""

from __future__ import annotations

import pytest

from app.curated.contracts.facts import BodyBlock
from app.curated.editor import PRESETS
from app.curated.editor.ledger import printed_minutes
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edition, facts

ITEM = facts("fit-i1", minutes=12, words=714, source="fit-src", outlet="Fit Notes").model_copy(
    update={"body": [BodyBlock(kind="paragraph", text="word " * 119, words=119) for _ in range(6)]}
)
SHORT = facts("fit-i2", minutes=2, words=120, source="fit-src", outlet="Fit Notes")


def _plan():
    from app.curated.editor import make_plan

    preset = PRESETS["Morning tea"]
    return make_plan(edition(ITEM, SHORT, preset=preset, source_desks={"fit-src": "news"}))


@pytest.mark.parametrize(("step", "paragraphs"), [(-1.0, 2), (0.0, 3), (1.0, 4)])
def test_printed_costs_are_the_settled_costs_at_every_fit_step(
    step: float, paragraphs: int
) -> None:
    """A preview one paragraph shorter or longer changes the cost that prints."""
    plan = _plan()
    style = load_style()
    forced = style.model_copy(update={"fit": style.fit.model_copy(update={"scale_steps": [step]})})
    plans = compose_plans(
        style=forced, editorial=plan, facts={"fit-i1": ITEM, "fit-i2": SHORT}, frames=("a4",)
    )
    page_plan = plans.page_plans["a4"]
    ledger = page_plan.ledger
    assert ledger is not None
    expected = printed_minutes(paragraphs * 119, ledger.words_per_minute)
    assert ledger.number("item.fit-i1.printed").value == pytest.approx(expected)
    # Cause of the re-pin: the edition's reading minutes are no longer priced by the
    # frame's fit step, so they equal the editor's estimate on every step and frame.
    assert ledger.number("edition.read").value == pytest.approx(
        plan.ledger.number("edition.read").value
    )
    printed = [
        number
        for page in page_plan.pages
        for primitive in page.primitives
        for number in primitive.numbers
        if number.key == "item.fit-i1.printed"
    ]
    assert printed and all(number.value == pytest.approx(expected) for number in printed)
    assert all(number.value == ledger.number(number.key).value for number in printed)


def test_the_estimate_and_the_settlement_are_distinct_stages() -> None:
    """Selection reads the estimate; the page plan reads the settlement."""
    plan = _plan()
    estimated = plan.ledger.number("item.fit-i1.printed").value
    assert estimated == pytest.approx(printed_minutes(3 * 119, plan.ledger.words_per_minute))
    style = load_style()
    forced = style.model_copy(update={"fit": style.fit.model_copy(update={"scale_steps": [-1.0]})})
    page_plan = compose_plans(
        style=forced, editorial=plan, facts={"fit-i1": ITEM, "fit-i2": SHORT}, frames=("a4",)
    ).page_plans["a4"]
    assert page_plan.ledger is not None
    settled = page_plan.ledger.number("item.fit-i1.printed").value
    assert settled != estimated
    assert plan.ledger.number("item.fit-i1.printed").value == estimated
