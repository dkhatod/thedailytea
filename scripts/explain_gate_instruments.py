"""The gates that prove the harness's own instruments: sabotage, the knob proofs, the flake hunt.

Three entries moved here when the catalogue passed its recorded budget, and they moved because they
are one kind of thing: each proves that *another* gate can fail. `make sabotage` mutates code and
asks whether a guard bites; `make knob-proofs` changes a number's input and asks whether it moves;
`make flake-test` patches its own classifier into "never unstable" and "always unstable".

They are spliced into `scripts/explain_gates.GATES` where the entries used to sit, the same way
`AUDIT_GATES`, `LANE_GATES` and `SELF_AUDIT_GATES` are: one file owns the shape of a gate, and each
family owns its rows.
"""

from __future__ import annotations

from explain_gate_shape import Gate  # pyrefly: ignore[missing-import]

#: The instrument-proving gates, in catalogue order.
INSTRUMENT_GATES: tuple[Gate, ...] = (
    Gate(
        id="sabotage",
        kind="make",
        decision="trust this guard, or write the mutation it lacks",
        proves=(
            "every guard in the catalogue still fails when its own subject is broken, "
            "for its own reason string, and goes green again byte-identical"
        ),
        cost="~38 s warm here, 15/15 guards, one gate command each",
        when="nightly job `guards`, in a detached worktree of the night's revision",
        sha="f2f7018c",
        prevents=(
            "a guard that cannot fail: an assertion weakened to whatever the code does "
            "stays green in its own gate forever, and only a mutation tells that apart "
            "from a guard that proves something"
        ),
        causes=(
            "a mutation is a real edit: run it in your own worktree, "
            "never in a checkout another step shares",
            "an UNPROVABLE row is presented, not failed: a guard needing a new "
            "directory (the layer list, the empty features/) cannot be mutated in place",
            "a red naming a reason string means the guard's message moved, "
            "not that the product broke",
        ),
        fix=(
            "restore the assertion the mutation removed, so the guard fails for its own "
            "reason string; `--only NAME` runs one entry"
        ),
        reproduce="make sabotage",
    ),
    Gate(
        id="knob-proofs",
        kind="make",
        decision="quote a number from a census page, or say which numbers nobody has moved yet",
        proves=(
            "every number a lane quotes off these pages moves when one named input is "
            "changed, in the predicted direction, and the tree is byte-identical afterwards"
        ),
        cost=(
            "~11 s warm, 13 proofs, two of which edit this checkout under a restore: "
            "`evidence/tier/table.tsv`, and `harness/scenarios/cases_spawn.py` (the corpus's case "
            "count, three 48-tree runs at 2.4 s each)"
        ),
        when=(
            "`make selftest` (nightly) proves it alive; a lane runs it before quoting one of "
            "its numbers, which is what the exit-2 refusal asks for"
        ),
        sha="5bf0b4efd",
        prevents=(
            "four counted claims on 15 Dec were wrong or unmeasurable and every one was "
            "caught by a human asking, not by a test: `impact-base` attributed 0 of 15 real "
            "commits, a spawn counter counted a *result* as a spawn (pin 117, tree 115), and "
            "a size budget at 100 % was said to be unable to detect growth and did"
        ),
        causes=(
            "a red naming `no function` means the row's `proof` and the function in "
            "`scripts/knob_inputs*.py` disagree - the proof was renamed or deleted",
            "exit 2 is the honest absence, never debt: a page prints a number and no input "
            "has moved it, so re-derive the knob rather than adding a row saying you will",
            "a red saying `the proof left the tree changed` means a fixture did not restore "
            "- that is a lane's edit wearing a test's clothes, and the message carries both "
            "`git status` snapshots",
        ),
        fix=(
            "write the proof in `scripts/knob_inputs_pages.py` (a page's fixture) or "
            "`scripts/knob_inputs.py` (a gate's own output), then name it in the row: "
            "`--only NAME` runs one"
        ),
        reproduce="make knob-proofs",
        exits=(
            (
                "make knob-proofs",
                "0 every registered number moved and came back; 1 a proof is red (the number "
                "did not move, or the tree was left changed); 2 an instrument prints a number "
                "with no proof - NOT MEASURED, never a green",
            ),
        ),
    ),
    Gate(
        id="flake-test",
        kind="make",
        decision="quote a sweep's stability, or say the detector cannot tell stable from flake",
        proves=(
            "the flake hunt still measures: its classifier is patched to 'never unstable' "
            "and 'always unstable' and both go red, then a 50/50 coin is flagged beside a "
            "deterministic file that must not be"
        ),
        cost="~4 s bare (`--selftest`); a sweep is RUNS x files and belongs under memguard",
        when="nightly job `guards`; and before any sweep you intend to quote",
        sha="76eb9b5d",
        prevents=(
            "a hunt that returned 0 always: 'no node varied' and 'the detector never "
            "looked' printed the same green, and two wrongness classes (a junit with "
            "zero cases, importlib classnames) were only found by running it"
        ),
        causes=(
            "exit 2 is 'measured nothing', never a pass - read it before believing a green sweep",
            "a DBT sweep needs a database server; bare `make flake-test` "
            "is the selftest and needs none",
            "1 means a node varied, 3 means the selftest failed: an overloaded rc "
            "read backwards sends you hunting a flake that is not there",
        ),
        fix=(
            "fix the classifier the selftest patches, never the coin: a selftest red means "
            "the detector cannot tell stable from unstable"
        ),
        reproduce="make flake-test",
    ),
)
