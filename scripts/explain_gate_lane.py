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
        id="search-selftest",
        kind="make",
        decision="trust a search that returned nothing, or find out it could not see",
        proves=(
            "both halves of a text search: a phrase known present is found, a phrase known absent "
            "is not, and the paths a default search refuses to walk are printed as data"
        ),
        cost="1 s warm, 22 MB (measured 15 Dec: 3 623 files walked, 442 of them prose in "
        "an ignored tree a bare worktree cannot see at all)",
        when="when a search returns nothing and you cannot tell absence from a blind read",
        sha="5d735ece5",
        prevents=(
            "`rg` answering 1 for absent and 127 for never-ran with identical empty stdout; a "
            "gitignored tree invisible to every worktree; a whitelisted parent walking 3.4 GB"
        ),
        causes=(
            "a phrase you know exists returns nothing: the file is gitignored and every worktree "
            "is blind to it, or the whitelist re-included a heavy parent",
            "`rg` exits 1 for absent and 127 for never-ran with the same empty stdout, so a "
            "missing tool reads as an answer",
        ),
        fix="commit the search-hygiene file so a worktree gets it, whitelist prose directories "
        "rather than their parents, and print the paths a search refuses to walk",
        reproduce="make search-selftest · exit 0, or the line naming the half that is blind",
        exits=(
            ("0", "every half held"),
            ("1", "a half is blind: a phrase present was not found, or one absent was"),
            ("2", "the search did not run — which is not an empty answer"),
        ),
    ),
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
            "seconds scoped — measured 16 Dec at `7d95332c6` on `scripts/impact.py`: 4 of 817 "
            "test files, 47 passed, 28.5 s; the fallback is the whole suite, 639.5 s measured "
            "earlier"
        ),
        when=(
            "before a commit on a branch; nothing runs it automatically, and `make verdict` is "
            "the merge gate"
        ),
        sha="f55104748",
        prevents=(
            "the fast gate's whole-tree minutes for a one-line edit: its static half was scoped "
            "and its suite half was not, so a lane paid for the whole tree over a comment and "
            "nothing in between existed"
        ),
        causes=(
            "`fell back to the whole suite` is the honest answer, not a slow mode: a deletion, "
            "a conftest.py, a declared plugin load site or a file nothing imports is invisible "
            "to a static graph, and a scoped run there would be the lie this target replaced",
            "a doc-only branch exits 0 without running the suite and says so - the static stage "
            "carries the two doc sweeps and is the whole answer for a sentence",
            "the exit code is the child's - the static stage, the selected run or the fallback's "
            "- so make prints 2 for a red: read the receipt line for which stage failed",
            "`BASE` unset uses this lane's claim, else the upstream merge-base "
            "(`base_refusal.start_sha()`); a branch with no upstream refuses exit 2 and says "
            "pass BASE=<the sha your lane started from>, because the selection is the diff and "
            "the wrong diff is a green nobody measured",
        ),
        fix=(
            "read the receipt line first: a red in the static stage is `make verify-static-delta "
            "BASE=<ref>`'s answer, a red in the selection is the test it names, and a one-off "
            "fallback is the graph's known blind spot rather than a bug to silence"
        ),
        reproduce="make verify-changed BASE=<sha>",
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
