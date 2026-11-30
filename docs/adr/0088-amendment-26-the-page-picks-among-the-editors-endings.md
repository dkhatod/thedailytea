# ADR-0088 amendment 26: the page picks among the editor's endings

- **Status:** Accepted, 2026-11-30, by the project manager under the owner's written delegation ("You make the calls on the ADR's … while i'm out"); merged with its code in batch 3 (lane/integration). The owner may reopen it on return. Accepted amendment 13 is unchanged.
- **Date:** 2026-11-30
- **Deciders:** the owner (rulings 29 November and the cut-truth KICKOFF and delta rulings); the manager carries them
- **Related:** ADR-0088 amendment 13 (one honest editorial cut), ADR-0102 (long reads), TASK-DK0494;
  `harness-local/agent-workflow/evidence/cut-truth/{DESIGN,RULING-DESIGN,KICKOFF-BUILD,RULING-KICKOFF-BUILD,DESIGN-DELTA-BUILD,RULING-DELTA-BUILD}.md`

## Context

Amendment 13 gives each reading article one cut chosen inside a 1–2 or 2–3 minute window.
The owner's first real-morning review found that articles "are cut more randomly" and that
"the reading section could've been longer with better cuts" (`THE-PAINTING.md`, first verdict
and later steer). Measurement on ten owner-labelled articles found the engine's old 2–4
paragraph bonus opposed the owner's marks (3/7) and a change of subject supported them (8/10).
A word window cannot decide which ending reads well, and a 15-minute full-print gate let six
medium articles print whole with no editorial judgement.

The owner then ruled that the page decides: any article longer than its page allows is a cut
candidate, the true end is always a legal ending, a cut never leaves fewer than three
paragraphs or about 250 words, an article has at most one continuation, and when two good
endings fit the paper takes the later one. An early end may be followed by one clean preview
grid, never a mixed stream of leftovers.

## Decision

1. **The editor states an ordered set of good endings.** `BodyCut.endings` is a typed tuple
   of source block indices, latest first. Rank 0 is `end_block`. Every ending is a scored
   legal break, passes the style-declared paragraph and word floor, and fits the style's
   page-fit word cap. The 15-minute full-print gate is gone; the page-fit value is style
   data. A short article that fits the page still prints whole.
2. **The page chooses.** Flow intersects the editor's order with the legal breaks it measures
   in the composed frame. The ratchet may only move to an earlier ending in that order. The
   printed body records `cut.page_fit` with `{item, ending, rank, body_words, frame_id}`;
   no prose reason and no second writer of the end. No diagram primitive changes, and
   `CheckPath` stays closed.
3. **A cut reads as a finished piece.** The critic refuses an off-list end, a body below the
   floor, and a body spanning more pages than the style's continuation allowance (one for
   the lead, none for other articles). Structured reason codes name each refusal.
4. **Early end, one grid.** The first early-ending article may be followed by one preview
   block from style data: outlet kicker, headline, a shared number of brief lines, and
   minutes in every cell. The same blocks and height serve every cell; no picture sits in
   the grid and no gap remains between cells.
5. **Scoring follows the evidence.** The fixed paragraph-ordinal bonus is removed. A change
   of subject between adjacent paragraphs is scored with a reason carrying scalar values.
   Both are facts about endings, not owner labels in product code.

Stored editions and `PagePlan` keep their shapes. `BodyCut` is editor-internal; the added
field is optional for older plans, so no schema version bump is needed. New reason codes get
one sentence each in the house style's `words.json`.

## Consequences

A new department adds style rows for its floor, page fit and preview blocks; it does not add
a scoring branch to the cut path. The editor never chooses a paragraph by minute window, and
flow can never invent an ending the editor did not mark. The owner labels remain an outside
judge and are never edited. The editor's word estimate is a pre-filter: if it disagrees with
the measured page, the page wins.
