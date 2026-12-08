---
id: TASK-DK0297
title: "A story too long to print gets a brief that opens in the reader"
owner: "Dhruv Khatod"
branch: ""
base: "5ce068b76ae615ddbd2259bde468d46be1686d30"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A story the paper cannot print in full still reaches the reader as one **brief** — title, its stated deck or summary, and a
link that opens the article in the reader. Nothing the day carried is invisible.

## Non-goals

- Printing part of it as a teaser with invented copy. The brief carries the source's own words or nothing.
- The reader's article view (it exists); this task links to it.
- The lead cap itself (`TASK-DK0296`).

## Definition

**Reading.** Owner, 2026-11-11, after the loop's first table: *"if a story is that long and will never be shown otherwise, it
can be shown in a brief to showcase it — and can be clicked and opened online in the reader."* Today a story that does not fit
is held with a reason (`held.not-in-this-edition {pages: 13, budget: 16}`) and the reader never learns it existed. The paper
knows the title and the summary; it prints neither.

The existing shape to reuse: `ADR-0053` — *a pointer is one index line*; the briefs page role and `LOOKS`' brief block
already exist, and the reader already opens an article by id.

**Assumptions.** (1) A brief is **material**, not furniture: the title, the deck/summary the source states, and a link.
(2) It is never invented copy — the same rule as `DK0288`'s label and the video-description ruling. (3) A held story with a
brief is still **held** for accounting; the brief is how the reader meets it, not a claim that it printed.

**Ambition.** Goal beyond the goal: no story the day carried is invisible, and the paper can be honest about what it could
not fit — the "not in this edition" page becomes a set of doors.

**Rewritten ask.** For every item held for reason of length, print one brief on the briefs page (or the close page when there
is no briefs page): its own title, its own stated summary/deck, and a link the reader opens. Record the brief as a material
row with the link, and keep the item's held reason intact.

**Falsifiers.**

1. A held-for-length item appears as exactly one brief with its own title and its own words; the brief's text is a verbatim
   substring of the source's title/summary, asserted.
2. The link is the item's own URL, and the plan states it; nothing is invented when the source states no summary (the brief
   carries the title and the link and says the summary is absent).
3. The item's held record is unchanged — printing a brief is not printing the item.
4. The close page still says what it says, and a page's head still names the piece it opens.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan

1. Confirm the briefs page role and the brief look can carry a title, a stated summary and a link.
2. Emit one brief per held-for-length item, with the verbatim assertion.
3 . Assert the four falsifiers; report what the briefs page costs in pages.

## Progress
- 2026-11-11: `intent/briefs.py` (the doorway), the close page's `briefs` rows, and the surface's
  "still in the day" region. `long-read` A4: 2 briefs, 14 pages unchanged, close page at its box.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

**Where it lives.** `intent/briefs.py` is the doorway: `LENGTH_HELD` (the reason codes that mean
*held for length* - `held.needs-block`, not a budget hold), `held_briefs` (one row per story) and
`held_rows` (the close page's ledger line, moved here so the list and the doors sit together).
`plan.py`'s close-page branch states both; the surface draws the briefs as a "still in the day"
region under the ledger. No `pagination.py`, `placement.py`, `furniture.py`, `boundaries.py`,
`folding.py`, `contract.py` or `report.py` was touched.

**The row** (one per held-for-length story):

```json
{
  "item": "item-12",
  "title": "The states come for OpenAI",
  "summary": "Will the approach that beat Meta in New Mexico work against ChatGPT?",
  "summary_absent": false,
  "url": "https://www.platformer.news/openai-states-lawsuit-liability/",
  "source": "Platformer",
  "reason": {"kind": "held", "code": "held.needs-block", "params": {...}}
}
```

`summary` is the source's deck with the feed's HTML entities decoded and nothing else changed
(`html.unescape` is the only transformation); a source that states no deck gets `"summary": null,
"summary_absent": true` and the surface prints "the source states no summary". The `url` is the
item's own; a brief without one would be decoration.

**Falsifiers** (`backend/tests/test_composition_held_briefs.py`, 7 passed):

1. One brief per held-for-length story, its own title, its summary a substring of the source's deck -
   asserted item by item on `long-read` A4 (which holds `item-12`, 64 blocks, and `item-26`).
2. The link is the item's own URL and is on the plan; the no-summary case is stated, not filled.
3. The `held` record is unchanged (`plan["held"]` reason equals the contract's), and no page states
   the held story's title as its head - a brief is a door, not a print.
4. The close page keeps its ledger lines and counts, and every page that opens a piece still states
   its head.
5. **Cost: no page.** 14 pages before and after; the briefs are two rows on the close page, which
   draws at its 1123px box (measured in Chromium at 1440px: close page 1123, `min-height`
   1122.52), so nothing overflows and no page was added.

**What a reader now sees** on the close page, in order: `NOT IN THIS EDITION` (the ledger: title,
block count, reason), `STILL IN THE DAY` (the two briefs - a linked title, the source's own summary,
`Platformer · held.needs-block`), then `THIS EDITION` (counts). The day's biggest story is a door
even when the paper could not print it.

**Note on the goldens.** The four non-`sparse` one-item digests currently move, but those plans
carry **zero briefs** (a one-item edition holds nothing for length), so the movement is the capacity
agent's in-flight work, not this task. Not re-pinned here on purpose: re-pinning now would bake
their half-applied state into the pin.


## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| A story held for length reaches the reader as exactly one brief. | `pytest backend/tests/test_composition_held_briefs.py` | 7 passed; `long-read` A4 briefs = the held-for-length items | only `held.needs-block` items are briefed; a budget hold is not |
| The brief's words are the source's own. | the same test -> `brief["summary"] == html.unescape(deck).strip()` | verbatim, entity decoding only | a source whose deck is *inside* the body, not the deck field, is not found |
| Printing a brief does not print the story. | the same test -> `plan["held"]` reasons, page heads | held record unchanged; no page head equals the brief's title | the item still counts as held in the counts line, as it should |
| The briefs cost no page. | Chromium, `long-read` A4 close page -> height, `min-height` | 14 pages before and after; close page 1123 / box 1122.52 | the phone shape was not measured |
| The goldens are not re-pinned on a half-applied tree. | the four moved digests -> 0 briefs in those plans | movement is another agent's work | needs re-pinning in their commit |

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
- **Current state:** implemented; falsifiers 1-4 pass on `long-read` A4, cost measured at 0 pages.
- **Next action:** once the capacity agent's round lands and the suite is green, re-pin the one-item
  goldens in the commit that earns them (this task adds no brief to them).
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
