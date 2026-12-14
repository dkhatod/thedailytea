# ADR-0192: evidence qualifies by content, not by the sha it was measured at

- **Status:** proposed (owner reviews; the gate keeps its current sha rule until this lands)
- **Date:** 2026-12-14
- **Deciders:** owner, manager
- **Related:** ADR-0191 (the merge gate asks for evidence about this change), `scripts/verdict_sources.py`,
  `verify_tally.qualifying_shas`

## Context

`verdict` joins lake evidence to the tree by **sha**: a run measured at `R` counts for a change at `S` only
if every commit between `R` and `S` touched nothing this change touches. That rule was right when a
branch was quiet. Measured tonight on this branch:

- HEAD moved **six times in fifty minutes** (`f6256a15` → `cfb96f96` → `8d0cea36` → `41f3e115` →
  `15b44c66` → `2d26dd42`);
- the branch changes **613 files** against `origin/main`, so "commits outside the changed paths" matches
  almost nothing — every later commit moves the base;
- a full observed run that took **904 s** ended **after** the sha it launched on was superseded, and its
  4 258 passed rows could not qualify for the tip.

So a lane that obeys the gate — run the tests, feed the lake — still gets `UNKNOWN: no verify-fast run in
the lake at <sha>` minutes later. The gate is honest and unusable in any actively developed branch, and
"run it when the checkout is quiet" is not a policy a busy branch can follow.

## Decision

**We will qualify evidence by the content it measured, not by the commit it was measured at.**

For each module the change touches, record the **blob id** (`git rev-parse <sha>:<path>`) of the files the
run exercised. A run's evidence applies to a change when, for every module in the change, **the blobs at
the run's sha equal the blobs at the change's sha**. The sha becomes a *locator* for finding runs; the blob
is the *identity* of what was measured.

What does not change: the four clauses of ADR-0191, the four exits, the differential against the base, the
escalation path list, and the requirement that the test itself executed. Only the join key changes.

Falsifier, written before the build: on a branch with ≥10 commits after a full run, the gate must name
that run's evidence for every module whose blob is unchanged, and must **still** refuse a module whose
blob changed. Both directions run on the same lake.

## Consequences

### Positive

- The gate becomes usable in a branch that commits while it measures — the normal case, not the exception.
- A reformat, a doc edit or a change in another module no longer invalidates a 15-minute run.
- `mttc` benefits for the same reason: an episode closes against the content that caused it.

### Negative

- The lake grows a column and every existing row needs its blob set written (a backfill, or an honest
  `unknown` for rows that predate it).
- Two files with equal blobs but different build context (an env, a fixture edited *outside* the changed
  set) are treated as equal — the measure is the file, not the world. Named, not solved: a fixture change
  is itself a change, so it must appear in the changed set or the evidence is wrong.
- A merge that reorders imports without changing content counts as unchanged — which is correct for
  *evidence*, and a reviewer may still want the diff.

### Neutral

- The sha rule stays as a fast path: identical sha is still the cheapest positive answer.

## Alternatives considered

- **Forgive more shas** (widen `qualifying_shas`): rejected — it trades honesty for convenience and cannot
  say *which* modules a later commit invalidated.
- **Require a quiet checkout:** rejected — unenforceable, and it makes the gate's correctness depend on the
  branch's tempo.
- **Cache results per test-nodeid and reuse blindly:** rejected — that is the false-green class this whole
  system exists to prevent.
