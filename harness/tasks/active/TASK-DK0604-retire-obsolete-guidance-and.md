---
id: TASK-DK0604
title: "Retire obsolete guidance and protect the contributor path"
owner: "Dhruv Khatod"
branch: ""
base: "f6287bcb8e00d43f1a6bb040dcfcf939faa7c205"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-12"
updated: "2026-12-12"
---

## Goal
A contributor reaches current product decisions without mistaking an old design for instructions.

## Non-goals
No PostgreSQL design, migrations, runtime edits, visual studies, gate or full suite.

## Definition
- **Assumptions and readings:** Git preserves removed designs. Preserve decisions and live dependencies.
- **Questions asked:** The owner chose aggressive cleanup and assigned future conceptual database design elsewhere.
- **Beyond the ask:** Test a cold entry through search, not just the index.
- **Raw material:** ADR headers, migrations, route handlers, tracked references and current product direction.
- **Method and tools:** Audit direct and inbound references. Remove superseded designs and annotate dated records.
- **Independent proof:** A fresh reader must distinguish executable contracts from dated decisions.
- **Rewritten ask:** Remove conflicting sources of instruction and make drift easy to detect.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** A fresh contributor can identify the right contract from README or a search hit.
- **Plausible failure:** A retired file still governs decisions, or a test reads a table we deleted.
- **Falsifier:** Compare deleted basenames against tracked consumers; exercise the page contract parser and mockup inventory.

## Plan
1. Inspect incoming references, including consumers outside docs.
2. Remove duplicate plans, preserve live contracts, and distinguish old decisions from shipped behavior.
3. Check internal links, exercise the task template and send a fresh reader through a scenario.

## Progress
- 2026-12-12: Three independent audits covered old designs, settings studies and ADR drift. Retained short pointers where production comments still cite old paths. Corrected the obsolete device-only weather promise against the account model.

## Recall
### 2026-12-12T22:27:48+00:00 frontend: RULE-010, RULE-009, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Product architecture, ADR implementation notices, the harness guide and task template. Recovery point: f6287bcb.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Legacy removal preserves the parsed constants and the mockup inventory. | Focused tests below | 2 passed | Visual quality and other fixtures |
| Both task template sources still produce evidence prompts. | Focused tests below | 2 passed | Full workflow |
| Retired paths do not strand tracked callers. | Search deleted basenames with git grep outside task history; scan inline local Markdown links and heading targets. | 20 deleted paths, 0 remaining basename references; 295 links across 303 files, 0 unresolved | Dynamic references, external URLs and HTML |
| Five ADR notices preserve the original decisions. | Strip only the new notice and compare with f6287bcb. | 5 identical bodies | Other ADRs were not exhaustively reviewed |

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
- **Current state:** Cold review from README and search distinguished Essential from `always_feature`, paper time from account timezone, and pinned clips from retrospective intent. Focused checks only. No verification gate or full suite by owner request.
- **Next action:** Review the local docs branch separately from the PostgreSQL design.
- **PR:**
- **Merge commit:**

## Verification

``` bash
uv run pytest -q harness/tests/test_task_ids.py::test_new_task_prompts_proportional_evidence_before_plan backend/tests/test_page_contract.py::test_the_doc_constants_match_the_code backend/tests/test_curated_tokens.py::test_every_record_and_pending_mockup_is_named --durations=10 -p no:randomly --tb=short
```
