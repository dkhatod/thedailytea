---
id: TASK-DK0429
title: "Profile trustworthy test feedback"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "testing"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-19"
updated: "2026-11-19"
---

## Goal

Identify measured opportunities to reduce test feedback time without weakening behavior coverage.

## Non-goals

Do not remove tests or change gates without owner approval. Do not touch files owned by other agents.

## Definition
- **Assumptions and readings:** Read root and backend/frontend instructions, ambition, ponytail, evidence discipline, and test pruning skills. Interpret all suites as inventory plus bounded profiling, not permission to run a disruptive full baseline.
- **Questions asked:** The owner explicitly requires approval before deletions or gate changes and coordination before expensive baselines; no other question is needed before inspection.
- **Beyond the ask:** Preserve independent consumer-level protection while reducing critical-path time, not merely aggregate test count.
- **Raw material:** Read gate recipes, CI workflows, test configuration, fixtures, test bodies, and measured command output.
- **Method and tools:** Map overlapping gates and profile bounded samples with native duration reporting; compare any change under the same conditions.
- **Independent proof:** Timings and existing consumer tests must show the measured bottleneck and protect behavior; sampling does not prove whole-suite performance.
- **Rewritten ask:** Profile verification architecture and identify ranked, evidence-backed ways to shorten reliable feedback, implementing only safe isolated improvements with comparable measurements.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** Contributors need a faster feedback loop without weaker regression protection.
- **Plausible failure:** A fast unit test can miss a reader-facing integration or isolation regression.
- **Falsifier:** Existing consumer tests and identical before/after focused runs must pass; timing comparisons must use comparable conditions.

## Plan
1. Map gates and suite configuration.
2. Measure bounded samples and inspect bottlenecks.
3. Coordinate any safe optimization and report limitations.

## Progress
- 2026-11-19: Inventoried all suites and profiled three bounded samples. The owner approved full baselines after agents become idle and after coordination. Existing Playwright artifacts must not be overwritten. A frontend snapshot needs approximately 250–500 MiB plus new test artifacts; this is an estimate, not a measured run. Tests hardcode ports 4173 and 4180, so an isolated copy needs temporary port-only substitutions and routing verification. PostgreSQL 17 image is present; use a new isolated container and verify its database target.
- 2026-11-20: Profiled two fixture-bundle assertions and the real-private-day index assertion separately, while independent agents ran. Fixture tests each took under one second; the real-private-day test took 85.58 seconds because `build_bundles()` composes all available real days with an explicit style. The CLI write test also calls the full builder; inspect duplication and consumer coverage before changing it. The measurements are samples under concurrent load, not a suite-wide baseline or a before/after speedup. Avoid speculative fixture caching.

## Recall
### 2026-11-19T22:10:53+00:00 testing: RULE-015, RULE-014, RULE-012, RULE-007, RULE-005
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Collection inventories in /tmp/tdt-{fast,slow}-inventory.txt, /tmp/tdt-vitest-inventory.json, and /tmp/tdt-playwright-inventory.txt.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Suite inventory is available. | `uv run pytest backend/tests harness/tests --collect-only -q -m "not slow" -p no:randomly` and `-m slow`; `npx vitest list --json`; `npx playwright test --list` | 3020 fast, 572 slow, 1344 Vitest, 511 Playwright cases | Execution or durations of full suites |
| Three bounded samples passed. | `uv run pytest harness/tests/test_definition_gate.py -q --durations=10 -p no:randomly`; `uv run pytest backend/tests/test_curated_facts_generic.py -q --durations=10 -p no:randomly`; `cd frontend && npm run test:unit -- --run src/routes/home/summary.test.ts --reporter=verbose` | 7 passed in 1.31s; 14 passed in 0.07s; 18 passed in 148ms reported Vitest duration | Other files, wall-clock baseline, or suite-wide slowest cases |
| A real-corpus index test is much slower than two fixture checks in this sample. | `uv run pytest backend/tests/test_curated_dev_review.py::test_the_private_days_are_marked_private_in_the_same_index -q --durations=1 -p no:randomly`; same invocation for `test_a_frame_states_its_box_its_pages_or_its_refusal` and `test_every_primitive_names_an_item_the_bundle_prints`. | 85.58s call versus 0.83s and 0.85s, respectively; all three passed. | Concurrent load, one observation each, no whole-suite ranking, and no evidence that any coverage can safely be removed. |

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
- Await parent coordination and stable tree before full baseline; identify safe disposable PostgreSQL and preserve browser artifacts and build outputs.

## Terminal Status
- **Current state:** IN_PROGRESS; bounded investigation only.
- **Next action:** Coordinate baseline timing, safe isolated services, and artifact paths with parent.
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```
