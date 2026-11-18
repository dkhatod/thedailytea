---
id: TASK-DK0410
title: "The contents page lists desks (§14.7)"
owner: "Dhruv Khatod"
branch: ""
base: "205e23d2b29c84eab992ff7f9f7658a033371cab"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"
depends_on: []
created: "2026-11-18"
updated: "2026-11-18"
---

## Goal

The contents page prints one row a desk: number, name, format, one line of what it holds,
and its page (§14.7). A desk with nothing new prints one line and no page, with its
structured reason. Below the list, the page prints each desk's minutes and why, and one
note on why the order is the reader's. On the desks editions the page fills; the 700 px void
is gone.

## Non-goals

The contents cover (already fills with the day's own material). The `EditorialPlan`
contract. The minutes-sharing arithmetic (§14.4) beyond reading what the plan states.

## Definition
- **Assumptions and readings:** The desks data the cover already prints (digests, counts)
  is in the plan, so the contents page reads it and does not re-derive anything. The page
  keeps its current fit moves (`fit.contents_tight`, columns, continued).
- **Questions asked:** None needed — §14.7 is the owner's written spec.
- **Beyond the ask:** Empty desks print their line with the reason the design names
  (`desk/empty/no_new_items` with the date), so the page never invents a sentence.
- **Raw material:** §14.7 in `docs/curated-edition-design.md`; `furniture/contents.py`
  (the current features list and its fit moves); the cover's desk digest code in
  `furniture/cover.py`; the live desks editions' page plans and the GLM finding (the page
  stops ~700 px short on every desks edition).
- **Method and tools:** Extend the contents builder on the desks editions; every number
  from `refs` and the plan; the fill judge and the box check prove the page.
- **Independent proof:** The fill judge states each column's fill on the live desks
  editions, both frames; the parity rig reads the page without guessing.
- **Rewritten ask:** Fill the contents page with the desks list §14.7 specifies, so the
  worst page in the paper becomes a truthful index of the day.

## Budget

A medium lane: one module, a written spec, existing fit moves. Proportionate to the
void it closes (the worst page on every desks edition).

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** The reader opens page 2 of a desks edition and reads what each
  desk holds and where it starts.
- **Plausible failure:** The page lists desks but keeps the void (few desks, long page), or
  the numbers stop matching `refs` after a fit move.
- **Falsifier:** Fill judge ≥ 92 percent on live desks editions, both frames; a parity
  test that walks the rows against the plan's desks.

## Plan
1. Read what the plan states about desks today (the cover's digests as the source).
2. The desks rows, the empty-desk line with reason, the minutes and the order note.
3. The fit moves extended to the desks list; tests first for the reason codes.
4. Fill judge + box check on the live desks editions, both frames.

## Progress
- 2026-11-18: Task opened; the spec is §14.7, the defect is GLM's 700 px finding.
- 2026-11-18: Lane complete (DeepSeek, no commit — tree state). Contents fit plumbing
  carries the minutes+note tail; the desks list lives in furniture/desk_contents.py (new,
  197 lines, extracted to stay under the ceiling); 12 red-first tests. Fill judge, live
  desks, both frames: fill 0.99-1.00 (was 0.25-0.40), band 27-57 px, slack 0-10 (was
  438-725); box check 0 outside. Gaps flagged honestly: the plan's no_new_items reason
  has no date param (prints "Nothing new today."); heavy/quiet day room vocabulary
  exists but prints nothing; "what it holds" is the plan's count line (the plan states no
  subjects). Shared-file default: two additive blocks in blocks.json (DK0409's file),
  nothing shared edited. Cross-lane test failures seen mid-round are the parallel lanes'
  in-flight states; the full gate arbitrates.

Gate evidence: make verify-fast exit 0 on the final revision, 2861 passed, 0 problems (desk_page collapsed the digest/contents page number to one source; the live day now reads page 3 in both places, red-first pinned).

## Recall
### 2026-11-18T03:42:49+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX

## Artifacts
- harness-local/agent-workflow/evidence/dk0410/ (probes and the handoff note)
- harness-local/review/shots/r7/ (contents on every a4 cover spread's right page; phone -1.png per day)

## Claims
| claim | probe | result |
|---|---|---|
| The desks list fills the page on desks editions, both frames | fill judge on live-2026-11-16-refetched-desks | fill 0.99-1.00 (was 0.25-0.40), slack 0-10 px (was 438-725), band 27-57 px |
| Every row carries its reason; empty desks print one line with a structured reason | test_curated_contents_desks.py (12 red-first tests) | passed |
| Nothing sits outside its box | box check on the same editions | 0 outside |
| The page reads as an index of the day | Luna's r7 pass ("lists numbered desks, formats, counts/minutes, page references... reads as a day index") | passed |
| not proved | "what it holds" is the plan's count line — the plan states no subjects; the small gold format/minutes text reads low-contrast on the Daylight phone contents (Luna's reservation, carried to the owner as a design note); the plan's no_new_items reason carries no date param (prints "Nothing new today.", gap flagged) | not proved |
