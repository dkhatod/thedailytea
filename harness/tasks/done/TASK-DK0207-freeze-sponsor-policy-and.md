---
id: TASK-DK0207
title: "Freeze sponsor policy and evaluate adversarial holdout"
owner: "Dhruv Khatod"
branch: ""
base: "c41aaa044247fb4656c84fe685a48e1e64ef8d49"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "plugins"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-11"
---

## Goal

Freeze the scratch sponsor policy, prove or disprove its safety and cross-publisher benefit against adversarial fixtures and six previously unseen articles from three additional publishers, and recommend production integration only if the holdout shows incremental ad removal with no observed editorial loss.

## Non-goals

No production code, dependency, model, publisher-specific selector, or broadening of the removal policy. No extraction, composition, or reader changes. No claim of a blind human review.

## Definition

- **Assumptions and readings:** “Freeze” means leave `pre_extraction_sponsors.py` unchanged. “At least three additional publishers” means three publishers outside the existing corpus. I chose Six Colors, 512 Pixels, and MacStories because each publishes clearly labeled sponsor posts and ordinary editorial posts. “Independently annotated” means labels came from the saved source DOM by manual inspection, not from detector output; it does not mean a second human reviewer.
- **Questions asked:** none needed — the request names the policy freeze, the adversarial categories, the publisher count, the metrics, and the production-integration condition.
- **Beyond the ask:** Make safety failure modes executable: expected-failure fixtures pin the current holes, so a future policy change must reclassify them. Report source detection, selected exclusions, baseline and derived blocks, and reader page plans as separate evidence rather than one “ads removed” number.
- **Raw material:** Saved source HTML for six new articles, three existing regressions, the existing annotations, the source-DOM policy module, `feedparse.article_blocks()`, and the production solver's page plans.
- **Method and tools:** Exact-byte snapshots; manual source-DOM annotations; `identify()` and `derive()`; adversarial HTML fixtures; `unittest`; multiset block comparison; normalized text containment; production solver page plans with `composition_workbench.baseline.compose`.
- **Independent proof:** The focused test suite, the holdout JSON with per-metric counts, regression equality to the previous removal/page counts, and exact empty-view restoration. A second human review is still missing and is recorded as a limit.
- **Rewritten ask:** Keep the current sponsor policy frozen. Add adversarial fixtures for trailing disclosures, mixed content, adjacent sponsors, contradictory and redirected links, editorial CTAs, protected blockquotes, and image-caption pairs. Evaluate six previously unseen articles from at least three new publishers, including sponsored and ad-free cases. Compare source DOM, exclusions, baseline and derived blocks, and reader page plans. Track detection, visible removal, retention, editorial loss, abstention, orphaned disclosure, and reversibility separately. Re-run the four existing regressions. Do not propose production integration unless the holdout shows incremental removal without observed editorial loss.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Add adversarial fixtures and expected-failure tests around the frozen closed-run policy.
2. Annotate three new publishers and evaluate source detection, blocks, and rendered page plans.
3. Re-run the four regressions and compare exact removal/page counts.
4. Write the holdout report and decide against the production-integration condition.

## Progress
- 2026-11-09: Policy frozen; adversarial fixtures and holdout evaluation added in scratch.
- 2026-11-09: Six new articles from Six Colors, 512 Pixels, and MacStories saved and manually annotated.
- 2026-11-09: Regressions unchanged; holdout detection 0 on all three sponsor posts; no production proposal.

## Recall
### 2026-11-09T18:49:06+00:00 plugins: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/scratch/cactus-platformer/HOLDOUT-REPORT.md`
- `harness-local/scratch/cactus-platformer/corpus-v2/annotations.json`
- `harness-local/scratch/cactus-platformer/corpus-v2/holdout-results.json`
- `harness-local/scratch/cactus-platformer/corpus-v2/adversarial/*.html`
- `harness-local/scratch/cactus-platformer/corpus-v2/reader-captures/sixcolors-sponsor-*.png`
- `harness-local/scratch/cactus-platformer/test_adversarial_runs.py`
- `harness-local/scratch/cactus-platformer/evaluate-holdout.py`

## Claims
- kind: command_ran
  command: PYTHONPATH=harness-local/scratch/cactus-platformer:. uv run python -m unittest -q test_adversarial_runs test_pre_extraction_sponsors test_element_evidence
  result: pass, 32 tests, 6 expected failures
- kind: command_ran
  command: PYTHONPATH=harness-local/scratch/cactus-platformer:scripts:backend:. uv run python harness-local/scratch/cactus-platformer/evaluate-holdout.py
  result: pass; wrote holdout-results.json
- kind: command_ran
  command: make verify-fast
  result: pass, 297 passed, 3 skipped, svelte-check 0 errors
- kind: criterion_met
  criterion: Pragmatic feed/full-page, Platformer, and Read Max keep their existing removal and page behavior
  evidence: removed 5/1/0/6 and pages 5/11/14/9 all match; no editorial loss
- kind: criterion_met
  criterion: Six previously unseen articles from three new publishers are annotated and evaluated separately for detection, visible removal, retention, abstention, loss, and reversibility
  evidence: corpus-v2/holdout-results.json; 0 of 24 source ad elements detected; 0 removed; 0 editorial loss; all source bytes and empty views exact
- kind: criterion_met
  criterion: Adversarial fixtures expose trailing-disclosure, link, CTA, and caption safety holes
  evidence: 6 expected-failure tests; trailing disclosure removes an editorial paragraph; external/redirect links and editorial CTA remove editorial; editorial caption removed with paid image
- kind: criterion_met
  criterion: No production integration is proposed without independently reviewed holdout benefit
  evidence: 0 incremental holdout removal; safety failures; no second human review

## Blockers
- Production integration is blocked by the adversarial safety failures and the absence of holdout benefit, not by this evaluation.
- No second human reviewer has checked the six holdout annotations.

## Terminal Status
- **Current state:** Evaluation complete. No production integration proposed.
- **Next action:** Fix the run-boundary proof and marker vocabulary, then repeat with a second independently reviewed holdout that includes the singular `Sponsor` label.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
