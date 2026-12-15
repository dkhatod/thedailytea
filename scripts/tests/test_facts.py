"""`make facts` keeps one promise: a row that stops being true is red, and names itself.

A brief's premises rot (28 of 30 lanes recorded a false one; 44 of 55 were mechanical), and the
counter-search found the cost is the *order*: the same check after writing cost one lane ~7
minutes and four commands. So this file guards the two things that would make the order useless
if they broke, and nothing else:

1. **a row is a measurement, not a sentence.** A count row's `verify` must *assert* the number it
   recorded (`test "$(<probe>)" -eq N`), not merely re-run the probe -- a probe that succeeds has
   never seen a count move, which is the `count_stale` class wearing a green checkmark. A path
   row's `verify` must be a `test -e`/`test ! -e`, so its truth is the filesystem's.
2. **a seed the tree contradicts is a finding, not a row.** The generator must refuse to write a
   path row claiming absence for a file that is there, and say so on stderr -- a row that quietly
   flipped would make the index agree with itself and disagree with the tree.

The schema guard (`test_every_row_carries_the_six_fields`) is cheap and catches the hand-edit:
`evidence/facts.jsonl` is generated, and a person editing it by hand is the drift the generator
exists to prevent.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

import facts  # noqa: E402  # pyrefly: ignore[missing-import]

FACT_KEYS = {"id", "claim", "source", "verify", "kind", "verified_at"}
KINDS = {"path", "count", "target", "env"}


def rows() -> list[dict[str, str]]:
    return [json.loads(line) for line in facts.OUT.read_text().splitlines() if line.strip()]


# --- 1. a row is a measurement -------------------------------------------------------------------


def test_every_count_row_asserts_the_number_it_recorded() -> None:
    counted = [row for row in rows() if row["kind"] == "count"]
    assert counted, "no count rows: the class this guards is not in the file at all"
    for row in counted:
        assert row["verify"].startswith('test "$('), row["id"]
        assert " -eq " in row["verify"], (
            f"{row['id']} re-measures without comparing: {row['verify']}"
        )


def test_every_path_row_verifies_by_existence_not_by_prose() -> None:
    for row in rows():
        if row["kind"] != "path":
            continue
        head = " ".join(row["verify"].split(" ")[:2])
        # A path row asserts existence; the run-dir schema row asserts membership in the tuple
        # that declares it, because the dir it describes is machine-local and pruned.
        assert head in {"test -e", "test !"} or "_SOURCE_FILES" in row["verify"], (
            f"{row['id']}: {row['verify']}"
        )


def test_an_absent_path_row_exists_and_a_present_one_too() -> None:
    """Both halves of the 22-instance class are represented, or the index only answers one."""
    claims = [row["claim"] for row in rows() if row["kind"] == "path"]
    assert any("does not exist" in claim for claim in claims), "no negative path row"
    assert any("does not exist" not in claim for claim in claims), "no positive path row"


# --- 2. a contradicted seed is a finding, never a flipped row -----------------------------------


def test_a_seed_the_tree_contradicts_is_a_finding_and_not_a_row(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The defect this refuses: a path row that says 'absent' about a file that is present."""
    lie = facts.Seed(
        id="path-this-tree-has",
        kind="path",
        source="scripts/facts.py",
        expect="absent",
        probe="test ! -e scripts/facts.py",
        claim="`scripts/facts.py` does not exist on this tree",
        verify="test ! -e scripts/facts.py",
    )
    monkeypatch.setattr(facts, "seeds", lambda: (lie,))
    written, findings = facts.build()
    assert written == [], "a seed the tree contradicts was written anyway"
    assert findings and "path-this-tree-has" in findings[0]


def test_an_unmeasurable_count_is_never_written(monkeypatch: pytest.MonkeyPatch) -> None:
    """A count whose probe prints nothing must never be written, as `0` least of all."""
    bad = facts.Seed(
        id="count-broken",
        kind="count",
        source="scripts/facts.py",
        expect="false",
        probe="false",
        claim="the tree declares {n} things",
        verify="false",
    )
    monkeypatch.setattr(facts, "seeds", lambda: (bad,))
    written, findings = facts.build()
    assert written == []
    assert findings and "not agree with the seed" in findings[0]


