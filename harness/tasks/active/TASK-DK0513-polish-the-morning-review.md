---
id: TASK-DK0513
title: "Polish the morning review into a gallery opening"
owner: "Dhruv Khatod"
branch: "lane/morning-review-polish"
base: "5c42760099e8e63b9ec4e1609bdc1fa7afdd985d"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

Done means the morning review opens like a gallery opening: one truth line, each A4 spread as the hero at native pixels, two calm marks with reasons folded away, a one-key BEFORE/AFTER comparison, house type and palette, and a phone view that works by thumb. Static and served pages keep the marks JSON contract and the 05:30 build interface; real 29 and 30 November mornings at 1600 px and 390 px, a timed five-spread pass and focused tests judge it.

## Non-goals

No backend, frontend, style, reel, launchd or DB edit. No new dependency. No change to the marks JSON shape, sealed-prediction rule or `review.build(morning, reel_dir, root, words)` interface. No verify-fast or verify-full in this lane.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** One spread is two consecutive A4 pages; BEFORE means the same sections on the prior reel day. A native click opens an exact 794×1123 viewer. No data row for edition state or a merge sentence was found in the reel, so DESIGN asks for its source; the mock uses the handoff line and labels it as proposed.
- **Questions asked:** DESIGN asks for the source of truth for the state/change line and the rule for mixed-section BEFORE pages; no ruling yet. KICKOFF is skipped: the brief names the outcome, files, base, exits and hard target.
- **Beyond the ask:** Make the review itself the gallery wall: one exhibition label per morning, no tool chrome, and a native-size plate viewer so the art is never judged as a thumbnail.
- **Raw material:** THE-PAINTING.md §VISUAL SELF-REVIEW, BRIEF.md, RULING-EVIDENCE.md, `REVIEW-FINAL-2026-11-29.png`, the live 29 Nov page at 100%, the nightly reel for 28–29 Nov, `words.json`, `tokens.json`, `build.py`, `serve.py`, `marks.py` and their tests.
- **Method and tools:** Stdlib Python rendering and `http.server`, real reel PNG crops, native CSS and radio toggles, agent-browser at 100%, focused unittest/ruff/pyrefly/check_sizes, three hostile visual passes.
- **Independent proof:** Before/after 100% PNGs on real mornings, a timed browser pass, focused tests of the touched modules and unchanged marks round-trip, plus the hostile proofreader pass. No self-grade.
- **Rewritten ask:** Turn the existing instrument into the gallery the paper deserves: real morning data, hero spreads, calm marks, yesterday beside today, house type, phone support, same marks JSON and build interface.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The owner opens one morning and marks five spreads in under 90 seconds; later consumers read the same append-only marks JSON.
- **Plausible failure:** The truth line guesses state, BEFORE shows the wrong day or section, a plate is upscaled, sub-12px type returns with the micro-notes, or marks stop writing.
- **Falsifier:** Assert state/change values come from their named source; assert each BEFORE page belongs to the prior day's mapped section; scan every CSS font size and native image width; run the unchanged serve POST round-trip.

## Plan
1. Hand over DESIGN with a 100% mock beside the live page and the open data-source question; stop for the ruling.
2. Build only the approved change: builder layout and page crops, server/static behaviour, focused tests.
3. Record EVIDENCE with real-morning 100% shots, timing, focused checks, claims and cleanup.

## Progress
- 2026-11-30: Task created; mock and current page viewed at 100%; no product edit before the DESIGN ruling.
- 2026-11-30: DESIGN packet, 100% side-by-side mock, three-pass self-review and EXIT-DESIGN written; base-data verifier `checks=8 failures=0`; awaiting manager rulings Q1–Q3.
- 2026-11-30: Manager approved with three changes and Q1–Q3 rulings. Red tests written first (10 failures/1 error), then gallery renderer, builder, font route and phone fixes. 24 focused tests pass; ruff/format/pyrefly/check_sizes clean. EVIDENCE with real 29 Nov desktop/phone shots, viewer, static, BEFORE positive control and 311 ms five-spread pass; 30 Nov has no reel.

