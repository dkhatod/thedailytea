---
id: TASK-DK0292
title: "A measured round refuses to fall back silently"
owner: "Dhruv Khatod"
branch: ""
base: "1bd07a91e9b1cef6facda046cb2370fd5d513fba"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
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
- <date>: <what happened, what was decided>

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| <one sentence a reader would recognise> | `<exact command>` or `path/to/artifact.json` -> `<field>` | <the number or the pass count> | <what this does not cover> |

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