# --- the file itself -------------------------------------------------------------------------


def test_every_row_carries_the_six_fields_and_a_known_kind() -> None:
    for row in rows():
        assert set(row) == FACT_KEYS, f"{row.get('id')}: {sorted(set(row) ^ FACT_KEYS)}"
        assert row["kind"] in KINDS, row["id"]
        assert row["source"], row["id"]


def test_ids_are_unique_and_the_file_is_sorted_so_it_diffs_cleanly() -> None:
    ids = [row["id"] for row in rows()]
    assert len(ids) == len(set(ids)), "duplicate id"
    assert ids == sorted(ids), "unsorted rows make every regeneration a full-file diff"


def test_verified_at_is_a_commit_and_not_a_date() -> None:
    """A date says when somebody wrote it; only a sha says what tree the claim is about."""
    import re

    for row in rows():
        assert re.fullmatch(r"[0-9a-f]{7,40}", row["verified_at"]), (
            f"{row['id']}: {row['verified_at']!r}"
        )


def test_the_tree_census_is_classified_so_the_index_cannot_be_an_orphan() -> None:
    """`make facts` must be a target the census knows, or a tool nobody can find."""
    import explain_targets  # pyrefly: ignore[missing-import]
    import makefile_census  # pyrefly: ignore[missing-import]

    targets = makefile_census.makefile_targets(facts.ROOT.joinpath("Makefile").read_text())
    assert "facts" in targets and "fact" in targets
    assert explain_targets.non_gate("facts") is not None
    assert explain_targets.non_gate("fact") is not None


# --- 2b. the check path refuses what it cannot read, and these tests *call* `check()` -------------
#
# The four failures below were invisible to this file for exactly one reason: nothing called
# `check()`. Ten tests exercised `build()` and `render()` and described a path none of them ran,
# so a `null` line tracebacked (`TypeError`), a syntax error tracebacked (`JSONDecodeError`), and
# every one of them exited **1** -- the same code as "a fact is stale". A reader of `make facts
# ARGS=--check` cannot tell a stale row from a ledger it could not parse, which is a check with a
# writer's ambiguity (LAW-QUEUE 52/DEAD ENDS: a check must refuse, not guess).

LEDGER_SHAPES = {
    "a null line": "null\n",
    "a list line": "[]\n",
    "an object with no verify": "{}\n",
    "a syntax error": '{"id": "x", "verify": \n',
}


@pytest.fixture()
def ledger(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """A ledger path `check()` reads, with the two ambient questions answered honestly."""
    out = tmp_path / "facts.jsonl"
    monkeypatch.setattr(facts, "OUT", out)
    monkeypatch.setattr(facts, "dirty", lambda: False)
    monkeypatch.setattr(facts, "head_sha", lambda: "0123456")
    return out


@pytest.mark.parametrize(("label", "body"), sorted(LEDGER_SHAPES.items()))
def test_check_refuses_a_row_it_cannot_read_with_exit_two(
    label: str, body: str, ledger: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """2 is "cannot vouch", 1 is "a fact is stale", and a traceback is neither."""
    ledger.write_text(body)
    assert facts.check() == 2, f"{label} was not refused"
    held = capsys.readouterr()
    assert "facts:" in held.err, f"{label}: the refusal did not name itself"
    assert "Traceback" not in held.err + held.out


def test_check_still_exits_one_for_a_row_that_stopped_holding(
    ledger: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The refusals above must not swallow the one answer `--check` exists to give."""
    ledger.write_text(
        json.dumps(
            {
                "id": "x",
                "kind": "path",
                "claim": "c",
                "source": "s",
                "verify": "test -e /nonexistent/harness-guard",
                "verified_at": "0",
            }
        )
        + "\n"
    )
    assert facts.check() == 1
    capsys.readouterr()
