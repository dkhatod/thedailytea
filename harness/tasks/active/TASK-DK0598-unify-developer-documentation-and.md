---
id: TASK-DK0598
title: "Unify developer documentation and decision navigation"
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

Give developers and agents a short task-based route from the repository root to the governing decision and implementation evidence.

## Non-goals

Do not change runtime behavior, generated schema, accepted decision substance, or design details under study.

## Definition
- **Assumptions and readings:** The owner authorizes documentation edits including contributor guidance. Preserve working changes and historical reasoning.
- **Questions asked:** The owner approved consolidation with attention to searchability and agent context cost. Keep overlapping coverage open. Atlas must not infer missing history. Use focused checks only.
- **Beyond the ask:** Test a cold start without private notes; measure entry cost and verify links.
- **Raw material:** The migrated catalog, generator and DK0594 evidence and underlying working files, decision headers, schema and consumers.
- **Method and tools:** Single owner per topic, bounded parallel edits, targeted cross-reference checks and a comparison of harness routing.
- **Independent proof:** A fresh reader must distinguish Essential from prominence and reach the implementation without following obsolete guidance.
- **Rewritten ask:** Make the shortest reliable route to current product and technical decisions obvious without erasing history.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** A developer can choose a task and open the smallest governing set.
- **Plausible failure:** A neat index points to an obsolete contract or an untracked dependency.
- **Falsifier:** Check anchors, link targets, file status and a blind retrieval exercise against source evidence.

## Plan
1. Manager owns docs/README.md and product-architecture.md. Delegate bounded edits with no shared writers.
2. Check claims and integrate wording against the authoritative source.
3. Run focused navigation checks, fresh-reader audit and documentation gate.

## Progress
- 2026-12-12: Read pioneer standard and routine. Manager owns verification and task records. Use DK0594 as leads, not authority.

## Recall
### 2026-12-12T18:18:58+00:00 schema: none
### 2026-12-12T18:18:58+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-12-12T18:18:58+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/README.md`, `docs/decision-guide.md`, `docs/ARCHITECTURE.md`, `docs/data-model.md`; local checks in `harness-local/agent-workflow/evidence/DK0598/`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Schema snapshot matches the isolated PostgreSQL 17 catalog at revision 33. | `uv run python scripts/gen_schema_doc.py --check` and name comparison against pg_tables, pg_constraint and pg_indexes | Stale before; up to date after. 36 application tables, 44 foreign keys, 50 standalone indexes. Rendering all tables as ungrouped produced identical SQL blocks. | Triggers, seed rows, baseline equivalence or CI enforcement. |
| Inline local links resolve. | `python3 harness-local/agent-workflow/evidence/DK0598/check_links.py` | 166 links in 14 files, 0 unresolved | External links and the full docs gate. |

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
- **Current state:** Cold review traced creator identity, coverage, Atlas and timezone scope. Updated the runtime boundaries and generator limitations. Checked fallback with an ungrouped table. `seams.dead_prefixes()` fell from six to zero. Compared `domain_for_path` against dc15f646 for all 131 tracked warning paths; none changed.
- **Next action:** Owner review of local branch. Focused checks only; no gate or full suite by request.
- **PR:**
- **Merge commit:**

## Verification

``` bash
git diff --check dc15f646 HEAD
```
