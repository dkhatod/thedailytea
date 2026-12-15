"""The self-audit gates: the harness's own written claims are true, not the product.

`explain_gates.py` owns the product gates, `explain_gate_audit.py` the gate the harness audit adds
and `explain_gate_lane.py` the ones a lane types before a commit; this is the fourth table, and it
exists for the reason the third one does: a table that is 32 lines under its recorded budget
cannot take four more entries without raising a ceiling or compressing a row, and this repository
forbids both.

The line between the tables is **what the exit code judges**. A product gate's red stops a pull
request, a lane gate's stops a commit, and a row here stops a *claim the harness prints about
itself*: a tooling page's verbs (`vocabulary`), the counts line pinned in
`evidence/tier/PROPOSAL.md` (`tier-census`), and a rate that never says what it is a fraction of
(`denominator`, ADR 0195). All three print the evidence they judge, and all three exit 1 on a
defect of the tree - which is what makes them gates rather than the instruments
`harness/selftest.toml` calls their rows. Nothing in this file is code: it is the declaration
`explain_targets.census()` reads.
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
            "rename the dead verb to the one that exists (`make lane` -> `make lane-start`), or "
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
    Gate(
        id="tier-census",
        kind="make",
        decision=(
            "quote the counts line in evidence/tier/PROPOSAL.md, or re-derive it from table.tsv "
            "and fix the pin"
        ),
        proves=(
            "the line PROPOSAL.md carries is the one `table.tsv` re-derives - one row per tracked "
            "candidate, no git read behind the arithmetic - so the page and the table cannot "
            "disagree about how many things this repo has"
        ),
        cost="0.04 s warm: two files read, one line re-printed",
        when=(
            "the `[[instrument]]` row `make selftest` runs (nightly workflow), and after any edit "
            "to evidence/tier/table.tsv"
        ),
        sha="3f6f8b1d1",
        prevents=(
            "a lane deleted 9 stale rows from `table.tsv` and left PROPOSAL.md:7 pinning "
            "`500 · 95`: `counts.py` went exit 0 -> 1 while every gate stayed green, because "
            "nothing ran it"
        ),
        causes=(
            "exit 2 is NOT MEASURED, not a mismatch - the proposal page is missing (pass "
            "`ARGS=--proposal=<path>`) - and a refusal read as a red sends you to the wrong file",
            "a mismatch is usually the table that moved: `evidence/tier/table.tsv` gained a row "
            "and `PROPOSAL.md` kept the old pin, or the reverse",
            "`ARGS=--table` prints the per-universe counts and judges nothing; the verdict is the "
            "bare form's exit code",
        ),
        fix=(
            "paste the line the tool prints into evidence/tier/PROPOSAL.md, or correct the row in "
            "evidence/tier/table.tsv when the candidate it counts is wrong; the derivation is "
            "evidence/tier/counts.py"
        ),
        reproduce="make tier-census",
        exits=(
            ("0", "the page carries the derived line"),
            ("1", "MISMATCH: the page does not carry it"),
            ("2", "NOT MEASURED: the page it must agree with is not there"),
        ),
    ),
    Gate(
        id="denominator",
        kind="make",
        decision=(
            "quote a rate as a fraction of a population, or register the denominator before the "
            "number is read as a share"
        ),
        proves=(
            "every registered instrument prints `measured/eligible` - or `? / ?` with the reason "
            "it cannot be enumerated - from its real store and with the store's newest row; and "
            "no rate line in the tree prints a share with no denominator beyond the 4-place "
            "baseline"
        ),
        cost=(
            "3.0 s warm measured on this tree, mostly the duckdb lake read; a cold cache pays one "
            "duckdb wheel through `uv --no-project --with duckdb` and the selftest row allows 60 s"
        ),
        when=(
            "manual, and no recipe runs it yet: a lane reads it when it adds an instrument that "
            "prints a rate, and `make selftest` grades its row (ADR 0195)"
        ),
        sha="25c1ca01d",
        prevents=(
            "seven instruments printed a rate over a subset of the population they named and none "
            "printed the subset (ADR 0195); each was fixed as its own bug, and the eighth is what "
            "this ratchet stops"
        ),
        causes=(
            "UNKNOWN is an answer, not a zero: an absent, torn or below-floor store prints `? / ?` "
            "with its reason, and `0 %` there is the defect this registry exists to stop",
            "one torn jsonl line turns the row into `UNKNOWN (N of M unreadable)` - a partial "
            "read is never a certificate - so fix the store before chasing the number",
            "the recipe reprints the tool's own code on its last line because make turns every "
            "failing recipe into 2: read that line, not make's",
            "`ARGS=--only <name>` exits 2 when nothing registers that name: a filter matching "
            "nothing must not look like a clean registry",
        ),
        fix=(
            "add or fix the row in scripts/denominator.py - a name, the axis it counts, and a "
            "callable that reads the real store - and pass `ARGS=--only <name>` to check it "
            "alone; a new bare rate is a line to give a denominator, never a baseline bump"
        ),
        reproduce="make denominator",
        exits=(
            ("0", "every row measured, and no new bare rate appeared"),
            (
                "1",
                "a row with no way to compute its numbers, a producer that crashed, or a bare "
                "rate above the baseline",
            ),
            ("2", "`--only` named an instrument the registry does not hold"),
        ),
    ),
)
