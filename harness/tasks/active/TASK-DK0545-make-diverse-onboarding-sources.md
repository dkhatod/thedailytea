---
id: TASK-DK0545
title: "Make diverse onboarding sources default"
owner: "Dhruv Khatod"
branch: ""
base: "710ebc68680996a450ce4ba4e2459019c23af96e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-04"
updated: "2026-12-04"
---

## Goal

Follow the requested varied sources by default and remove the separate suggestions chooser.

## Non-goals

Do not modify existing readers or re-add sources they removed. Do not start servers.

## Definition

- **Assumptions and readings:** Make all previously optional examples part of the new-reader starter set, alongside the existing sources.
- **Questions asked:** The owner explicitly changed the selection decision to automatic defaults.
- **Beyond the ask:** Preserve idempotence and onboarding availability if the worker catalog is not ready.
- **Raw material:** Onboarding preparation, plugin catalog contracts, source creation, and existing database tests.
- **Method and tools:** Trace the real creation path, write a falsifying test, and use focused checks only.
- **Independent proof:** Consumer tests prove mixed plugin creation and repeated setup without restoring removed sources.
- **Rewritten ask:** Give new readers a varied default paper without a separate suggested-sources section or breaking existing readers.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** First-paper preparation follows all mixed defaults for a new paper.
- **Plausible failure:** Worker catalog absence breaks setup, or a reload restores removed sources.
- **Falsifier:** Consumer test covers first and repeat preparation; shipped plugin schema and kind tags validate each configured default.

## Plan
1. Follow trusted mixed defaults without the worker catalog.
2. Remove the separate suggestions chooser.
3. Run focused tests and document limits.

## Progress
- 2026-12-04: Added mixed defaults and removed the suggestions chooser. Focused tests passed; database integration remains unverified. Owner also requested a selectable scrolling onboarding list, a separate unfinished change.

## Recall
### 2026-12-04T03:22:01+00:00 onboarding: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/onboarding/configured_defaults.py`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Mixed defaults are provisioned once with user and paper scope and match plugin schemas. | `uv run pytest backend/tests/test_onboarding_defaults_unit.py backend/tests/test_onboarding_suggestions.py backend/tests/test_onboarding_catalog.py -q` | 10 passed. | Database integration and reader visual review were not run. |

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
- **Current state:** Mixed defaults implemented; selectable scrolling list not yet implemented.
- **Next action:** Implement selectable scrolling list and verify with a disposable database.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
