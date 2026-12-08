---
id: TASK-DK0534
title: "Generate a populated first edition during onboarding"
owner: "Dhruv Khatod"
branch: "lane/integration"
base: "1729fa51fab4bc4b418a6e964dcded121c127964"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "backend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

A new reader selects sources and opens a populated first newspaper after onboarding.

## Non-goals

Do not redesign the composition engine or change unrelated source settings.

## Definition
- **Assumptions and readings:** A successful job alone is insufficient; the reader must receive source content.
- **Questions asked:** The owner confirmed the end goal, permitted one agent, and chose the curated engine for onboarding.
- **Beyond the ask:** Preserve accurate failures and avoid a false empty success.
- **Raw material:** Onboarding route, worker logs, source and job records, and real reader output.
- **Method and tools:** Trace the consumer path, reproduce failures, and use focused tests.
- **Independent proof:** Exercise onboarding through the reader and check populated content and failures.
- **Rewritten ask:** Make onboarding produce a readable newspaper with fetched source items, and verify it end to end.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** A new reader opens an edition with source content.
- **Plausible failure:** A compose job succeeds while ingestion returns no items.
- **Falsifier:** A fresh onboarding run must show fetched articles in the reader.

## Plan
1. Trace the first-edition and source-refresh path.
2. Fix the evidenced failure with a regression test.
3. Verify a populated edition through the reader.

## Progress
- 2026-12-02: A fresh signup fetched 78 items and opened a ten-page curated edition. That run used the earlier 180-second refresh deadline.
- 2026-12-02: The fast first-edition path uses a 30-second ceiling and a ten-second grace after the first source returns items. A fresh signup produced one item and four pages in 41 seconds from job creation. Normal refreshes keep the 20-second deadline.
- 2026-12-02: The affected rundown-only account also composed and opened a four-page edition after the plan-set fix.

## Recall
### 2026-12-02T20:46:15+00:00 onboarding: INBOX
### 2026-12-02T20:49:07+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/images/first-edition-demo.png`: earlier rich reader session with the 180-second budget.
- `docs/images/first-edition-fast-demo.png`: current fast reader session.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| A fresh signup opens a populated curated paper. | Browser signup, source database count, and `docs/images/first-edition-demo.png` | 78 items and a ten-page edition | External publishers may be unavailable. |
| The affected worker and composition paths pass focused regression tests. | `uv run pytest -q backend/tests/test_onboarding_db.py backend/tests/test_onboarding_first_db.py backend/tests/test_worker_payload.py backend/tests/test_first_edition_worker.py backend/tests/test_worker_observability.py backend/tests/test_curated_one_judge.py -p no:randomly` | 35 passed before the fast-refresh change | The full repository suite. |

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
- The earlier full-suite inventory reported 41 failures; they remain to be triaged.
- The current fast first edition may contain only one source while slower source runs are cancelled.
- An empty or unavailable source set cannot be guaranteed to contain data. No offline fallback was added.

## Terminal Status
- **Current state:** IN_PROGRESS. Fresh onboarding succeeded in the browser, but the repository-wide gate and visual PR remain open.
- **Next action:** Run the review gate and publish a demo PR.
- **PR:** Pending.
- **Merge commit:** Not merged.

## Verification

``` bash
make verify-fast
```
