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


# --- the blind-spot rules (`scripts/corpus_guard.py`) ---------------------------------------
#
# A `missed` entry is a claim about the suite, and it can rot without anyone editing it: the suite
# may stop being blind. These are the falsifiers for the two ways that happens, each built from a
# real pair in this repository's history so the guard is checked against the shape it will meet.

#: A real pair: the later fix brought `backend/tests/test_curated_head_carry.py`; the path is the
#: one only that later fix touches after the earlier sha, so this stays a single-supersession fixture.
EARLIER, LATER = (
    "adebf2cf292115f23a58a8853eb332b4726a98b3",
    "3714bb0d565e6997c0400bf816ae669245bc789d",
)
BOOK = "backend/tests/test_curated_head_carry.py"


def _corpus_copy(tmp_path: Path) -> tuple[Path, dict]:
    """The checked-in corpus as data, plus a path to write a damaged copy to."""
    document = json.loads(CORPUS.read_text())
    return tmp_path / "defect_corpus.json", document


def _missed(document: dict) -> dict:
    return next(one for one in document["defects"] if one["verdict"] == "missed")


def test_a_miss_that_does_not_say_what_kind_it_is_fails_the_guard(tmp_path: Path) -> None:
    """`missed` alone cannot be acted on: hole, environment and lesson need different answers."""
    path, document = _corpus_copy(tmp_path)
    del _missed(document)["blind"]
    path.write_text(json.dumps(document))

    problems = dr.corpus_problems(path, root=Path(__file__).resolve().parents[2])

    assert any("no `blind` field" in one for one in problems), problems


def test_a_hole_whose_witness_was_never_red_is_prose(tmp_path: Path) -> None:
    """A hole claims the suite *could* have caught it: that claim is a red run or nothing."""
    path, document = _corpus_copy(tmp_path)
    hole = next(
        one for one in document["defects"] if (one.get("blind") or {}).get("kind") == "hole"
    )
    hole["blind"]["witness_red"] = {"exit": 0, "failed": []}
    path.write_text(json.dumps(document))

    problems = dr.corpus_problems(path, root=Path(__file__).resolve().parents[2])

    assert any("no red run" in one for one in problems), problems


def test_the_guard_names_a_later_fix_that_brought_a_test_over_the_same_code(
    tmp_path: Path,
) -> None:
    """A blind spot closed by a later test must not stay on the books: the guard says so once."""
    path, document = _corpus_copy(tmp_path)
    entry = _missed(document)
    entry.update({"sha": EARLIER, "fixed": [BOOK]})
    path.write_text(json.dumps(document))

    problems = dr.corpus_problems(path, root=Path(__file__).resolve().parents[2])

    assert any("may be closed" in one and LATER[:8] in one for one in problems), problems

    # Naming the later commit after looking is the way out, so the rule asks rather than forbids.
    entry["blind"] = {
        "kind": "lesson",
        "note": "looked at 3714bb0d: a folio rule, not this one",
        "reviewed": LATER,
    }
    path.write_text(json.dumps(document))

    assert dr.corpus_problems(path, root=Path(__file__).resolve().parents[2]) == []
