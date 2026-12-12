---
id: TASK-DK0597
title: "Clarify reader and paper ownership in product direction"
owner: "Dhruv Khatod"
branch: "docs/product-architecture"
base: "45b6dccd8c5e4a5b8cd72f89ec0f48e4000c4566"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-12"
updated: "2026-12-12"
---

## Goal

Define personal identity and paper-local choices once in product direction.

## Non-goals

No implementation, retention policy, ADR acceptance or new navigation.

## Definition
- **Assumptions and readings:** The account owns private relationships, not a second subscription hierarchy.
- **Questions asked:** Owner confirmed account-wide identity and keepsakes, independent paper choices and optional portrait inclusion.
- **Beyond the ask:** Show how a false link can be corrected without changing publication history.
- **Raw material:** Owner confirmation, product direction, proposed ADR-0149 and DK0594 findings.
- **Method and tools:** Edit the owning document and trace one creator through two papers.
- **Independent proof:** Compare the resulting scope against ADR-0149 and check for conflicting ownership or shipped claims.
- **Rewritten ask:** Explain cross-paper recognition, saves and relationships without coupling editorial decisions.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** A designer can tell what adding a channel changes.
- **Plausible failure:** Account-wide recognition imports future coverage.
- **Falsifier:** A filmmaker starts a podcast; neither paper follows it automatically.

## Plan
1. Compare ownership language and proposal.
2. Update the product direction.
3. Check boundaries and preserve existing anchors.

## Progress
- 2026-12-12: Existing text says changes stay local but omits account-owned connections.

## Recall
### 2026-12-12T18:15:20+00:00 schema: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/product-direction.md`, `docs/product-architecture.md`, proposed ADR-0149.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Product direction distinguishes ownership. | `docs/product-architecture.md` ownership table | 3 scopes and 4 Atlas entrances | No shipped behavior. |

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
- None in the isolated checkout. The shared portability fix removes the scrub finding.

## Terminal Status
- **Current state:** Recorded mixed collections and one Atlas per paper.
- **Next action:** Owner review of local branch. Focused checks only; no gate or full suite by request.
- **PR:**
- **Merge commit:**

## Verification

``` bash
git diff --check dc15f646 HEAD
```
