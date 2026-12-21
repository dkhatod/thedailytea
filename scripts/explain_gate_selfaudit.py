"""The self-audit gates: the harness's own written claims are true, not the product.

`explain_gates.py` owns the product gates, `explain_gate_audit.py` the gate the harness audit adds
and `explain_gate_lane.py` the ones a lane types before a commit; this is the fourth table, and it
exists for the reason the third one does: a table that is 32 lines under its recorded budget
cannot take four more entries without raising a ceiling or compressing a row, and this repository
forbids both.

The line between the tables is **what the exit code judges**. A product gate's red stops a pull
request, a lane gate's stops a commit, and a row here stops a *claim the harness prints about
itself*: a tooling page's verbs (`vocabulary`). It exits 1 on a defect of the tree - which is
what makes it a gate rather than the instruments `harness/selftest.toml` calls their rows.
Nothing in this file is code: it is the declaration `explain_targets.census()` reads.
"""

from __future__ import annotations

from explain_gate_shape import Gate  # pyrefly: ignore[missing-import]

SELF_AUDIT_GATES: tuple[Gate, ...] = (
    Gate(
        id="vocabulary",
        kind="make",
        decision=(
            "trust the command a tooling page hands a lane, or fix the page before an agent runs "
            "a verb that does not exist"
        ),
        proves=(
            "every backticked `make <target>` in the pages a lane reads now - `docs/harness/`, "
            "the agent-facing `AGENTS.md` and `README` files - names a rule the Makefile has, "
            "and so does every docstring or comment line that starts with `make`"
        ),
        cost=(
            "under a second warm: 0.85 s measured with make and uv startup, and its own line "
            "counts 631 claims in 97 files; no network"
        ),
        when=(
            "the unscoped form of `make verify-static` runs it first, and `make verify-docs` runs "
            "it too, so before a pull request; a brief or an ADR is report-only and never blocks"
        ),
        sha="6e791d631",
        prevents=(
            "21 make targets were named in the pages a lane reads and defined nowhere - `make "
            "board`, `make impact`, `make routine`, `make writing-lint` - so the page said 'use "
            "this' and the tool said 'there is no this', and the agent invented a substitute or "
            "spent a turn guessing"
        ),
        causes=(
            "a bare prose scan reports `make the` and `make it` as missing targets (37 of them, "
            "measured): a claim is a backticked `make <target>`, never the two words in a sentence",
            "a page may name a target it admits is absent within the same line - planned, "
            "retired, queued - and without that marker the honest fix is deleting a plan from a "
            "plan",
            "only the pages a lane reads now are enforced: a red inside an old brief or an ADR is "
            "history, and the fix is the page that replaced it, not the ADR",
        ),
        fix=(
            "rename the dead verb to the one that exists (`make lane` -> `make lanes`), or "
            "mark it planned within the same line; the enforced set and the marker rule are the "
            "docstring of scripts/vocab.py"
        ),
        reproduce="make vocabulary",
        exits=(
            ("0", "every enforced claim resolves; the count line names the pages it did not judge"),
            ("1", "an enforced page names a `make` target the tree does not have"),
            ("2", "could not read a side: no Makefile in the root it was pointed at"),
        ),
    ),
)
