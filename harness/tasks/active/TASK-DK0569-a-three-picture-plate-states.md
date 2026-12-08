---
id: TASK-DK0569
title: "A three-picture plate states its own pictures, and the page end refuses a coda the foot cannot hold"
owner: "Dhruv Khatod"
branch: ""
base: "7d4e0a8f82f6c2d116b27f247251deca2b113280"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-08"
updated: "2026-12-08"
---

## Goal

The phone paper prints nothing past its foot: a coda the last line leaves no room for is not drawn,
and the refusal states which measure refused it. The plate oracle asserts what a plate promises,
not the key register `2dc94ab4` deleted.

Done means `uv run pytest backend/tests/test_curated_lead_continuation.py -q` passes for the plate
and for the 30-word lead, and no page of `day-2026-11-16-desks` puts a coda past the foot.

## Non-goals

- The More band's over-tall row (the 80-word case on page 33) and the cover's closing rule: both are
  recorded in GAP-09. The first needs the owner's line cap for `more-row-title`; the second is the
  cover's own placement.
- Any change to what a story's words are. The coda is an offer; when it does not fit it is not
  drawn, and nothing is cut to make it fit.

## Definition

- **Assumptions and readings:** the failing node reported "one word prints 28 times", which read as a
  broken line breaker. Probing the composed page showed the real shape: the lead's title prints
  twice, once as the head and once as a row in the paper's accepted "from More" band (GAP-09), and
  two phone pages put the page-end coda past the folio. So the defect is placement, not the breaker.
- **Questions asked:** none needed — ADR-0121 states the law the fix applies ("the material offers,
  the layout asks; when nothing fits the layout changes, never the material by force").
- **Beyond the ask:** measure the real day as well as the oversized fixture, which showed the coda
  overflow happens on `day-2026-11-16-desks` today, on two pages, without any artificial title.
- **Raw material:** the composed plans themselves (page, part, `y_px`, `h_px`, foot), `2dc94ab4`'s
  diff that removed the plate's key register, `flow/page_end.py`'s own docstring ("every offer or
  refusal leaves a `page_end.*` reason"), and ADR-0121.
- **Method and tools:** `compose()` on the real night and on the oversized fixture, printing every
  part whose `y_px + h_px` passes `frame.height_px - frame.margin_bottom_px`; `pyrefly`, `ruff`.
- **Independent proof:** the same part-by-part foot census before and after, on both frames and both
  title lengths; the file's own oracle; and the page-end and More test selection, so a refusal cannot
  cost another page its furniture.
- **Rewritten ask:** make the phone paper print nothing past its foot, state the refusal as a typed
  reason, and stop asserting a plate block that no longer exists.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** the composed page a reader scrolls on a phone; and
  `test_curated_lead_continuation.py`, which is the oracle for a lead's head on that frame.
- **Plausible failure:** refusing the coda leaves a page that reads as unfinished, or moves the air
  the page-end offers measure, so a later band stops printing.
- **Falsifier:** the foot census on both frames and both title lengths, plus the page-end, More,
  printed-minutes and exhibit selections; a valid case is a coda that DOES fit, which must still print.

## Plan
1. Reproduce, and census every part past the foot on the real night and on the oversized fixtures.
2. Refuse the coda where it does not fit, and state `page_end.coda_refused` with its measure.
3. Fix the plate oracle (the key register is gone) and scope the head oracle away from the accepted
   More reprint; record what stays red.

## Progress
- 2026-12-08: the plate test's key assertion proved to be stale against `2dc94ab4`, and `_register`
  (the function it exercised) was still in `flow/exhibit.py` unreferenced — deleted. The head oracle
  counted the accepted More reprint, so it is scoped to the head. The real day then showed the coda
  past the foot on two pages; `page_end` now refuses it with a reason. 30-word case green; the
  80-word case still fails on the More band's over-tall row (GAP-09).

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/composition-engine-gaps.md` GAP-09 (two new rows: the More row's line cap, the cover rule)

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| no page of the real night puts a coda past the foot | a census of `y_px + h_px > height_px - margin_bottom_px` over `compose()` on `live-2026-11-16-desks`, both frames | before: phone 3 parts past (cover rule 19, codas 14 and 5). after: phone 1 (cover rule), A4 0 codas past; codas still print 8 (phone) and 7 (A4) of 10 and 10 offered, and 3 (A4) + 2 (phone) are refused with `page_end.coda_refused` | the cover rule and the More band are recorded, not fixed |
| a coda that fits still prints | `uv run pytest backend/tests/test_curated_lead_continuation.py -q` (30/20 case) | 2 passed, 1 failed (80/45, the More band) | the 80/45 case needs `more-row-title`'s line cap |
| the plate oracle asserts what a plate promises | the same file, plate node | passes: 3 pictures, one page, badges 1-3, each the lead's own | the reader's rendering of the plate was not re-photographed |
| the guard changes no staged page of either frame | `uv run python /tmp/census_staged.py` on `review.read_house_bundles()`, once with the guard and once at HEAD | identical both ways: `[('picture','card',446,350,12)]` on phone p17 of two days, nothing on A4 | the staged census reads the bundles a command writes, not the reader's DOM |
| a suite run is not evidence while another job holds the corpus | `git stash push` + the same node alone, corpus present | `[a4]` passes, `[phone]` fails on the pre-existing card overflow; the earlier `[a4]` red was a run that overlapped a job which had renamed `harness-local/corpus` | the lesson is captured (`af00cfbb`), not yet in a doc |
| dead code left by `2dc94ab4` is gone | `grep -n "_register" backend/app/curated/flow/exhibit.py` | no match; `ruff check backend/` clean | no other dead helper was searched for |

## Blockers
- The 80-word case needs the owner's number for how many lines a More row's title may take.
- `test_curated_exhibit_corpus.py::test_no_staged_page_prints_past_its_frame[phone]` stays red on a
  `card` picture 12 px past the folio (two days, page 17). Pre-existing, recorded in GAP-09, and its
  own lane: the card offer, not the page-end coda.

## Terminal Status
- **Current state:** coda refusal landed; plate and 30-word oracles green; 80/45 recorded.
- **Next action:** the More row's line cap, as a style row, once the number is chosen.
- **PR:** none yet
- **Merge commit:** —

## Verification

``` bash
uv run pytest backend/tests/test_curated_lead_continuation.py -q
make verify-fast
```
