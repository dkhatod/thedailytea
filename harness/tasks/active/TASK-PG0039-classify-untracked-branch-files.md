---
id: TASK-PG0039
title: "Classify untracked branch files"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "f12fca7a5609be06c5c98ee2f3da235e05816fe2"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Classify the untracked branch files, preserve needed work and make the pushed branch self-contained.

## Non-goals

Do not discard ambiguous personal work or alter product behavior unnecessarily.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner wants untracked work reconciled before pushing; keep uncertain work instead of deleting it.
- **Questions asked:** None needed for evidence-based classification; ask before discarding ambiguous work.
- **Beyond the ask:** Verify that a checkout of the tracked branch can build without accidentally relying on local files.
- **Raw material:** Git status, each untracked file, actual callers, task records and the current test results.
- **Method and tools:** Group files by purpose, trace dependencies, commit needed files and test a clean checkout.
- **Independent proof:** A checkout containing only tracked files passes the relevant frontend checks.
- **Rewritten ask:** Reconcile the untracked files and demonstrate the branch is self-contained before pushing.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Classify all untracked files; classes at risk: silent omission and stale record.
2. Preserve required assets and remove obsolete cutover remnants only when evidence establishes they are obsolete.
3. Verify a tracked-only checkout and commit the result.

## Progress
- Preserved 16 task records, the owner-supplied night mockup and the opt-in real-backend appearance check.
- Removed unused legacy-only preference helpers and a superseded identity endpoint; the account appearance response carries identity.
- Kept the one-off night capture helper and images in local scratch, outside the default browser suite.

## Recall
### 2026-11-11T18:14:39+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/mockups/homepage/night-mode.html`
- `frontend/tests/account-appearance-real.e2e.ts`
- `frontend/playwright.appearance.config.ts`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| A tracked-only frontend export installs, type-checks and exercises account appearance | `git archive HEAD` followed by `npm ci --ignore-scripts`, `npm run check`, and `npx playwright test --config playwright.appearance.config.ts tests/account-appearance-fake.e2e.ts --workers=1 --reporter=dot` from the exported frontend | 0 type errors or warnings; one browser test passed | Does not exercise a real backend account or run the complete gate. |
| Only this task record remained untracked before its commit | `git status --short` | Listed this task record alone | Does not include ignored local scratch files. |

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
- Full review gate not rerun after cleanup; a real-backend account test still needs disposable credentials.

## Terminal Status
- **Current state:** Untracked work classified and tracked-only frontend checks passed.
- **Next action:** Run the full review gate and the opt-in real-backend test when disposable credentials are available.
- **PR:** none
- **Merge commit:** none

## Verification

Tracked-only export at commit `e1767c8`: `npm ci --ignore-scripts`, `npm run check`, and the isolated fake-account appearance browser test passed. Full gate not rerun.
