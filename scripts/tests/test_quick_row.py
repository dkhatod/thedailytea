"""The `affected` row a lane reads: the cut, the order, and the clock (LAW-QUEUE 81).

Split from `test_quick.py` when that file reached the 700-line budget: the four stages and the words
each absence gets stay there, and the one row a lane actually reads lives here. `rev2-quick`
measured the stage at the merged head: **345 node(s) selected, 40 run**, and the row carried neither
number and not the order the 40 were taken in. The rulings this file pins are (1) the row says
`partial 40/345` (or `full N/N`, or `partial 12/40 (time)` when the cut is the clock) and (2) the
sample is ordered by likelihood of failing -- recent red first, then the owning file's last red,
then alphabetical -- and says so on the same row (`ordered: recent-red`), and (3) the rule is the
one the sort actually used: `alphabetical` whenever no failure key discriminated (§81: never the
stronger word for the weaker sort).

The lake fixtures are `quick_lake`'s, the module both halves of the split share.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "tests"))  # the shared lake fixture, not a package

import quick  # noqa: E402  # pyrefly: ignore[missing-import]
import quick_affected as qa  # noqa: E402  # pyrefly: ignore[missing-import]
from quick_lake import drive, ordered_read  # noqa: E402  # pyrefly: ignore[missing-import]

# ------------------------------------------- the row a lane reads: the cut and the order (§81)
#
# `rev2-quick` measured the `affected` stage at the merged head: **345 node(s) selected, 40 run**,
# and the row a lane reads carried neither number and not the order the 40 were taken in. The two
# owner rulings this section pins are (1) the row says `partial 40/345` (or `full N/N`, or
# `partial 12/40 (time)` when the cut is the clock) and (2) the sample is ordered by likelihood of
# failing -- recent red first, then the owning file's last red, then alphabetical -- and says so
# on the same row (`ordered: recent-red`).


def _row(page: str, name: str) -> str:
    """The stage's own row: the only line of the page a lane reads for its state."""
    for line in page.splitlines():
        if line.startswith(f"  {name}"):
            return line
    raise AssertionError(f"no {name} row in:\n{page}")


def test_the_affected_row_says_how_much_of_the_selection_it_ran() -> None:
    stage = quick.Stage("affected", 15.0)
    stage.sample = "partial 40/346"
    stage.rule = "recent-red"
    row = _row(quick.render([stage], base="abc", seconds=1.0), "affected")
    assert "partial 40/346" in row, row
    assert "ordered: recent-red" in row, row


def test_a_sample_nothing_cut_reads_full_and_still_names_its_order() -> None:
    stage = quick.Stage("affected", 9.0)
    stage.sample = "full 345/345"
    stage.rule = "alphabetical"
    row = _row(quick.render([stage], base="abc", seconds=1.0), "affected")
    assert "full 345/345" in row, row
    assert "ordered: alphabetical" in row, row


def test_a_stage_with_no_sample_gains_no_facet() -> None:
    """`static` and `sizes` have no sample: their row must stay byte-identical to today's."""
    stage = quick.Stage("static", 15.0, 0.9)
    stage.measured = True  # a stage that ran its linter and had nothing to sample
    row = _row(quick.render([stage], base="abc", seconds=1.0), "static")
    assert "partial" not in row and "ordered" not in row, row
    assert row == f"  {'static':<8}{0.9:>6.1f} s  of {15.0:>4.0f} s{'':<14} green", row


def test_the_facet_names_the_time_cut_in_the_capped_sample() -> None:
    """Two denominators, because they are two different facts.

    `partial 12/40 (time)` says the *clock* stopped the sample 12 into the 40 the cap allowed;
    `partial 40/345` says the cap stopped it 40 into the 345 the lake selected. A page that named
    only one of them would be answering a question nobody asked.
    """
    assert quick.sample_facet(selected=346, capped=40, ran=12) == "partial 12/40 (time)"
    assert quick.sample_facet(selected=346, capped=40, ran=40) == "partial 40/346"
    assert quick.sample_facet(selected=346, capped=346, ran=346) == "full 346/346"
    assert quick.sample_facet(selected=0, capped=0, ran=0) == ""


def test_the_prefix_is_the_head_of_the_order_that_fits_the_clock() -> None:
    """The head, never a cheaper node further down: the order *is* the likelihood."""
    costs = {"a": 3.0, "b": 3.0, "c": 3.0}
    assert quick.time_prefix(["a", "b", "c"], costs, budget=7.0) == ["a", "b"]
    assert quick.time_prefix(["a", "b", "c"], costs, budget=0.5) == []
    assert quick.time_prefix(["a", "b", "c"], costs, budget=9.0) == ["a", "b", "c"]


