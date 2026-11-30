---
id: TASK-DK0486
title: "Restore a trusted full browser gate and a responsive Reader camera"
owner: "Dhruv Khatod"
branch: ""
base: "8261d4f0e0f18e814974b7972ad5d256f9605073"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-28"
updated: "2026-11-28"
---

## Goal

<One or two sentences. What does "done" mean? Be precise enough that the
final claim can be verified against it.>

## Non-goals

<What this task deliberately does NOT touch.>

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The 71 failing Playwright titles on 8261d4f0 are a mix of a real regression and stale or mis-scoped assertions, not only an environment issue. The E2EBaseline diagnosis (`harness-local/agent-workflow/evidence/e2e-baseline/DESIGN.md`) supports this reading: 27 IDs are a real regression, 20 are stale, 3 are environment.
- **Questions asked:** The owner set the policy of one canonical full gate per merge batch, with tests chosen by risk. Under that policy the manager approved the product fix, the scoped test updates, the gate environment recipe, and a measured choice of worker count.
- **Beyond the ask:** Make the full gate a real signal: green on tip, red only for real regressions, and fast enough to run per batch. Fix the Reader camera lag that readers have had since 1d5defaa.
- **Raw material:** `failure-details.json`, the raw Playwright logs, `Reader.svelte:117-152`, `ReaderPrint.svelte`, and the parent commit e9bf68e9 as the clean control.
- **Method and tools:** Write a red regression test first, then the fix. Narrow each locator without weakening its assertion. Measure under heavy.sh and memguard: one full run at 1 worker, then two runs at 4 workers.
- **Independent proof:** The full Playwright suite is green on lane/e2e-fix. The regression test is red on tip and green after the fix. Two runs at 4 workers give identical results.
- **Rewritten ask:** Fix the ResizeObserver viewport churn in the Reader, scope the 20 stale assertions to the visible surface, document the gate environment, and measure the worker count, so `make verify-full` can be trusted for the merge batch.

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
- 2026-11-28: E2EFix (lane/e2e-fix 7ab1a81a). Reader viewport fix a0e39d7b: the regression test is red on tip (49 timer re-arms in 800 ms idle) and green after. The `visibleEdition` helper routes 20 cases, with a falsifier for zero or two visible layers. The page-calibration rail is a legacy rail (fixture schema 3, no contract), so the 13 px rule (c400b858) does not govern it; superseded by 3b8d072b and feeae4c3. The full suite went from 71 red to 5 red (505 pass / 5 fail / 5 skip), identical at 1 worker (611 s) and 4 workers (204 s, 225 s). Evidence: harness-local/agent-workflow/evidence/e2e-fix/.
- 2026-11-28: The remaining 5 went to lane E2EGreen (hy4 49644fbe): 2 magazine-motion centring failures (possible second regression), 1 curated-parity U+FFFD, and 2 macOS line-box tests that are CI-ignored (pinned Linux container prototype).
- 2026-11-28: E2EGreen (49644fbe), lane/e2e-fix b62a4bf1. (1) Port isolation 3f1fce24 + sweep e4d917eb: every port comes from the lane env (tests/ports.ts). Two lanes ran at once on separate servers, and a clash fails loudly; 99/99 formerly setup-failed tests pass. (2) Motion centring was a real regression from 1d5defaa (the stage measured the full screen and ignored barHeight). Fix b0efedb8 with a red-first bar-height test (56 px off before, <1 after); 3/3 pass. (3) Curated parity: the rig now measures through the product's fallback chain and line breaker (b62a4bf1, superseding the glyph filter ca5af160); only U+FFFD copy is excluded (30 paragraphs, counted); 5 passed. (4) The Linux container was disproved as a line-box fix (identical failures). The 2 line-box tests are a real reader-visible overprint in compact briefs: the composer charges 1 headline line + 1 source row + 4 px gaps, while the renderer draws 2 + a 2-line pointer + 10 px. It is deferred to its own task after BodyCut (shared measure code); evidence/e2e-green/FIX-PROPOSAL.md. Test policy (owner): only the modified specs were run; the full gate is the manager's, once, before the PR.

## Recall
### 2026-11-28T20:06:16+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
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
- 2 compact-brief line-box tests stay red until the composer-charge fix (post-BodyCut task). The full gate cannot be green before that, unless they are classified as known-red with that task id.

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
