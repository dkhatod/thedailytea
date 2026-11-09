"""The convergence loop: a plan adopts what the page drew, and never the worse plan.

Calibration is a loop, not a lookup. Adopting a drawn row changes which blocks
land in that region, so the next drawing can disagree again — and it can disagree
*worse*. That is not hypothetical: the sheet adopted a first-round table and gained
four clipped regions, because a region reserved tighter than the block that later
landed in it.

So the loop has three rules, and they are the whole design:

1. it proposes with the model,
2. it measures the drawn page,
3. it keeps the plan with the fewest clips, and reports which round it kept.

A browser is not needed to test that: `converge` takes the composer and the
measurer as functions.
"""

from __future__ import annotations

from pathlib import Path

from composition_workbench.experimental import calibrate
from composition_workbench.model import load_scenario

SCN = Path("scripts/composition_workbench/scenarios/harbour-issue.json")


def _plan(clips: int, rows: dict[str, int]):
    """A stand-in plan: the loop only needs an identity and a clip count."""

    class Plan:
        name = "stand-in"
        pages = ()

    return Plan()


def test_a_table_that_clips_more_is_refused() -> None:
    """The worse plan is never the one kept, even when it is later in the loop."""
    scenario = load_scenario(SCN)
    rounds = {"n": 0}

    def compose_fn(table):
        rounds["n"] += 1
        return _plan(0, table or {})

    def measure_fn(plan):
        first = rounds["n"] == 1
        if first:
            return {"a|12|story|0|1": 30}, [calibrate.Delta("a|12|story|0|1", 20, 30)], 0
        return {"a|12|story|0|1": 18}, [calibrate.Delta("a|12|story|0|1", 20, 18)], 4

    outcome = calibrate.converge(scenario, compose_fn=compose_fn, measure_fn=measure_fn)
    assert outcome.clips == 0, "the loop kept the round that clipped nothing"
    assert outcome.table == {}, "and its table, not the one that lost a region"


def test_a_table_that_clips_nothing_is_adopted() -> None:
    """A table that removes air without costing a clip is the table to keep."""
    scenario = load_scenario(SCN)
    rounds = {"n": 0}

    def compose_fn(table):
        rounds["n"] += 1
        return _plan(0, table or {})

    def measure_fn(plan):
        if rounds["n"] == 1:
            return {"a|12|story|0|1": 17}, [calibrate.Delta("a|12|story|0|1", 20, 17)], 0
        return {"a|12|story|0|1": 17}, [], 0

    outcome = calibrate.converge(scenario, compose_fn=compose_fn, measure_fn=measure_fn)
    assert outcome.clips == 0
    assert outcome.table == {"a|12|story|0|1": 17}, "the table that stopped the loop is kept"
    assert outcome.rounds == 1, "the round that measured agreement is the one kept"


def test_the_loop_stops_when_nothing_is_left_to_adopt() -> None:
    """A converged calibration does not spend a browser round for nothing."""
    scenario = load_scenario(SCN)
    calls = {"n": 0}

    def compose_fn(table):
        calls["n"] += 1
        return _plan(0, table or {})

    def measure_fn(plan):
        return {}, [], 0

    outcome = calibrate.converge(scenario, compose_fn=compose_fn, measure_fn=measure_fn)
    assert calls["n"] == 1, "one round is enough when the pages agree with the plan"
    assert outcome.rounds == 0
    assert outcome.reason()["code"] == "calibrated"


def test_a_rejected_proposal_is_never_loadable(tmp_path) -> None:
    """A refused adoption must not come back as a rule on the next planning run."""
    path = tmp_path / "calibration.json"
    calibrate.save(
        {"a|12|story|0|1|type": 3},
        source="test",
        state=calibrate.REJECTED,
        reason="adopting the proposal clips 3 regions",
        path=path,
    )
    assert calibrate.load(path) == {}, "a rejected table is evidence, not a rule"
    assert calibrate.state_of(path)["state"] == calibrate.REJECTED
    assert "clips 3" in calibrate.state_of(path)["reason"]

    calibrate.save(
        {"a|12|story|0|1|type": 3},
        source="test",
        state=calibrate.ACCEPTED,
        reason="verified",
        path=path,
    )
    assert calibrate.load(path) == {"a|12|story|0|1|type": 3}
    assert calibrate.state_of(path)["state"] == calibrate.ACCEPTED


def test_a_table_without_a_state_is_not_loadable(tmp_path) -> None:
    """Older files carry no state. Unmarked is not accepted."""
    path = tmp_path / "calibration.json"
    path.write_text('{"source": "old", "rows": {"k": 4}}\n')
    assert calibrate.load(path) == {}
    assert calibrate.state_of(path)["state"] == "unmarked"