def test_an_unmeasured_cost_is_not_a_guess_so_the_whole_sample_runs() -> None:
    """A zero for 'not measured' is the most expensive guess in this stage: it reads as free."""
    assert quick.time_prefix(["a", "b"], {}, budget=1.0) == ["a", "b"]
    # Fewer than half the sample carries a lake row: an estimate over a minority is not one.
    assert quick.time_prefix(["a", "b", "c"], {"a": 99.0}, budget=1.0) == ["a", "b", "c"]


def test_a_stage_the_clock_cut_names_the_time_and_the_number_the_clock_allowed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    nodes = [f"backend/tests/test_n{index:02d}.py" for index in range(40)]
    read = qa.Read(nodeids=nodes, total=346, rule="recent-red")
    read.seconds = dict.fromkeys(nodes, 1.3)
    monkeypatch.setattr(qa, "select", lambda *_a, **_kw: read)
    monkeypatch.setattr(quick, "STARTUP_S", 3.0)
    ran: list[list[str]] = []

    def fake_sh(argv: list[str], *, timeout: float | None = None) -> tuple[int, str]:
        ran.append(argv)
        return 0, "9 passed in 8.0s\n"

    monkeypatch.setattr(quick, "sh", fake_sh)
    stage = quick.stage_affected(base="x", files=["backend/app/x.py"], cap=15.0)
    assert stage.sample == "partial 9/40 (time)", stage.sample
    assert stage.rule == "recent-red", stage.rule
    assert len([one for one in ran[0] if one.startswith("backend/tests/")]) == 9, ran[0]
    assert "ordered: recent-red" in _row(quick.render([stage], base="x", seconds=1.0), "affected")