## Recall
### 2026-11-30T09:48:38+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008
### 2026-11-30T09:48:38+00:00 testing: RULE-015, RULE-014, RULE-012, RULE-007, RULE-005
### 2026-11-30T09:48:38+00:00 rendering: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Worktree `/Users/dkat/Documents/cs/thedailytea-wt/morning-review-polish`, branch `lane/morning-review-polish`, base `5c427600`.
- Evidence `harness-local/agent-workflow/evidence/morning-review-polish/`: `DESIGN.md`, `EXIT-DESIGN.md`, `SELF-REVIEW.md`, `EVIDENCE.md`, `mock/DESIGN-SIDE-BY-SIDE-1600.png`, `review-shots/` (desktop/phone/static/viewer/BEFORE/marks), `built/` (real 29 Nov page and crops).
- Product files: `scripts/morning_review/gallery.py` (new), `build.py`, `serve.py`, `README.md`, `scripts/tests/test_morning_review_gallery.py` (new), `scripts/tests/test_morning_review_serve.py`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The current page is a tool, not a gallery: fixed 1852px sheet, 10px captions, gold micro-notes under every spread. | 100% crops of the live 29 Nov page and the manager mock | one sheet overflows a 1600px viewport; font sizes 10/11px | No claim about a phone viewport at design time. |
| The built page fits the whole spread at 1600px without upscaling. | agent-browser eval + `review-shots/2026-11-29-desktop-1600.png` | `bodyW=1600`, plate 572.7×810 from 794×1123, bottom 929px, spread 1536px (96%), minFont 12 | No claim for a 30 Nov page. |
| Phone shows one spread per screen with thumb-reachable marks. | agent-browser at 390×844 + `review-shots/2026-11-29-phone-390*.png` | exhibit 358px, plate 358px, marks at y=779–844, swipe to exhibit 02 | Human thumb comfort is unmeasured. |
| BEFORE shows real yesterday pages and the click opens exact 100%. | click `view-before-1`, viewer eval, crop hashes | caption `BEFORE · 28 Nov · Page 1`; hashes `ba60b7e0…` vs `d580646e…`; viewer 794×1123 | No claim for a day without a prior reel. |
| Marks stay backward-compatible and predictions open only on submit. | unchanged serve POST tests + five live PRINT clicks | 24 tests OK; latest marks JSON 5 print rows; response shows agree/disagree; GET had no scores | Owner's real marking judgement is unmeasured. |
| Truth line uses the manager state row and derived change sentence. | `status.json`, `data/2026-11-29.json` | `BEFORE EDITION 1`, `no hard-coding, the art director's loop`, 8-char sha with full title | Sentence quality with no prior-day sha is poor; manager note can override. |
| Static and served pages both work. | `file://` static eval + served GET | static 0 forms, 3 fonts, working toggle; served fonts 200 after fix | No browser beyond agent-browser Chromium. |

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
- 30 Nov reel/corpus day absent at EVIDENCE time; only 28/29 Nov are proved. Manager may supply the 05:30 output for a later proof.
- Change sentence is thin because no prior-day facts file exists; manager `note` overrides it.

## Terminal Status
- **Current state:** EVIDENCE exit delivered; awaiting manager ruling. No verify-fast/full in this lane.
- **Next action:** Manager reviews the 100% frames, then lands the committed sha into the live nightly worktree.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
uv run python -m unittest discover -s scripts/tests -p 'test_morning_review_*.py'   # 24 pass, 4.1 s
uv run ruff check scripts/morning_review scripts/tests/test_morning_review_*.py      # all checks passed
uv run ruff format --check scripts/morning_review scripts/tests/test_morning_review_*.py # 7 files formatted
uv run pyrefly check scripts/morning_review scripts/tests/test_morning_review_*.py   # 0 errors
uv run python scripts/check_sizes.py                                                # 0 problems
```
