# ADR-0191: the merge gate asks for evidence about this change, not for a suite run

- **Status:** accepted (advisory until one observed run lands; owner reviews the wording)
- **Date:** 2026-12-14
- **Deciders:** owner, manager
- **Related:** ADR-0188 (preserve evidence at the decision boundary), ADR-0189 (the harness is a
  package discovered by data), `make verdict` (`scripts/verdict.py`), `docs/testing-visibility.md` §2b

## Context

`make verify-fast` was the merge prerequisite, and it answered the wrong question. It runs the static
stages and a slice of the suite, so a green means *"the commands I chose to run passed"*, not *"there is
evidence that this change does what it claims"*. Two measurements made the difference concrete:

1. **A green suite blocks 0 of the 19 shipped defects that `make defect-replay` replays** — by
   construction, because all 19 shipped through green trees. The suite's value is real but it is an
   **oracle** (14/19 would have been caught *if run on the fix's module*), not a **merge test**.
2. **On this branch, 0 of 8 owner test files had executed evidence** at the sha being judged, so the
   question "is there evidence for the module you touched" had no instrument at all — only a suite run
   that may or may not have covered it.

A gate that cannot distinguish *"no evidence"* from *"evidence of no problem"* is the same defect as a
vacuous green, one level up.

## Decision

**We will make `make verdict` the merge gate, in four clauses, and demote `verify-fast` to advisory.**

1. **Coverage of the change** — for every module the change touches, at least one of its owner tests
   executed at a qualifying sha (reusing the existing fast-gate partition, not a second one).
2. **No introduced failure** — a red that exists at the base is inherited and named as such; a red that
   does not is introduced and blocks.
3. **Escalation is declared data** — `scripts/escalation_paths.json` names the path prefixes that
   escalate (schema, auth, concurrency, composition core, lake). A path list, never a heuristic.
4. **Missing evidence is named, one line per module**, with the one command that fixes it
   (`make test-visible PATH=<module>`).

Exits: **0** safe · **1** introduced failure or missing evidence with a base run to compare · **2**
unmeasurable (no run at the sha) · **3** usage. Advisory means *it does not block the merge yet*; it does
**not** mean it stops running.

**Both catch-rate columns must be printed together, labelled.** On the 19 replayed defects: **blocking
8/19** (the gate's own test — would the merge have stopped?) and **oracle 14/19** (the suite's value —
would the defect have been caught if the fix's module had run?). A merge decision is governed by the
first; whether the suite is worth running is governed by the second. Printing one without the other is
how a number becomes marketing.

Honest hard part, stated because it is the price: on our own branch **0 of 8 owner test files** had
executed evidence at seed, so the gate blocks **us** until one observed run lands.

## Consequences

### Positive

- The merge question becomes answerable from artefacts, at the sha, without re-running 10 GB of suite.
- An inherited red stops being the reason a lane cannot merge, and an introduced one stops hiding in it.
- The gate states what it cannot see (`UNKNOWN`, exit 2) instead of passing quietly.

### Negative

- Two numbers to explain, and the smaller one (8/19) is the one that governs — a reviewer will ask why
  the suite's 14/19 does not decide the merge, and the answer is one paragraph, not one line.
- The gate depends on the lake holding a run at the judged sha; a lane that never observed anything gets
  a block with a remedy instead of a pass. That is the intended cost, and it is real overhead.

### Neutral

- `verify-fast` keeps running in CI and nightly; "advisory" is about blocking, not about running.
- The escalation list needs an owner: a renamed directory silently stops escalating, so a test asserts
  every declared prefix still resolves.

## Alternatives considered

- **Keep `verify-fast` as the gate and add a coverage report beside it:** rejected — it preserves the
  question that measured 0/19 blocking power, and adds a second thing to read.
- **A new `evidence_gate.py` beside `verdict.py`:** rejected — two owners of "should I merge" is the
  duplication this repository keeps paying for; `verdict` already had the lake read, the differential and
  the three exit states.
- **Blocking from day one:** rejected as dishonest for this branch only because *we* have no observed
  run yet; the gate would block its own introduction for a reason that is about our habits, not the
  change. Advisory-until-fed is the honest interim, and the four-clause contract is unchanged when the
  switch flips.
