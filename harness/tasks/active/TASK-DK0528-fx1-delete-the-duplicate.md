---
id: TASK-DK0528
title: "FX1: delete the duplicate contents also-today band; disable the broken More preview"
owner: "Dhruv Khatod"
branch: "lane/fx1"
base: "03f81b35edba027f482ef1751133ffa3687a4e08"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"
depends_on: []
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

The paper prints one `Also today` list (the cover's), never two: the contents page's duplicate
band is gone, with every row, label and test that existed only for it. The More list prints no
preview still inside a row: the number, title, minutes and length tier stay, the picture column
is given back to the headline, and no empty box is left. Both changes are proved red-first and
on the real reader at 100 % for day-2026-12-01-refetched.

## Non-goals

- The cover's `Also today` cast (`cover.py`, `cover-cast-*`, `cover.also_today`) — unchanged; the owner likes it.
- Redesigning More, the News body pages, the page-end `From More` band, or the cover.
- The queued page-6 News picture-band finding (QUEUED by the manager; not started).
- `flow/book.py`, `pour.py`, `sections.py`, `desk_forms.py`, `composition.py`, `section_exhibits.py` (PG3), `api/**`/cut-outs (FD1b), `wall.py`/`feature_page.py`/`sheet.py` (YT2), `frontend/**` (ED1).

## Definition
- **Assumptions and readings:** A: the "old variant" is the `contents:also` band that
  `furniture/contents_extras.py` built from `cover_cast` (`contents-also-head` + up to four
  `contents-also-row`s); the desk rows, the quiet line and the weights band are the main
  contents. B: "the news previews for other articles in more" are the item stills that the
  More rows print (`more-row-mid` 52 px, `more-row-large` 76 px) — the only preview-shaped
  element on pages 21-22; they are the right items and they draw, so the defect is what they
  look like at 100 %, not a broken fetch.
- **Questions asked:** none needed — the owner's two asks are specific, and the brief fixes
  the interpretation of each.
- **Beyond the ask:** A: also deleted the now-unused label and refreshed the furniture test
  that counted the band as room, so the fit ladder's own proof is honest. B: measured all five
  stills on both real nights, checked their `src` URLs live (all 200) and the warm-cache files,
  so the disable cannot be hiding a fetch bug; and proved the reclaimed column with coordinates
  instead of asserting "no picture".
- **Raw material:** the real plan of `day-2026-12-01-refetched` (`plan.json` written by
  `page_png.py`: the five picture primitives with item ids and boxes), the review shots
  `harness-local/review/edition-2026-12-02-live/a4/page-02.png` and `page-21..22.png`, the
  style rows (`blocks.json`, `covers.json`, `words.json`), the failing tests.
- **Method and tools:** red-first pytest (`-p no:randomly`), the real reader through
  `scripts/page_png.py` (A4 + phone), `ruff check`/`format --check`, `pyrefly check backend/app`,
  every heavy run under `memguard.sh 2000 <s>`.
- **Independent proof:** the plan's own census (no `contents:also` group, zero picture
  primitives on the More pages), the 100 % renders, and the tests that failed first and pass
  after (listed under Claims).
- **Rewritten ask:** delete the contents' second `Also today` band and everything that exists
  only for it, keeping the cover's; turn the More rows' preview stills off in the smallest
  honest way (keep number, title, minutes; reclaim the picture column), and pin both with tests.

