---
id: TASK-DK0446
title: "Record the edited-paper decisions"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-21"
updated: "2026-11-21"
---

## Goal

`docs/adr/0088-amendment-10-the-edited-paper.md` records the eight edited-paper decisions, and the current-direction docs agree with it: `docs/README.md` names `mixed.html` as the visual target and no longer says part two is unwritten, design §6.2–6.3 point to the front/back modes, and the page-kit 'exactly once' rule wins over the design's 'every item is in the rundown'.

## Non-goals

No code. No acceptance on the owner's behalf: the amendment stays proposed until the owner merges each part with its code.

## Definition

- **Assumptions and readings:** The owner delegated the calls on 21 Nov 2026 ('you make the calls'). I read that as permission to decide and record, not to mark the ADR accepted.
- **Questions asked:** The owner answered: decide front/back, the minutes unit and story grouping with reasons. No further question is needed.
- **Beyond the ask:** Make the docs one consistent target so later tasks cannot cite contradicting sections; name the outside judge in the ADR.
- **Raw material:** `docs/curated-edition-design.md` §5, §6, §12–15; `docs/curated-edition-page-kit.md`; `docs/mockups/curated-edition/README.md`; the r10 shots `harness-local/review/shots/r10-draft-resume/`.
- **Method and tools:** Edit in ASD-STE100. Keep each topic in its owner file and link, do not copy.
- **Independent proof:** `make verify-docs` passes, and the owner reads the amendment and the README diff.
- **Rewritten ask:** Write the edited-paper decisions down once, and make the current-direction docs point to them without contradiction.

Spec: `docs/adr/0088-amendment-10-the-edited-paper.md`. Plan and order: `harness-local/agent-workflow/r11-edited-paper-plan.md`.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** Every later r11 task cites the ADR's sections as its spec.
- **Plausible failure:** A doc still states the old rule (rundown holds every item, full pours inline), and an implementer follows it.
- **Falsifier:** `rg -n 'every item is in the rundown|Part two .* not written' docs/` returns nothing outside `docs/archive/`.

## Plan

1. Finish the ADR text and link it from ADR-0088 and design §13.
2. Update `docs/README.md`, design §6.2–6.3 and the mockups README.
3. Run `make verify-docs`; gate with `--docs-only`.

## Progress

- 2026-11-21: Created from the r11 plan after the r10 draft review.
- 2026-11-21: Wrote ADR-0088 amendment 10 (proposed). Linked it from ADR-0088 ("Later amendments"), design header, §6.2 Full, §6.3, §8 and §13; docs/README.md names it and names mixed.html as the visual target; the mockups README gains "The visual target". Reconciled design §8 "every item is in the rundown" with the page kit's "exactly once".

## Recall
### 2026-11-21T16:48:37+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

- `docs/adr/0088-amendment-10-the-edited-paper.md`
- `harness-local/agent-workflow/r11-edited-paper-plan.md`

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| No current-direction doc still says part two is unwritten or that every item is in the rundown. | `rg -n -i 'every item is in the rundown\|is not designed yet\|is not written yet' docs --glob '!archive/**'` | no matches | that every other sentence in the design agrees with amendment 10 |
| Harness tests pass after the doc changes. | `uv run pytest harness/tests -q` | 112 passed | the seam check (blocked, see Blockers) |
| `make verify-docs` parts pass. | `uv run harness/bin/harness.py check --fail-on-seam`; `uv run pytest harness/tests -q` | seam check passes; 112 passed | the owner's acceptance of the amendment |
| Scrub adds no finding from this task. | `uv run harness/bin/harness.py scrub` | 5 findings, all pre-existing (DK0357 task, mockup .mjs home paths) | — |

## Blockers

- none (DK0414's Definition was filled on 21 Nov; `harness check --fail-on-seam` passes).

## Terminal Status

- **Current state:** Docs done; ADR amendment 10 stays proposed until the owner merges each part with its code.
- **Next action:** The owner reviews amendment 10 alongside wave 2.
- **PR:** none requested.
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
