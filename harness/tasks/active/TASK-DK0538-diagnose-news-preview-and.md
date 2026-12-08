---
id: TASK-DK0538
title: "Diagnose news preview and article coverage"
owner: "Dhruv Khatod"
branch: ""
base: "fc797cc58a77c8cb200ace0a10f50d472166ac9f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-03"
updated: "2026-12-03"
---

## Goal

Explain why the local demo edition prints one News article despite many previews, and identify a tested path to improve article coverage.

## Non-goals

Do not change article content, page limits, or production behavior without owner alignment.

## Definition
- **Assumptions and readings:** Diagnose the screenshot edition at the local app. Full News articles take priority within the page budget; previews can fill remaining air or provide a deliberate break.
- **Questions asked:** The owner confirmed the local URL, wants more full stories, permits previews in remaining air, clarified the two-page article cap and concern about an over-aggressive cut fallback, and prefers recent articles with older ones only when needed. The owner asked for diagnosis before deciding freshness policy, then asked that the three baseline failures also be fixed, noting they may be stale.
- **Beyond the ask:** Distinguish missing source bodies, selection policy, layout fit, and cut failures using the actual edition and structured reasons.
- **Raw material:** The screenshot, local account and edition data, current composition documents, code, and measured reader output.
- **Method and tools:** Trace the real edition through the browser, persisted decisions, selection, and layout. Compare potential remedies before any implementation.
- **Independent proof:** A reproducible real-edition trace and a falsifier for any proposed behavioral change.
- **Rewritten ask:** Explain the missing News articles and establish the smallest extensible, evidence-backed path to more complete article coverage under the existing two-page cut rule.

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
- 2026-12-03: Reproduced edition 26 in the authenticated local reader. The frozen plan contains one feature, 58 News desk items, and a 30-minute News allocation. Two News items have recent publication dates; the rest are older than seven days. Current selector excludes older items and treats recent carry-over history as ineligible. The history query counts preview rows as features: 41 News items appear in prior rows, of which 39 never appeared as editorial features. Confirm exact fallback and policy before implementation.
- 2026-12-03: No production code changed. Captured failure 96f3944b-be50-47b4-b2d7-ec4ae783e445.
- 2026-12-03: Edition 26 explicitly records editor.repeat_history: 54 history items in a pool of 78. The two recent News stories appeared in prior editions. A disposable-Postgres regression test failed because a preview row entered feature history; marked strict xfail pending a fix.
- 2026-12-03: A controlled composition printed an earlier section ending and a later paragraph ending on the same two pages. This is synthetic evidence, not proof a real article was incorrectly cut.
- 2026-12-03: The focused run passed 9 tests with one expected failure. The full two-file run had three failures; the untouched HEAD test file reproduced the same three failures.
- 2026-12-03: The owner asked to fix those failures too. One assertion had a stale hard-coded desk list; two exposed an insufficient settle-loop bound. The original second-desk consumers pass after counting possible moves across all cut bodies. The history query now intersects curated edition rows with editorial features and retains the legacy fallback. A Postgres-backed test proves the editor can select a previously previewed article. Draft ADRs record both decisions.

## Recall
### 2026-12-03T15:13:45+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-12-03T15:31:40+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/tests/test_curated_page_plans_repo.py`: database-backed preview-history regression and real editor consumer.
- `backend/tests/test_curated_edition_shape.py`: synthetic two-page ending comparison.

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
- The owner deferred the full verification gate for visual review. A feature selected by the editor may be demoted later; actual frame-specific exposure remains a separate contract.

## Terminal Status
- **Current state:** History and settle fixes implemented; focused tests pass. Awaiting owner visual review; the full gate is deferred.
- **Next action:** Recompose a new edition for visual review; after review, run the full gate and evaluate freshness and cut policy.
- **PR:**
- **Merge commit:**

## Verification

- `uv run pytest backend/tests/test_curated_page_plans_repo.py backend/tests/test_curated_edition_shape.py backend/tests/test_curated_fill_ladder.py -q`: 26 passed against a disposable local Postgres; the later editor-consumer assertion also passed independently.
- `uv run ruff check` and `uv run ruff format --check` on the five touched Python files: passed.
- `make verify-fast`: stopped at the owner’s request before completion; not a passing gate.

