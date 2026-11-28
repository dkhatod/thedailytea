"""The two-stage ledger: flow prices the words this fit step printed (DK0449).

The editor prices its seats from the one body cut (ADR-0088 amendment 13 §4). Flow
reports every atom this step printed, and the contract settles atoms, edition and desk
display from them. A fit step changes the frame, never the cut's words. OakNova's 23
November ruling still holds for identical words; the 24 November ruling lets frames
differ because they print different words.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.facts import BodyBlock
from app.curated.editor import PRESETS
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edition, facts, make_plan

# A four-minute article fits this five-minute sitting as a full cut. A twelve-minute
# article no longer becomes a preview that shrinks with the fit step: under amendment 13
# it is a row, so it cannot test what a fit step settles (ADR-0088 amendment 13 §4).
ITEM = facts("fit-i1", minutes=4, words=714, source="fit-src", outlet="Fit Notes").model_copy(
    update={"body": [BodyBlock(kind="paragraph", text="word " * 119, words=119) for _ in range(6)]}
)
SHORT = facts("fit-i2", minutes=2, words=120, source="fit-src", outlet="Fit Notes")


def _plan():

    preset = PRESETS["Morning tea"]
    return make_plan(edition(ITEM, SHORT, preset=preset, source_desks={"fit-src": "news"}))


@pytest.mark.parametrize("step", [-1.0, 0.0, 1.0])
def test_printed_costs_are_the_settled_costs_at_every_fit_step(step: float) -> None:
    """Every fit step settles the same full cut, never a shorter preview."""
    plan = _plan()
    style = load_style()
    forced = style.model_copy(update={"fit": style.fit.model_copy(update={"scale_steps": [step]})})
    plans = compose_plans(
        style=forced, editorial=plan, facts={"fit-i1": ITEM, "fit-i2": SHORT}, frames=("a4",)
    )
    page_plan = plans.page_plans["a4"]
    ledger = page_plan.ledger
    assert ledger is not None
    # The fixture's head prints no item-owned words on the page, so the settled
    # atom holds only the body lines the paper set (the shared counter's rule).
    expected = len(ITEM.body) * 119 / ledger.words_per_minute
    assert ledger.number("item.fit-i1.printed").value == pytest.approx(expected)
    # Cause of the re-pin: the edition figure is the floor of THIS frame's atoms,
    # never a second estimate held from the editor (amendment 12).
    atoms = sum(
        number.value
        for key, number in ledger.numbers.items()
        if key.startswith("item.") and key.endswith(".printed")
    )
    assert ledger.number("edition.read").value == pytest.approx(int(atoms * 4) / 4)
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
    # The estimate owns the line and the whole cut; the settled frame prices the
    # body atoms the page printed (ADR-0088 amendment 13 §4).
    assert estimated == pytest.approx(
        (4 + 6 * 119) / plan.ledger.words_per_minute
    )
    style = load_style()
    forced = style.model_copy(update={"fit": style.fit.model_copy(update={"scale_steps": [-1.0]})})
    page_plan = compose_plans(
        style=forced, editorial=plan, facts={"fit-i1": ITEM, "fit-i2": SHORT}, frames=("a4",)
    ).page_plans["a4"]
    assert page_plan.ledger is not None
    settled = page_plan.ledger.number("item.fit-i1.printed").value
    assert settled == pytest.approx(6 * 119 / page_plan.ledger.words_per_minute)
    assert settled != estimated
    assert plan.ledger.number("item.fit-i1.printed").value == estimated
