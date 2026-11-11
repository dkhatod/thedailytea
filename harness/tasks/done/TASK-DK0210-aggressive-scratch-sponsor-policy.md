---
id: TASK-DK0210
title: "Aggressive scratch sponsor policy and composition image dedupe"
owner: "Dhruv Khatod"
branch: ""
base: "0094bd7223df7df92fb79b85f61d381a32a0a070"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "plugins"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-11"
---

## Goal

Make the owner-selected aggressive sponsor policy the scratch default while preserving the safe policy module, and add composition-only dedupe for repeated image identities. Publish before/after evidence for old policy and dedupe.

## Non-goals

No production integration, holdout claim, model, publisher selector, source-image deletion, or visual-hash dedupe.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Owner prefers the old visible sponsor removal and accepts its known safety failures for scratch comparison. Dedupe is a composition-only decision; source bytes stay immutable.
- **Questions asked:** Owner chose composition-only dedupe, normalized-URL identity, and replacing the safe scratch default with the old policy.
- **Beyond the ask:** Keep the safe policy available for comparison and carry a structured audit of every removed image occurrence.
- **Raw material:** Old policy behavior, four before/after examples, saved publisher HTML, workbench image selection.
- **Method and tools:** Focused tests; normalized Substack URL identity; first-occurrence dedupe; old/safe module comparison.
- **Independent proof:** Image-dedupe and workbench plan tests, before/after HTML and screenshots. The old policy's 16 safety-test failures are recorded, not hidden.
- **Rewritten ask:** Restore the old aggressive sponsor policy as scratch default, keep the safe module, and dedupe repeated composed images by normalized identity with first-occurrence retention.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Restore old policy as scratch default and retain the safe module.
2. Implement composition-only normalized-image dedupe with tests.
3. Render before/after evidence and record safety regressions.

## Progress
- 2026-11-09: Owner selected the old aggressive policy as scratch default, with composition-only normalized-URL image dedupe.
- 2026-11-09: Restored the old policy and retained the safe module. Added first-occurrence image dedupe and before/after evidence.

## Artifacts
- `harness-local/scratch/cactus-platformer/AGGRESSIVE-DEDUPE-REPORT.md`
- `harness-local/scratch/cactus-platformer/corpus-v2/DEDUPE-AFTER-OLD.html`
- `harness-local/scratch/cactus-platformer/corpus-v2/DEDUPE-AFTER-OLD-platformer.png`
- `scripts/composition_workbench/image_repetition.py`
- `harness-local/scratch/cactus-platformer/test_image_dedupe.py`

## Recall
### 2026-11-09T19:41:23+00:00 plugins: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Claims
- kind: command_ran
  command: PYTHONPATH=harness-local/scratch/cactus-platformer:scripts:backend:. uv run python -m unittest -q test_image_dedupe
  result: 6 tests pass
- kind: command_ran
  command: PYTHONPATH=scripts:backend:. uv run pytest scripts/composition_workbench/tests/test_plan.py -q
  result: 30 tests pass
- kind: command_ran
  command: make verify-fast
  result: pass, 318 passed, 3 skipped, svelte-check clean
- kind: command_ran
  command: PYTHONPATH=harness-local/scratch/cactus-platformer:. uv run python -m unittest -q test_adversarial_runs test_sponsor_detection test_sponsor_authorization test_pre_extraction_sponsors test_element_evidence
  result: 16 failures against aggressive default; accepted and documented safety tradeoff
- kind: criterion_met
  criterion: Repeated composed images are removed by normalized identity without changing source bytes
  evidence: Platformer 7 repeated-image occurrences removed, including all copies; 4 `(Link)` stubs removed; test_image_dedupe passes

## Blockers
- The aggressive default knowingly fails the safety suite; it is not suitable for production integration.
- Dedupe is not exposed as a user setting or wired to the production reader.

## Terminal Status
- **Current state:** Prototype complete for owner review; safety tradeoff accepted for scratch only.
- **Next action:** Inspect the before/after evidence and decide whether dedupe becomes a workbench setting or production behavior.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
