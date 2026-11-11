---
id: TASK-DK0208
title: "Revise scratch sponsor safety and candidate detection"
owner: "Dhruv Khatod"
branch: ""
base: "c41aaa044247fb4656c84fe685a48e1e64ef8d49"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "plugins"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

Revise the scratch sponsor sanitizer to preserve editorial content, separate candidate detection from removal, and classify article-level versus inline sponsorship. Freeze the revised policy after adversarial tests pass, then evaluate only after a fresh holdout receives independent review.

## Non-goals

No production changes, dependencies, ML models, publisher-specific selectors, whole-sponsored-post deletion, or production integration proposal.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Prioritize editorial preservation over sponsor removal. Broad candidates never alone authorize removal; original bytes remain immutable.
- **Questions asked:** Owner chose detect but do not delete article-level sponsored posts, and pause for an independent human reviewer before holdout evaluation.
- **Beyond the ask:** Expose uncertain evidence and boundaries as structured audit decisions; guard against regressions beyond the six known examples.
- **Raw material:** Source DOM, the frozen scratch implementation, six adversarial fixtures, saved publisher articles, existing regression and reader evidence.
- **Method and tools:** Test-first safety requirements; generic source evidence; source-to-reader regression comparisons; blind annotation package before fresh holdout evaluation.
- **Independent proof:** Ordinary tests, original-byte and reversible-view checks, reader output, and independent human holdout annotations. The reviewer is external and must not be fabricated.
- **Rewritten ask:** Make scratch-only removal conservative, report broader generic sponsorship candidates and scope separately, preserve safe regressions, then freeze and await independently reviewed fresh holdout evidence before evaluation.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect existing evidence and callers; write ordinary safety and candidate tests.
2. Implement conservative deletion authorization and structured candidate/scope reporting; rerun regressions and document tradeoffs.
3. Freeze policy and prepare a blinded fresh multi-publisher holdout for independent human review; pause evaluation until reviewed.

## Progress
- 2026-11-09: Owner chose to detect but not delete wholly sponsored articles and to pause for independent human holdout review.
- 2026-11-09: Promoted the six adversarial expected failures to ordinary tests. All six reproduced against the frozen implementation.
- 2026-11-09: The legacy run logic could not establish element-level provenance. It fails closed. A separate narrow source-declared inline-ad rule has a synthetic positive test; it has not demonstrated real-world removal. Generic candidates are separate from authorization.
- 2026-11-09: Frozen policy SHA-256 17265fb1d46072b44f1ba864b056430914dfc3c5141c204987a3da3dd8273467. All 42 focused tests pass; old tests were changed to expect abstention where earlier run-based authorization was unsafe. Regressions now remove zero blocks, with no observed editorial loss.
- 2026-11-09: SUPERSEDED for the active default by TASK-DK0210, where the owner selected the aggressive scratch policy. The safe module remains.
- 2026-11-09: Six fresh raw snapshots from Daring Fireball, TidBITS, and How-To Geek were saved without sanitizer evaluation. Review inventory and worksheet are ready for the independent reviewer.

## Recall
### 2026-11-09T18:58:41+00:00 plugins: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/scratch/cactus-platformer/REVISED-POLICY-FREEZE.md`
- `harness-local/scratch/cactus-platformer/corpus-v2/revised-regressions.json`
- `harness-local/scratch/cactus-platformer/corpus-v3/REVIEW.md`
- `harness-local/scratch/cactus-platformer/corpus-v3/manifest.json`
- `harness-local/scratch/cactus-platformer/corpus-v3/*-inventory.md`

## Claims
- kind: command_ran
  command: PYTHONPATH=harness-local/scratch/cactus-platformer:. uv run python -m unittest -q test_adversarial_runs test_sponsor_detection test_sponsor_authorization test_pre_extraction_sponsors test_element_evidence
  result: 42 tests pass; six original adversarial failures are ordinary tests
- kind: command_ran
  command: make verify-fast
  result: pass; 311 passed, 3 skipped, svelte-check 0 errors and warnings
- kind: file_exists
  path: harness-local/scratch/cactus-platformer/corpus-v3/REVIEW.md
- kind: criterion_met
  criterion: Document safety-related regression tradeoffs
  evidence: corpus-v2/revised-regressions.json records zero removals and zero observed editorial text and image losses in four prior cases

## Blockers
- Independent human review of the fresh holdout is required before evaluation. Do not run the sanitizer on these snapshots or tune the policy from them before the review is fixed.
- No real-world incremental removal has been demonstrated for the revised authorization rule; the synthetic positive is not evidence of holdout benefit.

## Terminal Status
- **Current state:** IN_PROGRESS; policy frozen and independent holdout review requested.
- **Next action:** Obtain and preserve independent human annotations, then evaluate the frozen policy against the fresh holdout and report separate metrics.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
