---
id: TASK-DK0343
title: "Add independent reader regression tests"
owner: "Dhruv Khatod"
branch: ""
base: "a037673067d9e59d0e6c92d7179bcfb02bbc0317"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Add isolated, independently falsifiable reader tests for the reviewed visual and editorial failures without editing another agent's files.

## Non-goals

Do not implement production changes or automate an owner's aesthetic verdict.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Use isolated tests because other agents own the reader and audit seams; distinguish mechanical gates from visual review.
- **Questions asked:** The owner chose isolated regression files and asked us not to edit other agents' files.
- **Beyond the ask:** Falsify checks with independently broken cases and state what aesthetic judgment remains human.
- **Raw material:** Use the actual reader, mixed-day failures, the north star, and existing tests.
- **Method and tools:** Inspect existing seams, add focused tests, and run their real consumer.
- **Independent proof:** Run focused tests and show both failing and valid controls where possible.
- **Rewritten ask:** Add independent regression tests that help other agents fix reader defects without claiming to automate beauty.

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

- **Consumer and outcome:** Implementers need reproducible tests at the reader boundary.
- **Plausible failure:** An adapter test can pass while the browser paints overlapping or unattributed material.
- **Falsifier:** Exercise deliberately broken and valid cases in the real consumer where feasible.

## Plan
1. Inspect existing tests and concurrent ownership.
2. Add isolated regressions for uncovered risks.
3. Run focused checks and record limitations.

## Progress
- 2026-11-11: Owner chose isolated test files to avoid other agents' changes.
- 2026-11-11: Added isolated malformed-geometry evidence tests and a local delegation matrix. Another agent owns the audit implementation and overlap tests.
- 2026-11-11: The first six audit cases now pass. Added order-reversal tests; a valid line after an invalid one still produces a false pass. Added stored-edition continuation truth tests; both pass.
- 2026-11-11: Added three image-markup truth tests. They do not prove browser loading, crop, or a reserved plate.
- 2026-11-11: Added a real-browser audit CLI falsifier suite with a separate development server and synthetic plan. All eight cases pass after the audit owner's clipping fix. Historical mode does not bind an immutable renderer.
- 2026-11-11: Added independent browser index, close, door and image tests plus a comparison provenance checker. The supplied mixed-day plan has two red cases; the historical comparison packet has two red provenance cases.

## Recall
### 2026-11-11T19:54:55+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-11T19:55:59+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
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
| Malformed line boxes and line-order changes cannot produce an audit pass. | `cd frontend && npx vitest run src/lib/layout/readerAuditEvidence.regression.test.ts` | 8 passed after the audit owner's fix. | Does not establish browser extraction or rendering quality. |
| The browser audit detects injected collision, overflow and ancestor clipping; missing fonts or sheets are incomplete. | `CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' node --test frontend/scripts/reader-gap-browser-falsifiers.browser.mjs` | 8 passed on the current tree. | Historical mode does not bind the renderer; fixture is synthetic. |
| The supplied mixed-day index and close do not match actual drawn folios. | `COMPOSITION_REVIEW_PLAN=/tmp/<copied-plan>.json CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' node --test frontend/scripts/reader-edition-truth.browser.mjs` | 6 passed, 2 failed on plan sha256 dc466bcf72cdcce2192c4245d635f6ba476408e2f6bd17d855edd8381dbc5a43. | The copied input was removed; no immutable renderer binding. |
| A comparison provenance checker rejects stale and changed inputs. | `node --test frontend/scripts/comparison-provenance.test.mjs` | 1 passed, including four positive/negative checks. | Hashes alone cannot prove actual capture provenance. |
| A stored continuation remains visible without an invented headline. | `cd frontend && npx vitest run src/lib/reader/storedEdition.truth.regression.test.ts` | 2 passed. | Server markup does not prove browser fit or live reopening. |
| Media markup preserves a real source and uses a placeholder when no safe source exists. | `cd frontend && npx vitest run src/lib/reader/mediaTruth.regression.test.ts` | 3 passed. | Does not prove a browser loaded the image or the crop is good. |
| The frontend type checks on the current tree. | `cd frontend && npm run check` | 0 errors, 0 warnings. | Does not prove runtime or aesthetic behavior. |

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
- The caller-supplied mixed-day plan fails the browser index and close tests. The comparison packet does not bind the current HEAD or reader screenshot hashes.

## Terminal Status
- **Current state:** IN_PROGRESS; mixed-day and comparison provenance regressions are red.
- **Next action:** Coordinate fixes and rerun against an immutable final plan and reader. Extend image crop and immutable renderer evidence.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
