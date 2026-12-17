"""What one settle probe costs: a composition, or a whole search?

The settle re-composes the paper for every ending the fill ladder measures
(`settle_ends._fill_settled`). For a desk paper that re-composition is pinned to the choice
the search made (`book.pinned`: one composition). A paper without desks returns
`Composed(candidate=None)`, so `settle_winner.again` falls back to `book.run`, and **every
probe pays the whole scale walk** (`style.fit.scale_steps`, five steps today).

Measured 13 December 2026 on the live corpus, that is the difference between a measurement
pass and a lost one: `fullstory-2026-11-16` spends 46 walks, 230 compositions and 48 s for 45
ladder probes, and `test_curated_cover_promise` composes 30 captured days serially (~10
minutes). Nothing about that is an infinite loop; it is a bound set in the wrong unit.

This module states the cost in the unit that hurts: compositions per probe, counted at the
seam that owns it (`book._compose_at`) around the `again` the ladder is handed. It stops
measuring at the first probe that breaks the invariant, so it can never be the slow test it
is complaining about.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from contextlib import suppress

import pytest

from app.curated.contracts.page_plan import PagePlan
from app.curated.dev.review import CORPUS, real_day_plans
from app.curated.flow import book, compose_settle
from app.curated.flow.book import cuts_for
from app.curated.styles import load_style

pytestmark = pytest.mark.slow

#: A captured day whose paper prints bodies but no desks, so `book.run` is what `again` calls.
#: `heavy-2026-11-14` (one body) stops before the ladder, so this is the cheapest day that
#: reaches it; the first probe is where this module stops.
PROBE_DAY = "live-2026-11-28"

#: The same measurement on a paper WITH desks: `again` is `book.pinned` there, one composition
#: per probe. The control that proves the count is calibrated and the gap is the missing pin.
PINNED_DAY = "fullstory-2026-11-16-refetched-desks"


class _Measured(Exception):
    """The measurement already knows its answer: stop composing, the probe broke the bound."""


class _Spend:
    """What the ladder asked for, and what each ask cost in compositions."""

    def __init__(self) -> None:
        self.compositions = 0
        self.costs: list[int] = []


def _probe_costs(monkeypatch: pytest.MonkeyPatch, day: str) -> list[int]:
    """Compose `day` until the first probe that costs more than one composition."""
    spend = _Spend()
    composed_at = book._compose_at
    fill = compose_settle._fill_settled
    section = compose_settle._section_ends

    def counting_compose_at(*args: object, **kwargs: object) -> PagePlan:
        spend.compositions += 1
        return composed_at(*args, **kwargs)  # type: ignore[arg-type]

    def counted(again: Callable[[Mapping[str, int] | None], PagePlan]):
        def probe(caps: Mapping[str, int] | None = None) -> PagePlan:
            before = spend.compositions
            paper = again(caps)
            spend.costs.append(spend.compositions - before)
            if spend.costs[-1] != 1:
                raise _Measured
            return paper

        return probe

    def counting_fill(plan, style, caps, paper, again, tried, executor=None):
        return fill(plan, style, caps, paper, counted(again), tried, executor=executor)

    def counting_section(plan, facts, style, caps, paper, again):
        return section(plan, facts, style, caps, paper, counted(again))

    monkeypatch.setattr(book, "_compose_at", counting_compose_at)
    monkeypatch.setattr(compose_settle, "_fill_settled", counting_fill)
    monkeypatch.setattr(compose_settle, "_section_ends", counting_section)
    style = load_style()
    _name, plan, pool = next(entry for entry in real_day_plans() if entry[0] == day)
    facts = {item.item_id: item for item in pool}
    with suppress(_Measured):
        book.compose(style=style, plan=plan, facts=facts, cuts=cuts_for(style), frame_id="a4")
    return spend.costs


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
def test_a_desk_papers_probe_already_composes_the_paper_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The control: a paper with desks reaches `book.pinned`, so each probe composes at most once."""
    costs = _probe_costs(monkeypatch, PINNED_DAY)
    assert costs, "this day never reaches the fill ladder: pick a day that asks for a move"
    # The compose memo serves a probe whose (frame, candidate, step, caps) was already drawn
    # in the settle loop with zero compositions; any other probe is pinned to one.
    assert set(costs) <= {0, 1}, f"{PINNED_DAY} probes cost {sorted(set(costs))} compositions"
    assert 1 in costs, "every probe was a memo hit: the composition count is dead"


@pytest.mark.xfail(
    strict=True,
    reason=(
        "the non-desk settle has no pinned choice: `book.run` answers `Composed(candidate=None)`,"
        " so `settle_winner.again` re-runs the whole scale walk for every ladder probe"
        " (measured: 5 compositions per probe on live-2026-11-28, 230 for one day). Fixing it"
        " pins the step the search already chose, which can change a page's layout when the"
        " cheapest step moves with the caps: a design change, not a repair. Remove this marker"
        " when that is decided and proved across the corpus"
    ),
)
@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
def test_a_settle_probe_composes_the_paper_once_not_once_per_scale_step(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One ladder probe is one composition; today it is a walk, `len(scale_steps)` deep."""
    costs = _probe_costs(monkeypatch, PROBE_DAY)
    assert costs, "this day never reaches the fill ladder: pick a day that asks for a move"
    assert costs[0] == 1, (
        f"a settle probe spent {costs[0]} compositions on {PROBE_DAY}: `book.run` returns"
        " `candidate=None` for a paper without desks, so `settle_winner.again` re-runs the"
        " whole scale walk instead of reaching `book.pinned`, which composes the chosen step"
        " once. The settle's own passes (one walk each) are not counted here."
    )