## Budget
- Manager-set; this lane is two deletions plus their proof. No new module, no new dependency.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** the reader draws the contents page and the More pages; the
  contents carries one `Also today` (the cover's) and the More rows carry type only.
- **Plausible failure:** the band's removal leaves dead air or a stale label; the picture's
  removal leaves a 52/76 px hole or a silent empty box; a test still pins the old band; a
  style token exists only for the deleted rows.
- **Falsifier:** `test_contents_prints_the_desks_and_the_weights_but_no_also_today_band`
  (fails on the old tree: "also today" printed) and `test_a_more_row_prints_no_preview_picture`
  (fails on the old tree: a 76x51 picture at (99,406)); the real renders show the desk rows and
  weight bars still printing and the More rows' titles starting just past their numbers.

## Plan
1. Red test for A; delete the `contents:also` block from `contents_extras.extras`, the
   `contents-also-head`/`contents-also-row` style rows and the `contents.also_today` label;
   update the module docstring and the furniture test that counted the band as room.
2. Diagnose B on the real plan; red test; delete the picture primitive from `more-row-mid`
   and `more-row-large` and re-share their rows; replace the tests that pinned the previews.
3. Evidence: focused pytest, ruff, pyrefly, real A4 + phone renders into `harness-local/review/fx1/`.

## Progress
- 2026-12-02: A built red-first; contents page 2 A4 renders desks + weights only. The
  furniture fit test that expected a continuation page because of the band was re-pinned.
- 2026-12-02: B diagnosed (five stills, item ids and boxes recorded), red-first test added,
  the two style rows made type-only, three tests that pinned the previews replaced.
- 2026-12-02: `test_curated_page_compositions.py::test_only_the_composed_desk_s_pages_move` is
  red at HEAD (proved on a clean worktree at 03f81b35): the frozen baseline is stale, every
  page differs. Not touched.

## Recall
### 2026-12-02T16:24:33+00:00 composition: RULE-006
### 2026-12-02T16:24:40+00:00 layout: none

## Artifacts
- `backend/app/curated/flow/furniture/contents_extras.py` (the band deleted)
- `backend/app/curated/styles/magazine/covers.json` (`contents-also-head`, `contents-also-row`)
- `backend/app/curated/styles/magazine/words.json` (`contents.also_today`)
- `backend/app/curated/styles/magazine/blocks.json` (`more-row-mid`, `more-row-large`: picture removed)
- `backend/tests/test_curated_front.py`, `test_curated_furniture.py`, `test_curated_more.py`,
  `test_curated_more_marriage.py`
- shots: `harness-local/review/fx1/a4/page-02.png`, `a4/page-21.png`, `a4/page-22.png`,
  `phone/page-02.png`, `phone/page-37.png`, `phone/page-38.png`

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| The contents prints no second `Also today` and no `contents:also` group | `uv run pytest -q backend/tests/test_curated_front.py -p no:randomly` -> `test_contents_prints_the_desks_and_the_weights_but_no_also_today_band` | 13 passed; the real plan of page 2 carries groups `contents:list`, `contents:quiet`, `contents:weights`, `contents:weight` only | a different night might hit the `compact` branch and drop the weights (unchanged behaviour) |
| The desk rows and the weights band still print | same test (asserts `contents:list`, "How the day is weighted", the bars) + `a4/page-02.png` | desks 1-4 and four weight bars print at 100 % | the 2026-11-30 night was not re-rendered |
| The fit ladder's contents tests are honest after the band's deletion | `uv run pytest -q backend/tests/test_curated_furniture.py -p no:randomly` | 67 passed | the continuation rung is proved by the short-frame test, not by the weekend's default page |
| No More row prints a preview picture, and the row keeps its number, title and minutes | `uv run pytest -q backend/tests/test_curated_more.py -p no:randomly` -> `test_a_more_row_prints_no_preview_picture` | 22 passed; no `picture` primitive at either frame; "65 min" and the title print | a style sheet could add a picture back to a More row; no engine reason forbids it |
| The reclaimed column leaves no dead space | same test + `test_a_pictured_row_prints_no_empty_picture_box` (`test_curated_more_marriage.py`) | the title starts within 12 px past the number at A4 and phone; A4 page 21 rows 23-25 now wrap two lines, not three | the 52 px phone row's own x was measured for A4 and phone fixtures, not on the real phone night (shots verify it) |
| Every test that pinned the previews is replaced, not deleted silently | `uv run pytest -q backend/tests/test_curated_more_marriage.py -p no:randomly` | 24 passed (`test_the_length_tiers_print_type_only`, `test_a_pictured_row_prints_no_empty_picture_box` replace three old tests) | — |
| No dangling name for the deleted band | `grep -rn "contents-also\|contents:also\|contents\.also" backend frontend scripts docs` | only the new test's own assertion mentions `contents:also` | the stale `page_compositions_baseline.json` still holds `contents:also` entries (its oracle is already red at HEAD) |
| The changed Python lints and types | `uv run ruff check <files>`, `uv run ruff format --check <files>`, `uv run pyrefly check backend/app` | ruff clean, format clean, pyrefly 0 errors (154 suppressed) | not run: `make verify-fast`/`verify-full` (forbidden by the brief) |

## Blockers
- none

## Terminal Status
- **Current state:** both deletions are built, red-first, and green on their focused suites;
  real A4 and phone shots are in `harness-local/review/fx1/`. Not committed, per the brief.
- **Next action:** manager gates (`make verify-fast`/`--full`) and decides the follow-ups in the
  report: the now type-only length tier in `furniture/more.py` (6 lines, outside this grant),
  and the pre-existing reds named below.
- **PR:** none (the brief forbids one)
- **Merge commit:** none

## Verification

``` bash
# per the brief, the fast/full gate is the manager's; these are the lane's slices
uv run pytest -q backend/tests/test_curated_front.py backend/tests/test_curated_furniture.py \
  backend/tests/test_curated_more.py backend/tests/test_curated_more_marriage.py -p no:randomly
uv run ruff check <changed files>          # clean
uv run ruff format --check <changed files> # clean
uv run pyrefly check backend/app           # 0 errors
```
