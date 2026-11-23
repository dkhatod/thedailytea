---
id: TASK-DK0453
title: "Score breaks and fit previews"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0450"]        # e.g. ["TASK-041"]
created: "2026-11-21"
updated: "2026-11-21"
---

## Goal

Facts state scored paragraph breaks for each reading article; a slot asks for a length range and the flow picks the best break in range or refuses with a structured reason; no preview ends inside a list, code, quotation or after a colon, or before 60 words, on any corpus day.

## Non-goals

No back section yet (DK0455); no change to full-text pouring.

## Definition

- **Assumptions and readings:** ADR amendment 10 §3. Today `_preview_paragraphs()` takes three paragraphs ±1 (`flow/sections.py:594–653`).
- **Questions asked:** The owner asked whether we can know where to break an article; the ADR records the rule.
- **Beyond the ask:** Make the preview the front's elastic material so the arrangement search can fill pages with the source's own words.
- **Raw material:** Bodies of every corpus article; `flow/sections.py` (after the split), `flow/arrange*`/templates, the critic's fill rules.
- **Method and tools:** Break candidates as facts; scoring tested on hand-picked good and bad cuts; the arrangement search passes slot ranges.
- **Independent proof:** The judge's cut checks pass; an independent reviewer rates 30 sampled cuts and at least 25 read as chosen, not truncated; page fill does not regress against the r10 bar.
- **Rewritten ask:** State scored breaks as facts, let each slot ask for a length range, and cut previews at the best break in range.

Spec: `docs/adr/0088-amendment-10-the-edited-paper.md`. Plan and order: `harness-local/agent-workflow/r11-edited-paper-plan.md`.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** The flow's arrangement search and the printed previews.
- **Plausible failure:** Breaks score well but the slot always takes the minimum, so pages look emptier.
- **Falsifier:** Compare fill and rhythm per corpus day before and after; a falling fill fails the task.

## Plan

1. **Phase 1 (done):** `facts/breaks.py` states every legal break with words, minutes, a milli
   score and structured reasons. One new module, pure, importing only the contracts and
   `facts.words`; the never-rules refuse a break, the preferences score it.
2. **Phase 2 (not done, other lanes own the files):** a `Break` field on the facts contract; a
   slot states a length range in lines; the flow takes the highest-scored break in range and
   refuses a slot with a structured reason when there is none; previews carry the "12 min more"
   / "continues p. 18" tail and room for it on the last line.
3. **Phase 3:** measure fill and rhythm per corpus day, flip the critic's cut checks on, and have
   an independent reviewer rate 30 sampled cuts.

Not mine to touch, reported to their owners: `contracts/*` (Ledger7), `flow/*` (Ledger7), the
chrome that still reaches a body (`body_chrome`/`clean`, Clean).

## Progress
- 2026-11-22 (OakNova): ratified the three kickoff calls: whole minutes rounded up; no
  break at the body's end; list and code stand for a table until a `table` kind exists.
  Light gate in a clean HEAD worktree: ruff and format clean, pyrefly 0, lint-imports 13/0,
  check_sizes 0 problems, 29 passed (memguard peak 861 MB). Phase 1 committed; phase 2
  stays open (contract field, the flow asks for lines, a structured refusal, tails).

- 2026-11-21: Created from the r11 edited-paper plan after the r10 draft review. Not started.
- 2026-11-23, Breaks, phase 1: `facts/breaks.py` (218 lines) and
  `tests/test_curated_breaks.py` (29 tests, all pass). On the open corpus's 200 unique reading
  articles, 156 have at least one legal break, median 11 each, and 140 of those 156 have their
  best break between 60 and 250 words. 15 seeded-random cuts read by eye: 11 read as chosen,
  3 as truncated, and 1 had no legal break; the 3 come from body material, not from the rule
  (see the evidence directory). **Phase 2 is not started:** no contract field, the flow still cuts at
  `_preview_paragraphs`, nothing refuses a slot, no tails.


## Recall
### 2026-11-23T03:20:27+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

- `backend/app/curated/facts/breaks.py` — the break facts (new).
- `backend/tests/test_curated_breaks.py` — 29 tests, the corpus distribution included (new).
- `harness-local/agent-workflow/evidence/r11-breaks/` — the cut-reveal script, the private cut
  text, the phase-1 report and handoff (untracked).
- `docs/adr/0088-amendment-10-the-edited-paper.md`
- `harness-local/agent-workflow/r11-edited-paper-plan.md`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The facts state every legal paragraph break in a reading article, with words before, minutes after, a milli score and structured reasons. | `uv run pytest tests/test_curated_breaks.py -q` -> 29 passed | 29 of 29 pass, including 14 never-rule and preference cases, determinism, and the empty body | Nothing on the real paper: the field is not in the contract and no slot reads it yet (phase 2) |
| The never-rules hold on every body the open corpus holds. | `tests/test_curated_breaks.py::test_real_bodies_never_break_where_the_rules_forbid` | every break on 200 reading articles ends on a paragraph, never after a colon, never under 60 words, and always leaves words | The sealed corpus is unopened, as the lane rule requires |
| Most real reading articles can be cut. | same test, printed distribution | 156 of 200 have at least one legal break; 11 is the median count; 140 of the 156 have their best break in 60-250 words | Whether a preview that short fills a real slot; that is phase 2's fill measurement |
| A body with no legal break says so instead of truncating. | same test, printed count | 44 of 200 return `()`: a short body or one that opens onto a list, all under about 150 words except one 15-block listing | The flow's refusal reason does not exist yet, so a slot cannot use the signal |
| The cuts feel chosen. | `harness-local/agent-workflow/evidence/r11-breaks/cuts-private.txt` (15 seeded cuts, text private) | 11 of the 14 cuts that exist read as chosen; the 3 that do not are publisher furniture, a rundown written as one paragraph a line, and a 148-word body that leaves a minute | 15 is a small sample; the task's own criterion is 30 cuts rated by an independent reviewer, which is phase 3 |
| The two facts modules agree on how a count becomes minutes. | `test_the_house_speed_agrees_with_the_reading_rule_the_facts_already_state` | 7 word counts from 1 to the reading ceiling give the same minutes as `words.reading_minutes` | A style with a different reading speed than the house 238 is untested against a real paper |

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
- **Current state:** phase 1 of 3 is ready for review; phase 2 (itself not done: the contract
  field, the flow asking for a length, the structured refusal, the tails) is not started.
- **Next action:** OakNova reviews phase 1; phase 2 needs the contract and flow lanes.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
