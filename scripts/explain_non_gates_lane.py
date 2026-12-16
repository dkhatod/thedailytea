"""The look-up verbs, spliced: the non-gates a lane runs before it edits anything.

`explain_non_gates.py` owns the declared non-gate table and the rule that draws its line; this is
the fourth splice of a shape that was already here three times (`explain_gate_shape.py` holds the
`Gate` dataclass, `explain_gate_audit.py` and `explain_gate_lane.py` hold two tables spliced into
one tuple). It exists for the reason those did: the owner table sat **1 line** under its recorded
700-line budget, so the next classified target could not be added without raising a ceiling or
compressing a row, and a wall that recurs is a missing seam, not bad luck.

The line between the tables is **what a lane arrives holding**. A row here is one of the four
verbs that answer "does this already exist / where is it measured / where does this string
appear" - `find`, `measure`, `search`, and `concepts`, the ledger the first and last of those
read. Every one is a lookup: its answer is a table or a list of hits on the page, and its refusal
is an argument nobody passed, not a verdict on the tree. The product's non-gates stay next door.

Nothing in this file is code: it is the declaration that `explain_targets.census()` reads through
`explain_non_gates.NON_GATES`.
"""

from __future__ import annotations

from makefile_census import NonGate  # pyrefly: ignore[missing-import]

#: The look-up verbs, one row each, moved here verbatim from the owner table.
LANE_NON_GATES: tuple[NonGate, ...] = (
    NonGate(
        target="concepts",
        does=(
            "checks the ledger against the tree it renders (`--check` is the default); "
            "`ARGS=--write` is the only form that writes"
        ),
        because=(
            "the writing form is explicit because a no-argument write regenerated a tracked "
            "file and destroyed another lane's uncommitted ledger - twice; the bare form checks, "
            "exits 1 when the ledger is stale, and never writes"
        ),
    ),
    NonGate(
        target="find",
        does="searches the concept index for one term (`make find TERM=card`)",
        because=("a lookup: its exit 2 is a missing TERM= argument, not a verdict on the tree"),
    ),
    NonGate(
        target="measure",
        does="what states a number about a noun, with `file:line` and one runnable command",
        because=(
            "the answer is the table, not the code: exit 2 means the noun matched none of the four "
            "derived sources, the shape `find` has; a gate would promise a red on a noun nothing "
            "measures"
        ),
    ),
    NonGate(
        target="brief-check",
        does=(
            "runs every premise a brief made checkable and refuses `ABSENT`/`DRIFTED`; a `target` row "
            "yields `RESOLVES` (a name resolving, never what it prints) and only a count row yields `OK`"
        ),
        because=(
            "the answer is a refusal over a corpus the manager owns, not an exit code a gate can read: the "
            "briefs live in the gitignored `harness-local/agent-workflow/briefs/`, so a gate here would "
            "measure one machine and call that coverage"
        ),
    ),
    NonGate(
        target="search",
        does=(
            "resolves a working search binary by *running* it (`rg` on `PATH`, the absolute "
            "`/Users/dkat/.pi/agent/bin/rg`, `git grep`, `grep -rn`), prints which one it used and "
            "what that one hides, then prints the hit lines; a miss is only reported after the "
            "same binary in the same tree finds the known-present control phrase"
        ),
        because=(
            "the answer is the hit lines, not the exit code: exit 0 covers both `4 hits` and `a "
            "proved miss`, and the one number a caller could gate on - exit 2 - means the search "
            "did not run, which is a fact about this host's `PATH` and not about the code under "
            "review. Bare `rg` returned 127 in three lanes in one night while `command -v rg` "
            "succeeded, and empty stdout read exactly like `no matches`; that is why the "
            "refusal lives in the command instead of in a gate a lane must remember to type"
        ),
    ),
)
