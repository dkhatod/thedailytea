"""The audit's own gate entry: `make instruments`, kept out of a catalogue that is full.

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
        decision="trust a tool's refusal, or hear in 90 s that it answers what it cannot measure",
        proves=(
            "every declared instrument, handed one malformed input, exits non-zero *and* prints the "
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
)
