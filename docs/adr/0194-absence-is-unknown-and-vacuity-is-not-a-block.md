# ADR-0194: absence is UNKNOWN, and vacuity is not a block

- **Status:** accepted (corrects ADR-0191's clause order; the gate stays **advisory** until re-measured)
- **Date:** 2026-12-14
- **Deciders:** owner, manager
- **Related:** ADR-0191 (the merge gate), ADR-0192 (evidence by content), S2b
  (`harness-local/agent-workflow/evidence/studies/s2b-specificity/RESULT.md`)

## Context

S2b transplanted today's `make verdict` into the **20 newest merged revisions of `origin/main`** — changes the
project already accepted — and measured what it did:

- **13 of 20 blocked (65 %)**, and **0 of 20 reached `SAFE`**;
- of the 13, **7 are transplant artefacts** (today's `size_budgets.json` applied to trees whose ratchet differed or
  did not exist) and **6 are real false alarms (30 %)**;
- the kill criterion written before the data (**> 5 %**) is triggered on every reading: 65 % raw, 30 % without
  artefacts, 46 % on the 13 rows the gate could judge.

Two of those rows are not artefacts of the method at all — they are the gate's own design, and both are visible in
clause order rather than in a rate:

1. **A change that touches no file the size gate measures can never be `SAFE`.** The vacuity branch runs before the
   missing-evidence branch, so "there was nothing to measure" is reported as a problem.
2. **`NOT SAFE` is returned for evidence that was never recorded** — `0 of N owner test(s) executed` against an
   empty lake. The gate's own docstring promises not to block on absence, and it does.

A third fact is mechanical: **`make` collapses exit 1 and 2 to its own 2**, so any lane piping `make verdict` into
`if` cannot tell "not safe" from "unmeasurable".

## Decision

**We will make the two states the gate could not tell apart into different answers, and we will keep the gate
advisory until it is re-measured.**

1. **Absence is `UNKNOWN`.** No recorded evidence for a module is *unmeasurable*, never *unsafe*: the gate names
   the gap and the remedy, and exits with the unmeasurable code. A block requires evidence that something is wrong.
2. **Vacuity is not a block.** A change the size gate does not measure (or a tree with nothing in scope) is
   reported as *"nothing in scope to check"* and inherits the surrounding verdict — it may not manufacture a block.
3. **`SAFE` must be reachable**, and a test must prove it end to end on a tree with a fed lake — the state S2b
   could not produce.
4. **The advisory status stands** until a re-run of S2b on the fixed gate reports **≤ 5 % real false alarms**; that
   re-run is the promotion criterion, and it is a number, not a judgement.
5. **The exit contract is carried by the script, not by `make`**: any target that wraps the gate prints the tool's
   own code on its last line, as every other tool here does.

## Consequences

### Positive

- A gate that never says `SAFE` stops being a gate and becomes a wall; this restores the three-state contract that
  ADR-0191 claimed.
- The distinction between *no evidence* and *bad evidence* is now the thing the gate is tested on.

### Negative

- `UNKNOWN` becomes common on a fresh branch, and a reviewer must read it as *"not yet measured"* rather than
  *"suspicious"* — that is a documentation and a habit, not a code path.
- The promotion criterion now depends on a study that takes ~25 minutes of machine per run.

### Neutral

- The four clauses and the four exits do not change; only which clause may produce which answer.

## Alternatives considered

- **Promote the gate now and fix the defects later:** rejected — 30 % false alarms on merged history is exactly the
  condition the kill criterion was written to prevent.
- **Keep the gate blocking only on modules with recorded evidence:** rejected as a patch over the same defect; the
  clause order is wrong, not the threshold.
- **Delete the gate:** rejected — its content join (ADR-0192) is the only reason a run eleven commits back counts,
  and the harness has no other merge question.

## Amendment (14 Dec, after the six were opened one by one)

**The "6 real false alarms" were not six of a kind.** Opening each row against its tree's own budget and its own
tests re-classified them:

| kind | rows | what it is |
|---|---|---|
| **true positive** | 2 (`54f265cc` 587→661 vs **that tree's own budget 587**; `7792be88` 153→155 vs 100) | the accepted change was **red by its own numbers** — the ratchet was merged over |
| **absence-as-block** | 3 (`0afe7da5`, `54bad31f`, `7239b49d`) | nothing ran and failed; a naming gap reported as a block — this ADR's defect |
| **drift** | 1 (`5421a5c3`, `ruff format` under the tree's resolved 0.16.10) | toolchain, not the change |

So the residue **after** this ADR's fixes is **2 true positives + 0–1 drift = 10–15 % of 20**, which is *above* the
≤ 5 % the ADR set. That bar was wrong, and the error was mine: it counted "blocked" as "wrong", when two of the
six were the gate being **right**.

**The promotion criterion, restated as a number that can be met:**

1. **≤ 5 % false alarms computed on clean changes only** — true positives reported *beside* the rate, never inside it;
2. **two strata**, because the deterministic clauses and the suite clause exercise different code: **20 artefact-free
   clean rows** (as S2b ran) **plus ≥ 5 rows with a real `verify-fast` run in the lake at that sha** — n ≈ 25–30;
3. the vacuity fix must be tested against **all five shapes** the study found, not one: `.gitignore` + a deleted
   PNG, a workflow YAML, a Dockerfile, **a deletion-only change** (`--diff-filter=ACMR` makes it read vacuous for a
   different reason), and a tracker `.md`;
4. a re-run returning **2/20** has proved the fixes worked — failing that as a regression would repeat the mistake
   this study exists to catch.

Also carried forward as a defect in its own right: a **naming false negative** in `tests_for` on an old tree
(`harness/bin/env.py` read `no test names it` while `harness/tests/test_friction.py:25` imports it).
