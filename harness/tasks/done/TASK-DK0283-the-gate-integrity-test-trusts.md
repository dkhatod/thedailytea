---
id: TASK-DK0283
title: "The gate-integrity test trusts artifacts it does not bind"
owner: "Dhruv Khatod"
branch: ""
base: "228aec1e0d7a526b3c6ba46a2bde53dca77c09ec"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "testing"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A test that reads measured artifacts refuses to run on a snapshot it cannot bind to the plan and the surface it was
taken under — it fails, or skips with a stated reason, instead of turning red when another process is mid-rebuild.

## Non-goals

- Making the test pass by loosening its assertion. The invariant it checks is right; only its input discipline is wrong.
- Rebuilding artifacts.

## Definition

**Reading.** `test_composition_gate_integrity.py::test_the_measured_long_read_mark_and_its_section_are_one_unit` reads
measured heights out of `harness-local/slice/out/long-read/dom-1440.json` and fails with *"the mark is not the last thing
on its page"* whenever the shared artifacts are mid-round. Proved not to be the change under test: it fails on clean
pre-fix `HEAD` with a copy of the current artifacts, and passes with `harness-local/` absent.

This is the **third** instance of one class in this round: a test whose evidence can change under it (`TASK-DK0270` P2 was
the first, the artifact-derived disposition test the second). The manifest already carries the binding —
`plan_sha256`, `dom_plan_sha256`, `surface_sha256`, `dom_surface_sha256`, `status` — and the test does not read it.

**Assumptions.** (1) A DOM snapshot without a `current` record bound to the plan is not evidence. (2) Skipping loudly is
honest; passing silently is not; failing on a mid-round artifact is noise that trains people to ignore reds.

**Ambition.** Goal beyond the goal: no test can be red for a reason that is not the code — the same rule as "a red you
did not cause", enforced by the test instead of by a human reading the report.

**Rewritten ask.** Before using a measured artifact, read the manifest record and require `status == "current"` with
`plan_sha256 == dom_plan_sha256` and `surface_sha256 == dom_surface_sha256`; otherwise `pytest.skip` with the mismatch
named. Keep the invariant.

**Falsifier.** With a deliberately stale copy of the artifacts (plan edited, DOM untouched), the test **skips** naming the
digest mismatch; with a `current` copy it runs and asserts; and it never reports "passed" without having asserted.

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

1. Write the binder: one helper that returns the bound DOM record or skips with the mismatch.
2. Point the test at it; keep every assertion.
3. Prove the three states: current → asserts, stale → skips, absent → skips.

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

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
