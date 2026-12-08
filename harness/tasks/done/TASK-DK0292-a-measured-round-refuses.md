---
id: TASK-DK0292
title: "A measured round refuses to fall back silently"
owner: "Dhruv Khatod"
branch: ""
base: "1bd07a91e9b1cef6facda046cb2370fd5d513fba"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "tooling"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A `--measured` build that cannot bind its DOM to the plan, the surface and the revision it was measured with
**refuses**, naming the mismatch. No run silently reports estimate-pass numbers as measured ones.

## Non-goals

- Deciding when a DOM is worth re-probing. That is a human call.
- Changing the estimate pass; it is the honest fallback when a measured one was never requested.

## Definition

**Reading.** Found by the agent that traced the air, at `1bd07a9`: `build.measured_from_dom` binds **zero** blocks from
the DOM on disk — the DOM names plan `f46ee5b8` and the code has moved — so the build **silently falls back to the estimate
pass** (`heights = {}`). Every table produced from that run is estimate-pass data wearing a measured label, and the manager
has quoted page counts from such runs twice today.

This is the same class as the four vacuous checks before it: **a fallback that cannot fail is not a fallback.** The binder
already refuses (`_artifacts.py` skips by name); the *build* is what stays quiet.

**Assumptions.** (1) `--measured` is a promise about the numbers, not a mode. (2) A stale DOM is normal and expected between
code changes — the answer is a re-probe, not a silent estimate. (3) The refusal must be cheap to satisfy: name the plan
digest the DOM carries, the one the build would produce, and the command to re-probe.

**Ambition.** Goal beyond the goal: no report can claim a measured number the tooling did not measure — the rule the
evidence skill keeps re-teaching, enforced by an exit code.

**Rewritten ask.** Make `--measured` require a bound DOM: if any snapshot's DOM does not match the plan it would be built
for, exit non-zero and say which snapshot, which digests, and what to run. Keep the estimate pass available and clearly
labelled when `--measured` is absent.

**Falsifiers.**

1. `--measured` with the current stale DOM **exits non-zero**, naming the snapshot and both digests.
2. `--measured` after a re-probe **succeeds** and reports the heights it bound (a count, not a claim).
3. Without `--measured`, the build still works and every number it prints is labelled estimate.
4. The exit happens **before** anything is written to `out/`.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan

1. Reproduce the silent fallback at the current revision.
2. Refuse before writing; name snapshot, digests and the re-probe command.
3. Assert the four falsifiers, including the good path after a re-probe.

## Progress
- 2026-11-11: reproduced at `1bd07a9` (`build.py --measured long-read` bound 0 heights, planned from
  estimates, exit 0). `measured_refusals()` added to `scripts/slice/build.py`; the round now checks
  every snapshot **before** the first write and returns `MEASURED_REFUSED = 2`. Heights are read once
  and reused. `pass_label()` states the pass and, when measured, how many heights were bound.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

Branch `feat/composition-overhaul`, `7020e43`. Files: `scripts/slice/build.py`,
`backend/tests/test_slice_measured_round.py`.

**Falsifier 1 — proved.** `python scripts/slice/build.py --measured long-read` → exit **2**, and:

```
long-read a4: --measured cannot bind dom-1440.json — plan: the DOM names no plan that still hashes
to its digest. The DOM drew plan fba29257f535 on surface 01d7c4156e13; plan-a4.json stands at
f46ee5b8b47d. Re-probe:
    node scripts/slice/probe-dom.mjs "http://127.0.0.1:9411/scripts/slice/surface/index.html?plans=/harness-local/slice/out/long-read" 1440 harness-local/slice/out/long-read/dom-1440.json 0
```
(same for phone, `c585b1ffcdf1` vs `b5ab97c1907a`, width 390, mobile 1)

**Falsifier 2 — partly proved.** `test_a_round_that_can_bind_every_shape_does_not_refuse`: a round
whose heights bind does not refuse, and `pass_label` reports `2 a4, 1 phone` — a count. The
end-to-end good path (re-probe → `--measured` succeeds) is **not proved here**: it writes
`harness-local/slice/out/`, which the data agent owns this session. It is one command away for
whoever owns that directory, and this task's refusal is what makes skipping it visible.

**Falsifier 3 — proved.** `test_the_estimate_pass_still_runs_and_says_what_it_is`: without
`--measured` the build plans and writes, and the first line is `probe: estimate pass (no
--measured): every height is the paginator's estimate`.

**Falsifier 4 — proved.** `test_a_refused_round_writes_nothing`: `main(["--measured", …])` returns 2
and every file in `out/probe` keeps its `st_mtime_ns` and its name; the refusal line says
`refused before writing`. The check is a pre-flight over the whole round, so a multi-snapshot
`--measured` run cannot write the first snapshot and refuse the second.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| `--measured` refuses a DOM it cannot bind | `build.py --measured long-read` | exit 2, both digests, re-probe command | the real re-probe + measured round (data agent owns `out/`) |
| a refused round writes nothing | `test_a_refused_round_writes_nothing` | mtimes and names unchanged | other snapshots in the same round (the pre-flight loop covers them; no test writes two) |
| a measured pass reports a count | `test_a_round_that_can_bind_every_shape_does_not_refuse` | `2 a4, 1 phone` | that a real 45/48 count binds after a re-probe |
| the estimate pass is labelled | `test_the_estimate_pass_still_runs_and_says_what_it_is` | line begins `estimate pass` | nothing beyond that label |
| gates | `pytest -k "slice or composition"` at `7020e43` in a clean worktree | 800 passed, 9 skipped | the shared tree's 22 failures are the loop's uncommitted `contract.py`/`vocabulary_growth.py` (same tests pass at `1bd07a9` clean) |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
