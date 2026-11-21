---
id: TASK-DK0428
title: "Implement curated v2 contract cutover"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-19"
updated: "2026-11-19"
---

## Goal

Implement the ADR-0088 amendment 07 version cutover for curated contracts and writer binding.

## Non-goals

Do not change exhibit failure, review.py, or free-form facts_version semantics. Do not commit.

## Definition
- **Assumptions and readings:** ADR 07 and the owner require v2 inputs for new compositions and unchanged v1 stored edition reads.
- **Questions asked:** The owner approved the v2 cutover and mixed-version rejection.
- **Beyond the ask:** Check the real reader boundary and report evidence gaps rather than infer browser compatibility.
- **Raw material:** ADR 07, curated contracts, composition callers, persisted plans, and existing tests.
- **Method and tools:** Write failing tests first, then use narrow typed validation and focused tests.
- **Independent proof:** Exercise composition and writer consumers, plus versioned reader behavior where feasible.
- **Rewritten ask:** Emit and bind v2 artifacts, reject old or mixed new inputs, and retain v1 reads without changing facts_version.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** New composition and writer consume v2; readers consume stored v1 and v2 plans.
- **Plausible failure:** A constant bump can accept mixed inputs or break stored plan reading.
- **Falsifier:** Consumer tests reject old and mixed inputs and accept both persisted plan versions.

## Plan
1. Inspect producers and consumers; write failing contract and integration tests.
2. Implement version checks and binding with the smallest changes.
3. Run focused checks and report browser evidence and blockers.

## Progress
- Owner approved ADR 07 v2 cutover and retained v1 reads.

## Recall
### 2026-11-19T22:02:40+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0088-amendment-07-source-chrome-version.md`
- `backend/tests/test_curated_v2_cutover.py`

## Claims
| claim | probe | result | not proved |
|---|---|---|---|
| Focused contract, facts, composition and writer checks pass | `uv run pytest backend/tests/test_curated_v2_cutover.py backend/tests/test_curated_compose_plans.py backend/tests/test_curated_style_fixture.py backend/tests/test_curated_facts_source_chrome.py backend/tests/test_curated_facts.py backend/tests/test_curated_compose_db.py backend/tests/test_curated_contracts.py -q --disable-warnings` | 177 passed | Browser reader compatibility and full suite |
| Repository reads v1 and v2 page plan JSON unchanged | `uv run pytest backend/tests/test_curated_page_plans_repo.py::test_a_plan_is_stored_once_and_read_by_frame -q` | 2 passed | Browser draws either version |
| Shared editor fixture consumers accept v2 | `uv run pytest backend/tests/test_curated_contents_desks.py::test_the_rows_are_the_plan_s_desks_in_order_with_number_name_format_and_page backend/tests/test_curated_contents_desks.py::test_the_parity_reads_the_same_desks_the_plan_holds -q` | 2 passed | Full curated test suite |

## Blockers
- ADR 07 requires actual browser reader evidence for persisted v1 and v2; repository reads alone do not prove rendering.
- Broad curated sweep stopped after five failures. Two live cast tests failed against this dirty tree; attribution to the cutover or existing changes is not established. Two stale fixture tests now pass after v2 fixture update. The capped-source test passes separately after the shared fixture update (`uv run pytest backend/tests/test_curated_capped_remainder.py -q`: 1 passed). Two broader targeted runs timed out at 120 seconds.
- Full verification and the review gate have not run. This task is not ready for review.

## Terminal Status
- **Current state:** v2 cutover and focused checks are in the working tree. Browser compatibility and full verification remain open.
- **Next action:** Test both stored versions through the actual browser reader; rerun the final integrated gate and investigate broad-suite failures.
- **PR:** none, per owner.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```