def test_a_sample_that_cannot_fit_is_not_measured_and_never_a_red(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """LAW-QUEUE 59: `ops` already treats a timeout as `NOT MEASURED`, never red.

    Measured at `cdeefdeb0`: the cap took 40 whole test files from 346, the head of any order is
    `backend/tests/test_curated_breaks.py` at 106 s in the lake, and the child died at 13 s with
    every stream discarded. The stage burned its budget and counted a red for a tree that has no
    defect -- a red that teaches a lane to skip the gate.
    """
    nodes = ["backend/tests/test_big.py", "backend/tests/test_small.py"]
    read = qa.Read(nodeids=nodes, total=346, rule="recent-red")
    read.seconds = {"backend/tests/test_big.py": 106.0}
    monkeypatch.setattr(qa, "select", lambda *_a, **_kw: read)
    monkeypatch.setattr(quick, "STARTUP_S", 3.0)
    ran: list[list[str]] = []
    monkeypatch.setattr(quick, "sh", lambda argv, *, timeout=None: (ran.append(argv), (0, ""))[1])
    stage = quick.stage_affected(base="x", files=["backend/app/x.py"], cap=15.0)
    assert stage.sample == "partial 0/2 (time)", stage.sample
    assert not stage.reds, stage.reds
    assert stage.unmeasurable, "a sample the clock refused must not read green"
    assert not ran, "nothing is run when the lake already says it cannot fit"
    assert "make test-visible" in "\n".join(stage.detail), stage.detail


def test_a_stage_that_could_not_measure_never_reads_green_on_its_row() -> None:
    """The exit code said 2 and the row said `green`: the row is the altitude a lane reads."""
    stage = quick.Stage("affected", 1.0)
    stage.sample = "partial 0/40 (time)"
    stage.unmeasurable = "affected: the clock, not the cap, is what stopped this sample"
    row = _row(quick.render([stage], base="abc", seconds=1.0), "affected")
    assert "NOT MEASURED" in row, row
    assert "green" not in row, row


# ------------------------------------------------------------------ the order (§81, part two)


def test_the_sample_is_ordered_recent_red_then_owning_file_then_alphabetical(
    known_reds: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The whole ruling in one order: own red (a), owning file's red (b), alphabet (c)."""
    read = ordered_read(monkeypatch)
    mine = "scripts/tests/test_quick.py"
    assert read.nodeids == [
        f"{mine}::test_failed_last",
        f"{mine}::test_failed_before",
        f"{mine}::test_failed_first",
        f"{mine}::test_never_itself",
        "scripts/tests/test_check_sizes.py::test_other_file",
    ], read.lines
    assert read.rule == "recent-red", read.rule
    assert read.total == 5, read.total


def test_the_cap_keeps_the_likely_head_and_not_the_alphabet(
    known_reds: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ "Affected" means likeliest to fail: a cap that took the first 2 by name took the wrong 2."""
    read = ordered_read(monkeypatch, cap=2)
    assert read.total == 5, read.lines
    assert [node.split("::")[1] for node in read.nodeids] == [
        "test_failed_last",
        "test_failed_before",
    ]
    assert any("make test-visible" in line for line in read.lines), read.lines


def test_a_lake_with_no_failure_history_says_alphabetical_and_not_recent_red(
    seeded: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Never the stronger word for the weaker sort: no red in the lake is a rule, not a silence."""
    read = drive(monkeypatch, now="b", start="b", seen="b")
    assert read.rule == "alphabetical", read.rule
    assert read.total == 1, read.total


def test_a_sample_the_clock_has_room_for_runs_whole_and_reports_the_cap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The other two facets, through the same `stage_affected` the real tree runs.

    The tree this was measured on can only reach `partial 0/40 (time)` (its lake has 5 coverage
    rows, so every sample is whole test files and the head costs 106 s), so the count cut and the
    uncut sample are proved here: same function, a sample the clock has room for.
    """
    nodes = [f"backend/tests/test_n{index:02d}.py" for index in range(40)]
    ran: list[int] = []

    def fake_sh(argv: list[str], *, timeout: float | None = None) -> tuple[int, str]:
        ran.append(1)
        return 0, "40 passed in 0.4s\n"

    monkeypatch.setattr(quick, "sh", fake_sh)
    for total, expected in ((346, "partial 40/346"), (40, "full 40/40")):
        read = qa.Read(nodeids=nodes, total=total, rule="recent-red")
        read.seconds = dict.fromkeys(nodes, 0.01)
        monkeypatch.setattr(qa, "select", lambda *_a, _read=read, **_kw: _read)
        stage = quick.stage_affected(base="x", files=["backend/app/x.py"], cap=15.0)
        assert stage.sample == expected, stage.sample
        assert "ordered: recent-red" in _row(
            quick.render([stage], base="x", seconds=1.0), "affected"
        )
    assert len(ran) == 2, ran


# ------------------------------------------------- never the stronger word for the weaker sort (F3)
#
# `order_by_likelihood` set the rule from *any* failure key being present, even one that ties across
# the whole sample -- so the row could say `ordered: recent-red` over an order byte-identical to
# `sorted()`. The rule names the sort that ran, so it may only say `recent-red` when a key moved a
# pair.


def test_a_shared_red_that_ties_across_the_sample_is_still_alphabetical() -> None:
    """The reproducer: three nodes, one owning file with a red, no node-level red at all.

    Every node inherits the same file stamp, so the key ties everywhere and the order is
    `sorted()` -- yet the row claimed `recent-red`. Measured on the three-node sample, not argued.
    """
    nodes = [
        "scripts/tests/test_quick.py::test_zzz",
        "scripts/tests/test_quick.py::test_aaa",
        "scripts/tests/test_quick.py::test_mmm",
    ]
    order, rule = qa.order_by_likelihood(
        nodes,
        node_red={},
        file_red={"scripts/tests/test_quick.py": "2026-12-14 18:00:00"},
        node_file=dict.fromkeys(nodes, "scripts/tests/test_quick.py"),
    )
    assert order == sorted(nodes), order
    assert rule == "alphabetical", rule


def test_a_node_red_that_only_ties_is_not_a_rule() -> None:
    """Two nodes carrying the *same* stamp: the key applied and discriminated nothing."""
    nodes = ["b.py::test_two", "a.py::test_one"]
    stamp = "2026-12-14 18:00:00"
    order, rule = qa.order_by_likelihood(
        nodes, node_red=dict.fromkeys(nodes, stamp), file_red={}, node_file={}
    )
    assert order == sorted(nodes), order
    assert rule == "alphabetical", rule


def test_a_mixed_history_whose_key_discriminates_says_recent_red(
    known_reds: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The case the repo's only rule test missed: history that is neither empty nor uniform.

    One node failed most recently and four did not, so the key moved it to the head and the order
    is no longer `sorted()`: `recent-red` is the true word. This is the direction the empty-lake
    test (`test_a_lake_with_no_failure_history_says_alphabetical_and_not_recent_red`) cannot see.
    """
    read = ordered_read(monkeypatch)
    assert read.nodeids != sorted(read.nodeids), read.nodeids
    assert read.rule == "recent-red", read.rule
