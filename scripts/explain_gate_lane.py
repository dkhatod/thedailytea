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
            "`affected: unknown (<file> - no run executed it)` is not 'untested': the lake "
            "records backend/app, frontend/src, scripts and harness, and the file still needs a "
            "fed run that imports it - `scripts/tests` is not in `make test-visible`'s selection",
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
                "cannot be trusted - nothing was measured: the clock could not finish the "
                "sample, the shape budget ran out, or the lake and the manifest were both "
                "empty; the cause is on the page's first line. `make` also reports 2 for any "
                "failed recipe. A dirty tree is reported, never an exit code",
            ),
        ),
    ),
)
