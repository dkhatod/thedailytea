---
id: TASK-DK0525
title: "IV1: the paper composes, the gate completes, and no visible defect prints"
owner: "Dhruv Khatod"
branch: "lane/iv1"
base: "e53278125a3970573a6bcaa868d16e17d8d5666c"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "foundation"
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

`make verify-fast` completes green on the integration tip, `make warm-compose` composes the real
nights, and the four visible defects a reader sees on 1 Dec (A4 and phone) are gone, each with a
red-first test: the page end's crash, two slow suites, the pre-existing style red, about a hundred
static errors, the plate of words, the empty exhibit cell, the coda overprint and the empty More page.

## Non-goals

No allocator or page-policy change (More's supply, band rationing, section caps), no floor-policy
change, no reader-side drawing edits (`frontend/lib/curated`), no `_PageState`/`open_page`/`_place`/
final `Page` desk assignment (NW1's reserve), no PG3 desks/plate files, no new CLI flag for the
fixture night, and no full-verification claim from this lane.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** the four visible defects come from three distinct causes: a lead
  picture that is the publisher's own words (p10), a file the shooter does not hold plus the reader's
  stated plate (p6), and two placement/fill findings (p5, p22). The two "hangs" are volume, not a loop
  (87 full book composes per day-frame; measured). Read that way because the pixels and the profiler
  said so, not the brief's wording.
- **Questions asked:** ownership of `feature_page`/`wall` (YT2), `page_parts` and the pour (NW1),
  the desk/plate files (PG3), the reader (FD1b), and whether the `worded_banner` classifier may land.
  Answers: owner deltas only; shape and metric slices were granted with exact surfaces; the classifier
  is held.
- **Beyond the ask:** the gate stops lying (root-scope static checks, one edge rule in the contracts,
  metric types that state fractions), and each base red is proved at the base before any fix.
- **Raw material:** the real nights' composed plans (`page_png` bundles), the 1 Dec A4/phone PNGs at
  100 %, `/tmp/iv1-pyrefly2.log`, the profile of one day, the corpus facts of the two named items.
- **Method and tools:** red-first tests, structural plan diffs (byte-identical bundle as the
  no-change proof), caller traces before widening a type, `harness` captures for each failure and
  lesson, records in `harness-local/agent-workflow/evidence/foundation/`.
- **Independent proof:** the composed 1 Dec bundle before/after (0 diffs for the typing slices), 129
  focused tests on the exact revision, root `pyrefly check backend/app` 0, `lint-imports` 13/0, root
  ruff over all changed files, and the five named base reds staying visibly red.
- **Rewritten ask:** make the real nights compose and the gate mean something, fixing each red where
  its cause lives, reusing the rules already stated, and refusing to call a page fixed that has not
  been looked at.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan
1. Item 1 (crash) alone: the edge rule moves to the contracts, both layers reuse it.
2. Item 3 (type-floor data + the isolation question) and item 4 (static errors), file by file.
3. Items 2 (the two slow suites), 5 (p10/p6/p5/p22 with owner deltas), 6 (fixture night).

## Progress
- 2 Dec: base e5327812. Crash named (live-2026-11-16, item ebf0f36f, printed_end 11), 122 static
  errors, both slow suites reproduced, four defects seen at 100 %.
- 2 Dec: landed 911722f0 → 12e94407 (the page end's tail keeps the body's edge rule).
- 2 Dec: landed 407a482a (three type cells clear the printer's floor) and 03f81b35 (backend/app 25 → 0,
  shape identity both ways, fractional metrics, the proof sheet's own weights).
- 2 Dec — **IV2, successor to 7ae87c36 (actual turn limit), same task, not resumed or duplicated** — from
  HANDOFF-IV1-LIMIT: finished and committed the fixture night (b33bc36a: `tests/curated_fixture/night.py`
  + 10 tests; all 8 editions compose in 1.37 s, `days-reading` page 1 draws 1/1 picture, 0 broken,
  3.82 s a4 / 3.77 s phone; synthetic stand-ins, never print evidence); reviewed and fixed the blurb
  cache (806190d5: length-prefixed key fields so title/brief/deck/paragraph boundaries cannot alias,
  and `more_pool` refuses a cache made for another threshold; 4 new tests, 3 red first); fixed the
  coda overprint at the existing page-end placement (b376ff79: the calm field begins below the page's
  deepest ink and stays out where it cannot fit; red first, 1 Dec a4 p5 tail (261,982) over body
  (947-1001) → (414,941) under the mark; before/after PNGs at 100 %; the phone-credit baseline red
  also passes).
- 2 Dec — cache measured at its real consumer (`book.compose`, desk plan `live-2026-11-16`, a4 3 pairs,
  phone 2 pairs): a4 15.00 → 12.77 s, phone 22.93 → 19.46 s, 75 distinct reads vs 19,875/35,775,
  whole plan JSON identical. The 14 % claim reproduces as 15.9 % on the day's two frames.
  **Gap found, not fixed:** `book.compose`'s non-desk `run` branch calls `_compose_at` without
  `words=more_words`, so a plan with desks off gets no cache (93,445 asks both ways, no speedup); the
  one-line fix needs the PG3 book.py window. The suites that stay slow compose desks-off fixture plans.
- 2 Dec — NW1 phone-cut reconstruction (do not trust `printed_bodies`): on `day-2026-12-01`, the plan's
  printed text is the cleaned body up to the frame's cut, ending at a sentence; the frames'
  `end_block`s equal a4's (`cut_ends`); and the cut indices are **cleaned** indices — for
  `2aee650a` raw payload[9] is the standfirst `Microplastics in household dust` while cleaned[9] is
  the paragraph the print ends in, so a raw-index cut would land 10 blocks early. `printed_words`
  counts body primitives only, so it undercounts the same item's head/deck words (fc076b69 468 vs
  490 in the plan's primitives). No truncation found on this day; report, not a fixed claim.
- 2 Dec — pairing/readpage assertions checked against the accepted page-end band: the "foreign" ids on
  a body page carry `preview:band:<id>` groups (the More band, D172), and the "More repeats" ids appear
  only as `more:number:news:<id>` / `more:desk:news` rundown rows plus the cut reads that continue in
  More. Both are test expectations that predate the band/continuation, not product defects; their
  files are not this lane's to edit.

## Recall
### 2026-12-02T14:27:55+00:00 composition: RULE-006
### 2026-12-02T14:27:55+00:00 api: none
### 2026-12-02T14:27:55+00:00 plugins: none
### 2026-12-02T14:27:55+00:00 schema: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Unlanded on `lane/iv1`, ahead of integrated 03f81b35: `3bd76493` (task), `69dd916f` (ten Q2 test
  files state their types), `b8e7d5f2` (IV1's blurb cache), `b33bc36a` (the fixture night draws its
  own pictures), `806190d5` (the blurb key is fields, and the threshold is refused when it differs),
  `b376ff79` (the read's coda begins below the page's deepest ink).
- Shots at 100 %: `harness-local/agent-workflow/evidence/foundation/iv2-shots/before|after/a4/page-05.png`
  (1 Dec a4 p5, before the overprint and after it).

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The fixture night draws its own picture, deterministically, named for the shooter | `uv run pytest backend/tests/test_curated_fixture_night.py -q`; `night.render(pages="1", frame="a4")` | 10 passed in 6.2 s; report `pictures 1 printed 1 broken 0 missing []`; all 8 editions compose 1.37 s; 3 stand-ins materialise 0.05 s | a corpus night's speed; how real art prints (stand-ins are synthetic) |
| A blurb verdict cannot cross a field boundary or another threshold | `uv run pytest backend/tests/test_curated_page_end.py -q` | 18 passed; 3 of the new 4 red at b33bc36a: no guard, `AA\0BB` alias, paragraph-boundary alias | a mutable facts model (the contract is frozen, and a test states it) |
| The cache preserves the page exactly and reads each material once | `book.compose` on `live-2026-11-16`, cache on vs off, whole plan JSON compared | 75 distinct `blurb_of` calls vs 19,875 (a4) / 35,775 (phone); plan JSON equal; a4 15.00→12.77 s (3 pairs), phone 22.93→19.46 s (2 pairs) | plans whose desks are off: the non-desk `run` branch never passes `words` (report) |
| The 1 Dec a4 p5 coda no longer overprints | `uv run python scripts/page_png.py --day 2026-12-01 --pages 5 --frames a4` before/after; new page-end test | red at b8e7d5f2 (tail 982-999 over body 947-1001); after: 0 tail/body overlaps on a4 and phone, tail at (414,941) under the mark; shots at 100 % | the whole paper's look on every night; only p5's geometry was judged |
| The pre-existing reds are not caused by this lane | the six release/pairing reds run with `page_end.py` at b8e7d5f2 | all six fail identically at b8e7d5f2 page_end | the other reds were not re-run at b8e7d5f2 in this successor session (they were proved red earlier by IV1) |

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
- **The size gate fails on this lane's unlanded perf commit.** `uv run python scripts/check_sizes.py` exits 1:
  `backend/app/curated/flow/book.py: 708 lines, budget 700`. `03f81b35` and `b8e7d5f2^` both have 699; the
  cache's threading (`MoreWords` creation, the `_compose_at` parameter and the drawer argument) adds 9 net
  lines. The minimum semantic threading is +3 lines (a one-line `page_end` factory, the parameter, the
  argument), so the file cannot get under 700 without extracting a responsibility from `book.py` — a PG3
  file and a design decision, not this lane's to take unilaterally. `make verify-fast` runs `check_sizes`,
  so no promotion is possible until this is ruled on.
- One line in `backend/app/curated/flow/book.py` (the non-desk `run` branch's `_compose_at` call should pass
  `words=more_words`) needs the same PG3 ownership window; without it the cache is inert for desks-off plans.
  No correctness effect; performance only (and it adds a line, so it rides with the size decision).
- The four unlisted pre-existing reds (`compose_plans` fit law, `release_page` numeral/art,
  `release_page_port` ×2) fail identically with `page_end.py` at b8e7d5f2, so they are not this lane's;
  the manager's "eight" list needs these four added (and phonecredit removed).

## Terminal Status
- **Current state:** IN_PROGRESS. Six unlanded commits on `lane/iv1`; tip `b376ff79`; tree clean apart
  from this task file. Fixture, cache review, coda overprint and the NW1/pairing diagnostics are done;
  scoped checks below are green except the pre-existing reds named in Blockers.
- **Next action:** manager scoped GO, then run the authorised full gate on the final tip and land;
  inside the same GO, the `book.py` non-desk `words=` line if the PG3 window is open.
- **PR:** not opened (no GO yet).
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```
