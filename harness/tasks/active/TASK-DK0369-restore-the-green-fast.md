---
id: TASK-DK0369
title: "Restore the green fast gate after the intent removal"
owner: "Dhruv Khatod"
branch: ""
base: "6f9ff91c8be1fa90f170816bc84d1e30bb3f044e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-15"
updated: "2026-11-15"
---

## Goal

`make verify-fast` passes on a clean tree at HEAD plus this change: the two pyrefly errors and the dead-name failure are fixed at their cause.

## Non-goals

No behaviour change. No new suppressions or ignore entries.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The three reds predate DK0367 (manager reproduced: pyrefly 2 errors, `face_metrics.width_of` dead since the intent removal). Routine hygiene: one cause each.
- **Questions asked:** none needed - one reasonable approach
- **Beyond the ask:** Ask why each became red: a name made dead by a removal points at more dead code nearby.
- **Raw material:** The gate output; `backend/app/composition/face_metrics.py:64`, `backend/app/repositories/pins.py:40`, `scripts/mutation_check.py:115`.
- **Method and tools:** One fresh DeepSeek delegate; delete or type-correct, no suppression.
- **Independent proof:** `make verify-fast` green; the dead-names test passes without an allow-list change.
- **Rewritten ask:** Make the fast gate green by fixing each pre-existing red at its cause.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan
1.
2.
3.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-15T16:35:45+00:00 composition: RULE-006, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/repositories/pins.py` (uses `repositories.base.rowcount`), `scripts/mutation_check.py` (latent UnboundLocalError removed), `backend/app/composition/face_metrics.py` deleted.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The fast gate is green with the three reds fixed at their cause. | `make verify-fast` (manager, whole tree incl. other lanes) | exit 0; pyrefly 0 errors; backend+harness fast tests pass; svelte-check 0/0 | The pin compare-and-swap has no test since DK0365 deleted `test_compose_pin_db.py`; the change keeps its semantics but nothing asserts it. |
| `face_metrics.py` was dead, not orphaned by a removal. | delegate: zero importers at HEAD and at `b0153ac1^` | module deleted | Argued from importers, not an execution trace. |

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
None.

## Terminal Status
- **Current state:** Gate green; ready for review.
- **Next action:** Commit. Follow-up: a test for the pin CAS, or remove the pin with the legacy composer at step 9.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
