---
id: TASK-DK0211
title: "Production-grade body cleaning in the experimental composer"
owner: "Dhruv Khatod"
branch: ""
base: "05d73aed60950463777d7a2c06d305f208c347ee"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-11"
---

## Goal

Make the experimental composer apply the validated body-cleaning policy through one modular, tested boundary: drop `(Link)` attribution stubs and remove every occurrence of a repeated image, with a per-edition switch for repeated images and a structured audit of every removal.

Done means the experimental plan and the drawn page agree on the cleaned body, the policy is off for a paper that asks, and the audit names every removed source block without prose.

## Non-goals

- No production composer, ingestion, plugin, API, or database change.
- No `item_versions` rewrite or migration.
- No publisher-specific selectors, ML model, or new dependency.
- No change to the production solver's body-index contract; the experimental plan is rebuilt after cleaning, so its ranges index the cleaned body.

## Definition

- **Assumptions and readings:** I read this as: move the validated workbench cleaner into the experimental composer as the future path, not into the production composer. The production composer will be replaced. I chose a scenario-level cleaning boundary because the experimental plan is generated after cleaning, so its part ranges index the cleaned body and no second index space is needed.
- **Questions asked:** The owner chose the hybrid production shape, repeated images on by default with a per-paper off switch, and new versions only. The owner then clarified that only the experimental composer is in scope; production is being replaced.
- **Beyond the ask:** A top professional would make the policy one pure function with a version and a structured audit, make it idempotent, prove it at the drawn page and not only in a helper, and expose the removals in the edition's facts so a reader can see what was cut and why.
- **Raw material:** `harness-local/scratch/cactus-platformer/AGGRESSIVE-DEDUPE-REPORT.md`, the saved Platformer/Pragmatic/Read Max cases, `scripts/composition_workbench/image_repetition.py`, the experimental `Measure`, `select`, `draw`, `verify`, and `judge` paths, and the real review sheet.
- **Method and tools:** A pure `cleaning` module with a typed policy and audit, applied once through `Measure` and the compose/draw/verify boundaries; unit tests for rules, scenario tests for cover and idempotence, and a drawn-page test that asserts the removed text and image identities are absent.
- **Independent proof:** A failing-before/passing-after test on a real scenario with repeated images and `(Link)` stubs; the drawn HTML contains no removed image identity or `(Link)` text; `make verify-fast` passes; the review sheet is inspected in a browser.
- **Rewritten ask:** Implement the body-cleaning policy in the experimental composer only. Put URL identity, rules, policy, and audit in one pure module. Apply it at the experimental scenario boundary so planning, drawing, verification, and judging all see the same body. Default repeated-image removal on and expose an off switch. Prove it with focused tests and the drawn page, then run the gate.

## Plan
1. Add `experimental/cleaning.py`: `CleanPolicy`, `CleanAudit`, `Removed`, `image_identity`, `clean_body`, `clean_item`, `clean_scenario`; make it idempotent and structured.
2. Route `Measure` through `clean_scenario`, and make `select`, `draw`, `verify`, `judge`, and `report` read `m.scenario` so plan, drawing, and checks agree.
3. Keep `image_repetition.py` as a thin compatibility wrapper over the canonical rules; add the policy switch to `select.compose`, `voice.compose`, and the review-sheet CLI.
4. Add unit, scenario, and drawn-page tests; run the real Platformer case; run `make verify-fast`.

## Progress
- 2026-11-09: Task created. Owner confirmed experimental-only scope after the design review.

## Recall
### 2026-11-09T19:59:05+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `scripts/composition_workbench/cleaning.py` — canonical policy, rules, audit, scenario cleaning.
- `scripts/composition_workbench/tests/test_cleaning.py` — unit, scenario, and drawn-page proof.
- `scripts/composition_workbench/experimental/` — `Measure`, select, draw, verify, judge, voice, target, packet, reading and showcase read the cleaned scenario.
- `scripts/composition_workbench/review_sheet.py` — review sheet renders the cleaned body; `--keep-repeated-images` asks for the off policy.

## Claims
- kind: command_ran
  command: PYTHONPATH=scripts:backend:. uv run pytest scripts/composition_workbench/tests -q
  result: pass — 325 passed, 3 skipped
- kind: command_ran
  command: make verify-fast
  result: pass — 325 passed, 3 skipped; svelte-check 0 errors, 0 warnings
- kind: criterion_met
  criterion: repeated images are removed in every occurrence, not reduced to one copy
  evidence: `test_every_repeated_image_occurrence_is_removed`; audit has source indices 1 and 2
- kind: criterion_met
  criterion: `(Link)` attribution stubs are removed but a sentence containing `(Link)` is not
  evidence: `test_link_stub_is_removed_but_a_sentence_with_link_is_not`
- kind: criterion_met
  criterion: the plan, drawing and checks read the same cleaned body
  evidence: `test_the_composer_plans_and_draws_the_cleaned_body`; `check()` is empty and the drawn HTML has no `(Link)` or repeated URL
- kind: criterion_met
  criterion: a paper can turn repeated-image removal off
  evidence: `test_a_paper_can_keep_repeated_images`; `CleanPolicy(drop_repeated_images=False)` keeps the image and still removes the link stub
- kind: criterion_met
  criterion: cleaning is idempotent and keeps its audit
  evidence: `test_cleaning_is_idempotent_and_the_policy_travels_with_the_scenario`

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW. Experimental composer only; production composer, ingestion, plugins, API, and database are untouched.
- **Next action:** Review the drawn review sheet, then merge.
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
- **Merge commit:** none yet

## Verification

``` bash
make verify-fast
```
