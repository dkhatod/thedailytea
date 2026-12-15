"""The lane-process gates: the ones a lane types before a commit, not a pull request.

`explain_gates.py` owns the product gates and `explain_gate_audit.py` the gate the harness audit
adds; this is the third table, and it exists for the reason changelog 35 measured: the product
catalogue sat **2 lines** under its recorded budget, so the next classified target could not be
added without raising a ceiling or compressing a row. A wall that recurs three times is a missing
seam, not bad luck - and the shape was already here twice (`explain_gate_shape.py` holds the
`Gate` dataclass, `explain_gate_audit.py` holds a second table spliced into the same tuple), so
this is the third splice and not a new mechanism.

The line between the tables is **who the red blocks**. A product gate's red stops a pull request;
a row here stops a commit, and its cost is measured in seconds because a gate a lane cannot afford
is a gate nobody runs. Nothing in this file is code: it is the declaration that
`explain_targets.census()` reads.
"""

from __future__ import annotations

from explain_gate_shape import Gate  # pyrefly: ignore[missing-import]

LANE_GATES: tuple[Gate, ...] = (
    Gate(
        id="quick",
        kind="make",
        decision="commit now, or read the tree-shape red that the 700 s gate would have found",
        proves=(
            "four stages in under a minute: the whole-tree scans that cost seconds, the linters "
            "and the size budget on your files, and the tests the lake says your change can "
            "reach - each printed with its seconds and its skips"
        ),
        cost="9.7/10.6/11.5 s warm on this tree (best of 3); the soft promise is 60 s",
        when="before every commit, in place of verify-fast, which a lane must never start",
        sha="330aa53fd",
        prevents=(
            "changelog 34: every scoped gate green and two cheap tree-shape gates red on the "
            "commit - a raw `subprocess.run` in a new script and a `STATE.md` that lost its "
            "headings. Both were found only by a 719 s wide pair, so a lane that could not "
            "afford the 12 minutes shipped them"
        ),
        causes=(
            "a red already on your base: stage 1 names a red and never attributes it",
            "`affected: unknown (<file> - no run executed it)` is not 'untested': nothing under "
            "scripts/ or harness/ can carry a coverage edge",
            "a dirty tree is reported, not fatal: a green on one is about your working tree",
        ),
        fix=(
            "fix the red the stage names - tree-shape prints its node and line, a size breach "
            "means split the file, and `make verify-static FILES=<file>` isolates one"
        ),
        reproduce="make quick",
        exits=(
            ("0", "every stage green, on a clean tree"),
            ("1", "a stage red - any of the four"),
            (
                "2",
                "a stage could not measure: the shape budget ran out, or the lake and the "
                "manifest were both empty. `make` also reports 2 for any failed recipe",
            ),
        ),
    ),
    Gate(
        id="verify-changed",
        kind="make",
        decision=(
            "commit this branch now, or read what the scoped run selected out and what it "
            "refused to measure"
        ),
        proves=(
            "the static stage on the changed files is green and so are the tests those files "
            "reach through the reverse import closure; where the graph cannot attribute a change "
            "it names the reason and runs the whole suite instead, so a green never means fewer "
            "tests than the risk"
        ),
        cost=(
            "6.7 s scoped on the commit that landed it - 1.0 s static plus 4.1 s of the 42 tests "
            "that reach a 3-file change, 3 of 756 test files selected; the fallback is the whole "
            "suite, 639.5 s measured there"
        ),
        when=(
            "before a commit on a branch; nothing runs it automatically, and `make verdict` is "
            "the merge gate"
        ),
        sha="f55104748",
        prevents=(
            "the fast gate's 1364 s for a one-line edit: its static half was scoped and its suite "
            "half was not, so a lane paid for the whole tree over a comment and nothing in "
            "between existed"
        ),
        causes=(
            "`fell back to the whole suite` is the honest answer, not a slow mode: a deletion, "
            "a conftest.py, a declared plugin load site or a file nothing imports is invisible "
            "to a static graph, and a scoped run there would be the lie this target replaced",
            "a doc-only branch exits 0 without running the suite and says so - the static stage "
            "carries the two doc sweeps and is the whole answer for a sentence",
            "the exit code is the child's - the static stage, the selected run or the fallback's "
            "- so make prints 2 for a red: read the receipt line for which stage failed",
            "`BASE` defaults to origin/main, so a branch cut from a lane tip passes THE tip: the "
            "selection is the diff, and the wrong diff is a green nobody measured",
        ),
        fix=(
            "read the receipt line first: a red in the static stage is `make verify-static-delta "
            "BASE=<ref>`'s answer, a red in the selection is the test it names, and a one-off "
            "fallback is the graph's known blind spot rather than a bug to silence"
        ),
        reproduce="make verify-changed BASE=HEAD~3",
        exits=(
            ("0", "green: the static stage and the selected tests, or the doc-only branch, passed"),
            (
                "child",
                "the child's own code - the static stage's, the selected run's or the whole-suite "
                "fallback's - never a summary's and never a pipeline's",
            ),
            ("2", "NOT MEASURED: no BASE, so there is no change to select"),
        ),
    ),
)
