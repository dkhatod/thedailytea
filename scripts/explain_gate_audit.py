"""The audit and CI-aggregate gate entries, kept out of a catalogue that is full.

`scripts/explain_gates.py` is at its recorded budget (948 lines) and 282 over the 700-line hard
ceiling, so a new gate cannot be added there without either raising a ceiling or splitting the file.
Splitting is the rule (AGENTS.md: "split unrelated responsibilities before growing a module"), and
this is the smallest honest split: the gate a *harness audit* adds is not the same responsibility as
the product gates the catalogue documents. `explain_gates.GATES` concatenates this tuple, so no
consumer sees a second catalogue.
"""

from __future__ import annotations

from explain_gate_shape import Gate  # pyrefly: ignore[missing-import]

#: The instruments check: every declared instrument must refuse one malformed input.
AUDIT_GATES: tuple[Gate, ...] = (
    Gate(
        id="instruments",
        kind="make",
        decision="trust a refusal, or hear in 90 s that a tool answers what it cannot measure",
        proves=(
            "every declared instrument, handed one malformed input, exits non-zero and prints "
            "refusal it promised - never a table of `-` and never a traceback"
        ),
        cost="about 3 s for three probes, all local; it writes a scratch fixture and nothing else",
        when="nightly's guards job, and after changing an instrument's exit contract",
        sha="27c2b20dc",
        prevents=(
            "`make capacity-report` printed a dash in every `cpu_s` column of a real receipts file "
            "and exited 0; a blind reviewer spent 75 minutes finding it, this finds it in 90 s"
        ),
        causes=(
            "a probe's phrase is its contract: change the phrase and the probe together",
            "a tool that refused for the wrong reason (no venv, no lake) is why each probe needs "
            "a phrase, not just an exit code",
        ),
        fix="make the instrument refuse the input, or move the input out of the declared set",
        reproduce="make instruments",
        exits=(
            ("0", "every declared probe refused its malformed input"),
            ("1", "an instrument answered an input it cannot measure - the red this exists for"),
            ("2", "the filter selected no probe: a check that measured nothing is not a green"),
        ),
    ),
    Gate(
        id="ci-aggregate",
        kind="ci",
        decision="trust one required check name, or merge while a blocking job is missing or red",
        proves=(
            "every blocking verify job (backend-floor, static, frontend, e2e, security, "
            "docker-boot, env-matrix, drills) is present and succeeded"
        ),
        cost="seconds after the slowest blocking job; no services and no checkout",
        when="every verify workflow run: the backend job is the one required aggregate check",
        sha="2d9d2b3b3",
        prevents=(
            "a required check that reads green while an independent gate failed, was skipped, "
            "was cancelled, or never ran: the aggregate rejects every non-success need"
        ),
        causes=(
            "a job skipped by a condition reports skipped, never success: the aggregate reds",
            "a missing needs entry or a cancelled dependency is not green: the failure names it",
            "the needs list is one owner: add a new blocking job there or it does not gate",
        ),
        fix="read the aggregate log line naming the unsuccessful job, then open that job",
        reproduce="make prepush ARGS=--dry-run",
        exits=(
            ("0", "every blocking job is present and succeeded"),
            ("1", "at least one blocking job failed, was cancelled, skipped or missing"),
            ("2", "no needs context was readable; fail closed"),
        ),
    ),
)
