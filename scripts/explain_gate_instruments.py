"""The gates that prove the harness's own instruments: sabotage, the parameter proofs, the flake
hunt.

Three entries moved here when the catalogue passed its recorded budget, and they moved because they
are one kind of thing: each proves that *another* gate can fail. `make sabotage` mutates code and
asks whether a guard bites; `make parameter-proofs` changes a number's input and asks whether it
moves;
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
        id="tip-audit",
        kind="make",
        decision="quote a wall's number, or re-run the wall it came from",
        proves=(
            "the four validation walls still describe *this* tree: every mutation anchor "
            "still occurs in its target, every `expect = row` instrument has a parameter proof, "
            "no two walls disagree about one number, and one number read by several walls "
            "comes from one owner"
        ),
        cost="0.2 s: it reads the catalogues and runs no proof, which is the whole point",
        when=(
            "before quoting any number from `sabotage`, `parameter-proofs`, `scenarios` or the "
            "parity tests, and after any lane touches `sabotage*`, `parameter_proofs*`, "
            "`harness/scenarios/` or `harness/selftest.toml`"
        ),
        sha="4424658bb",
        prevents=(
            "a certificate that is true only at the sha it was minted at: on 15 Dec the "
            "walls read 20/26 and 10 proved at the tip while each was green at its own "
            "commit, two anchors had silently stopped matching, and `0/15` was printed "
            "beside a sibling wall's twelve -- every one of those was visible in the files "
            "without running anything"
        ),
        causes=(
            "a red names the certificate, not the product: the guard may be fine and its "
            "anchor stale, which `INEFFECTIVE` would have said forty seconds later",
            "`STALE` on a wall means its inputs moved at `HEAD`: whatever its last green "
            "said was true at its own sha",
        ),
        fix=(
            "repair what it names -- move the anchor to the line that exists now, write the "
            "parameter proof, or point the wall at the owner the others read"
        ),
        reproduce="make tip-audit",
    ),
    Gate(
        id="walls-refresh",
        kind="make",
        decision=(
            "clear a stale certificate, or type `--record` alone and sign for a wall nobody read"
        ),
        proves=(
            "every wall whose input set moved has been re-read at *this* tree: it computes each "
            "digest, runs only the stale walls' own commands, and records a certificate for the "
            "walls whose command exited 0 -- nothing else"
        ),
        cost=(
            "0 s when nothing is stale (it prints that and stops); otherwise the walls it re-reads "
            "and nothing more, stated before it starts: the last measured seconds per wall from "
            "`scripts/tip_stamps.json`, or the 900 s cap where nobody has measured that wall yet"
        ),
        when=(
            "when `make tip-audit ARGS=--require-tip` reds `STALE`, in place of the recipe the "
            "refusal used to make a lane remember (`make sabotage`, `make parameter-proofs`, "
            "`make scenarios`, `make verify-fast`, then `--record`)"
        ),
        sha="13843e9a7",
        prevents=(
            "`--record` typed alone, which is worse than no check: it stamps a certificate for a "
            "wall that was never re-read at this tree, and the four walls read green in a report "
            "while two of them were quoting an older sha. On 15 Dec the recipe took four "
            "remembered commands plus `--record` and the refusal printed one of them"
        ),
        causes=(
            "a red here is a wall's own verdict, not this tool's: it exits 2 naming the wall and "
            "the last line that wall printed, so a guard that stopped biting looks exactly like a "
            "refresh that could not pay for it",
            "a dirty tree is a refusal before anything runs: a stamp names a commit, so commit "
            "the change that moved the input, refresh, then commit the stamp",
        ),
        fix=(
            "repair the wall the refusal names, then re-run this; the walls that did read are "
            "already recorded, so a second attempt pays only for the ones that failed"
        ),
        reproduce="make walls-refresh",
    ),
    Gate(
        id="parameter-proofs",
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
            "`scripts/parameter_inputs*.py` disagree - the proof was renamed or deleted",
            "exit 2 is the honest absence, never debt: a page prints a number and no input "
            "has moved it, so re-derive the parameter rather than adding a row saying you will",
            "a red saying `the proof left the tree changed` means a fixture did not restore "
            "- that is a lane's edit wearing a test's clothes, and the message carries both "
            "`git status` snapshots",
        ),
        fix=(
            "write the proof in `scripts/parameter_inputs_pages.py` (a page's fixture) or "
            "`scripts/parameter_inputs.py` (a gate's own output), then name it in the row: "
            "`--only NAME` runs one"
        ),
        reproduce="make parameter-proofs",
        exits=(
            (
                "make parameter-proofs",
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
