"""The guard that keeps the regression corpus honest.

A corpus of "the suite would have caught this" is only worth what its worst entry can be checked
against, and it rots in two silent ways: history is rewritten (or the clone is shallow) and the sha
stops resolving, or an entry is edited to say `caught` without the red run that proves it. Both turn
the asset into prose. The rules live in `corpus_problems()` — one home, in the tool that writes the
file — and this module is the gate that calls them on the checked-in corpus.

The guard's own falsifier is here too: a corrupted copy must be rejected, or the gate is decor.
"""

from __future__ import annotations

import json
from pathlib import Path

import scripts.defect_replay as dr  # pyrefly: ignore[missing-import]

CORPUS = Path(__file__).resolve().parents[2] / "scripts" / "defect_corpus.json"


def test_the_checked_in_corpus_still_describes_real_runs() -> None:
    assert dr.corpus_problems(CORPUS) == []


def test_the_corpus_names_enough_defects_to_be_a_measurement() -> None:
    document = json.loads(CORPUS.read_text())
    defects = document["defects"]
    assert len(defects) >= 12, "a corpus smaller than a dozen replays cannot answer 'how many'"
    assert {one["verdict"] for one in defects} <= {"caught", "missed"}
    assert any(one["verdict"] == "caught" for one in defects), "a corpus of greens measures nothing"
    assert document["measured"]["candidates"] >= len(defects), "the sample must fit the denominator"


def test_the_guard_rejects_a_rewritten_sha_and_an_unproved_catch(tmp_path: Path) -> None:
    damaged = tmp_path / "defect_corpus.json"
    document = json.loads(CORPUS.read_text())
    document["defects"][0]["sha"] = "0" * 40
    document["defects"][-1]["evidence"]["failed"] = []
    document["defects"][-1]["verdict"] = "caught"
    damaged.write_text(json.dumps(document))

    problems = dr.corpus_problems(damaged, root=Path(__file__).resolve().parents[2])

    assert any("does not resolve" in one for one in problems), problems
    assert any("no failing node id" in one for one in problems), problems


def test_an_empty_corpus_is_a_problem_not_a_pass(tmp_path: Path) -> None:
    empty = tmp_path / "defect_corpus.json"
    empty.write_text(json.dumps({"defects": []}))
    assert dr.corpus_problems(empty) == [f"{empty}: names no defect at all"]
