"""The audit's own gate entries, kept out of a catalogue that is full.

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
        id="law-check",
        kind="make",
        decision=(
            "spend an hour on a rule's artefact, or send the rule back to say where it is true"
        ),
        proves=(
            "every rule of the law states where it is true (a LANDED sha, an UNMERGED branch, or "
            "PROSE), and every path and `make` target it names exists at HEAD or on the branch the "
            "rule declares"
        ),
        cost="about two seconds: one git read per branch a rule declares, and one line per rule",
        when="the lane that touches the law; before quoting a rule in a brief",
        sha="a0804f5dd",
        prevents=(
            "the queue a reader treats as law asserted artefacts the tree did not have - §42's "
            "`make quick`, §49's resolver, §60/§62's `reap`, §63's three scripts - and nothing "
            "could tell those rules from the twelve that landed: 1 of 28 was enforced, 25 prose"
        ),
        causes=(
            "a rule quoting an unlanded artefact: strike it (`~~scripts/x.py~~`) or declare "
            "`UNMERGED @ <branch>`, and the page prints which escape it used",
            "a bare file name two live files share (`ops.py`) is not a claim; a name no file "
            "carries is",
            "exit 2 on a dirty tree is not a failure of the law: an uncommitted file is not a fact "
            "about the tree",
        ),
        fix=(
            "add the status header, strike the name the rule asserts absent, or delete a rule "
            "whose artefact exists on no branch"
        ),
        reproduce="make law-check",
        exits=(
            (
                "1",
                "a rule with no status header, a path or target absent from the tree, or a "
                "LANDED sha that is not an ancestor",
            ),
            ("2", "dirty tree, or no law page in this checkout: NOT MEASURED, never green"),
        ),
    ),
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
)
