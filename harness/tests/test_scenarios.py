"""The corpus's own falsifiers: a label follows its mutation, and a floor can fail.

The corpus judges instruments, so it needs judges of its own: a labels file that a mutation no
longer produces, or a runner that prints `BELOW FLOOR` and exits 0, would be the same green-on-
nothing this repository keeps paying for. These tests are the cheap half; `make scenarios` is the
integration run.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness.scenarios import run
from harness.scenarios.cases_impact import CASES as IMPACT_CASES
from harness.scenarios.cases_spawn import CASES as SPAWN_CASES
from harness.scenarios.labels import Labelled, read_labels, write_labels
from harness.scenarios.observe import Answer


def _spawn(name: str) -> Labelled:
    """One spawn case as the runner sees it, built in a temp tree from its own mutation."""
    import tempfile

    case = next(case for case in SPAWN_CASES if case.name == name)
    tree = Path(tempfile.mkdtemp())
    for rel, text in case.files.items():
        path = tree / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return Labelled("spawn-counter", case.name, case.mutation, case.observe, case.expect, str(tree))


def test_the_popen_and_completedprocess_labels_come_from_the_mutation() -> None:
    """The pair the 15 Dec defect needs: `Popen` is a spawn, `CompletedProcess` is a result.

    The label is not typed beside the tree -- it is the sum of the statements the mutation marked as
    spawns -- so a mutation that swapped the two bodies would swap the labels too.
    """
    popen, completed = _spawn("popen-is-a-spawn"), _spawn("completedprocess-is-not-a-spawn")
    assert popen.expect == {"count": 1}
    assert completed.expect == {"count": 0}
    assert "subprocess.Popen" in (Path(popen.tree) / "subject.py").read_text(encoding="utf-8")
    assert "CompletedProcess" in (Path(completed.tree) / "subject.py").read_text(encoding="utf-8")


def test_every_instrument_has_a_floor_with_a_reason_and_the_cases_to_meet_it() -> None:
    """A floor nobody can argue with is a number; one with too few cases to meet it is a lie."""
    assert set(run.FLOORS) == set(run.SOURCES)
    for instrument, floor in run.FLOORS.items():
        assert floor.cases >= 10, f"{instrument} declares {floor.cases} cases"
        assert len(run.SOURCES[instrument][1]) >= floor.cases, instrument
        assert len(floor.why) > 80, f"{instrument}'s floor has no reason a reader can weigh"


def test_a_wrong_answer_is_a_named_red_and_a_below_floor_run_names_its_case() -> None:
    """The failure surface a reader acts on: which case, and what it said instead."""
    assert run._checks({"count": 0}, Answer(count=1)) == ["count 1 != 0"]
    assert run._checks({"items": ()}, Answer(items=("tests/extra.py",))) == [
        "items not expected ['tests/extra.py']"
    ]
    # A consumer that treated the same answer as a pass is a red of its own: the sentence and what
    # runs are two renderings of one selection, so a green on one is not a green on the pair.
    assert run._checks({"caller": ("fell back",)}, Answer(caller="selected 0 of 9")) == [
        "the consumer is missing 'fell back'"
    ]
    outcome = run.Outcome("spawn-counter", 14, 0.86, None, None, [("completedprocess", ["1 != 0"])])
    floor = run.FLOORS["spawn-counter"]
    assert outcome.problems(floor), "a 0.86 recall met a 1.00 floor and called it green"
    table = "\n".join(run.render([outcome]))
    assert "BELOW FLOOR" in table
    assert "RED spawn-counter/completedprocess: 1 != 0" in table


def test_the_empty_selection_label_names_both_renderings() -> None:
    """One selection, two renderings: the sentence a lane reads and the suite the gate runs.

    A label that dropped either half would go green on the defect it was written for -- a page
    saying "nothing to run" while the gate ran nothing, or the opposite -- so the halves are
    pinned here, where a diff has to argue with them.
    """
    case = next(one for one in IMPACT_CASES if one.name == "empty-selection-is-not-a-pass")
    assert "an empty selection is not a pass" in case.expect["contains"]
    assert "fell back to the whole suite" in case.expect["caller"]


def test_the_runner_exits_non_zero_when_a_floor_cannot_be_met(monkeypatch, capsys) -> None:
    """A declared floor that the corpus cannot reach must be an exit 1, not a printed wish."""
    monkeypatch.setitem(
        run.FLOORS, "spawn-counter", run.Floor(1000, 1.0, None, None, "impossible on purpose")
    )
    code = run.main(["--instrument", "spawn-counter"])
    printed = capsys.readouterr().out
    assert code == 1, "the runner claimed success with 14 cases against a floor of 1000"
    assert "cases is below the declared 1000" in printed
    assert "below floor" in printed


def test_the_published_corpus_is_green(capsys) -> None:
    """The integration run: one row per instrument, every instrument at or above its floor."""
    code = run.main(["--json"])
    report = json.loads(capsys.readouterr().out)
    assert code == 0, report.get("below_floor")
    assert report["below_floor"] == {}
    assert {outcome["instrument"] for outcome in report["outcomes"]} == set(run.FLOORS)
    assert report["cases"] == sum(len(cases) for _baseline, cases, _commit in run.SOURCES.values())


def test_a_labels_file_is_the_runner_s_input_and_a_bad_line_is_a_refusal(tmp_path: Path) -> None:
    """Labels travel as data: the runner reads them back, and a malformed row is not skipped."""
    rows = [_spawn("popen-is-a-spawn")]
    path = tmp_path / "labels" / "spawn-counter.jsonl"
    write_labels(path, rows)
    assert read_labels(path) == rows
    path.write_text(path.read_text(encoding="utf-8") + "not json\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        read_labels(path)
