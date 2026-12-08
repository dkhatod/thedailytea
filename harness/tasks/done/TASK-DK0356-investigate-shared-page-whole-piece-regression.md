---
id: TASK-DK0356
title: "Investigate shared-page whole-piece regression"
owner: "Dhruv Khatod"
branch: ""
base: "8eb7e9aeb35aa2c4b2b808302d0d0e1560e0935e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-12"
updated: "2026-11-12"
---

## Goal

Investigate whether short pieces are split unnecessarily on mixed-day shared pages. Record reproducible counterexamples and decide which behavior deserves a regression before implementing a fix.

## Non-goals

Do not change production behavior, archive or geometry contracts, or other writers' tests. Do not treat one fixture's preferred split policy as a universal invariant without review.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner approved a substantive shared-page slice but not a universal whole-story pagination rule. A delegate's red test is a hypothesis, not an established product invariant.
- **Questions asked:** The owner approved parallel investigation and evidence-backed shared pages. The page role and editorial break rules remain open.
- **Beyond the ask:** Preserve attribution, complete content, honest structured reasons, and accurate page-numbered records as well as avoiding needless fragments.
- **Raw material:** The committed mixed-day fixture, intent pagination and opening code, page contract, delegate probes, and the untracked proposed regression.
- **Method and tools:** Inspect callers and tests, reproduce the focused control, check counterexamples, and document candidate fixes and seam requirements without editing production code.
- **Independent proof:** A valid continuation, an item that fits whole, a deliberately allowed editorial break, and mutations that corrupt identity or record numbering distinguish the claimed behavior from unrelated errors.
- **Rewritten ask:** Determine the smallest defensible shared-page rule for real mixed-day material and supply reproducible evidence before implementing it.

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

- **Consumer and outcome:** The composer and ultimately the reader need complete, correctly attributed material with intentional page breaks.
- **Plausible failure:** A greedy merge can leave an empty attributed page, stale page-numbered records, or false failures on valid editorial splits.
- **Falsifier:** Verify ranges and identity independently, mutate record numbering, and test a legitimate continuation and editorial exception alongside the mixed-day case.

## Plan
1. Record the delegate's proposed red test and reproduce its premise in isolation.
2. Test the proposed rule against editorial and geometry counterexamples; inspect records and callers.
3. Report the supported mechanism and ADR requirements; keep implementation separate until aligned.

## Progress
- 2026-11-12: A delegate produced `backend/tests/test_composition_shared_piece_dk0355.py` and reports one expected failure and three passes. The delegate did not create a harness task before writing; this task records and owns the untracked test retroactively. Its universal assertion is not yet an approved contract. No product fix has been written by this task.
- 2026-11-12: The manager independently ran `PYTHONPATH=backend PYTHONSAFEPATH=1 uv run pytest backend/tests/test_composition_shared_piece_dk0355.py -q --tb=line`: 1 failed, 3 passed. The failure states `item-01` spans pages 3 and 4 although it fits alone. This demonstrates the asserted behavior differs from current output; it does not establish that the universal no-split policy is correct.
- 2026-11-12: An adversarial delegate review found the one-item premise uses different page geometry, misses some comparable split cases, and does not prove completeness or fit. The universal prohibition also excludes legitimate editorial and lower-capacity page breaks. Preserved the unchanged test at `harness-local/agent-workflow/evidence/shared-page/test_composition_shared_piece_dk0355.proposed.py` (sha256 `020b6463743a58097f203d9ee7db46606b33b3efc75a22b02bdb7c19527af5d5`) and removed it from suite collection. Its path-dependent fixture setup requires restoring it to `backend/tests/` before reproduction. See `harness-local/agent-workflow/assertion-review-dk0356.md` for the proposed narrower controls, not yet accepted. The previous red was a hypothesis, not a product contract.
- 2026-11-12: The delegate's new regression-design continuation failed before work with DeepSeek 402 (capture `74e1e394-313c-4bdb-9386-db6415d8d96c`). Wait for the owner to reload balance before resuming; the task remains in progress.

## Recall
### 2026-11-12T16:44:30+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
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
Abandoned 2026-11-15: expired composition direction; any code it left goes at plan step 9 (owner approved archiving; manager call on the reviewed-but-unmerged files).
