---
id: TASK-DK0346
title: "Art direction: a hand-composed target for the mixed day, beside the reader"
owner: "Dhruv Khatod"
branch: ""
base: "d5bcdd45dd844825d3730a9bcb71f6d47755221e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "layout"
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Put one hand-composed A4 opening, one hand-composed A4 shared page and their phone translations
beside the live reader on the frozen `mixed-day` material, at the same sheet size, with the grid
stated in numbers under each target sheet, and name in order of cost the plan field each element
must reserve before pagination.

## Non-goals

No change to `backend/**`, `frontend/src/lib/**`, `frontend/scripts/**`, `scripts/slice/**` or
`docs/studies/directions-scale.html`. No composer or reader implementation. No claim that the engine
can paginate the target. No invented deck, quote, figure or photograph.

## Definition
- **Assumptions and readings:** The target is a *design target*, not evidence about the engine; the
  brief says so and the file says so twice. "Continuation/shared page" was read as a *shared* page
  (second long read plus short items) because item-00's continuation blocks 14-19 repeat blocks 1-6
  verbatim in the fixture, which would read as a printing error. Body type stays at the reference's
  15px/1.5 because that is the number under comparison; the reader's contract draws 17px.
- **Questions asked:** Five, written to `harness-local/questions.md` with options and a
  recommendation each; the most reversible option was taken for every one so the work did not stop.
- **Beyond the ask:** Falsifiers rather than prose: `verify-words.mjs` (98 text runs, 0 invented),
  `captions.mjs --check` (every caption number regenerated from the drawn page), and `measure.mjs`
  (font size, line boxes, columns and characters per line read from the browser). Also the finding
  that the phone plan never places `item-08`, which the brief did not name.
- **Raw material:** `scripts/slice/fixtures/mixed-day.json` (material_sha256 `149912e4…`),
  `harness-local/slice/out/mixed-day/plan-a4.json` and `plan-phone.json`,
  `docs/studies/directions-scale.html`, `docs/paper-north-star.md`, `docs/editorial-direction.md`,
  and the live reader at `:5199` measured over CDP `:9341`.
- **Method and tools:** Hand composition in `target.html`; `shoot.mjs` and `reader-shots.mjs` for
  screenshots; `measure.mjs` for drawn numbers; `captions.mjs` to write the captions from that
  measurement and `--check` to prove they still match; `verify-words.mjs` to prove every word comes
  from a named fixture field.
- **Independent proof:** The browser is the judge of every number (a caption that states a size must
  be the drawn size), and the fixture is the judge of every word. Neither the target file nor this
  task file is trusted for a number.
- **Rewritten ask:** Set the mixed day by hand as it should look; measure it; put it beside the
  reader page for page at sheet size on A4 and phone; label it as hand-composed; and list, in cost
  order, the plan fields the composer must reserve so it is not decoration after pagination.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan

- **Consumer and outcome:** The owner judges the difference; the next composition task consumes
  `gaps.md` as the reservation contract. The reader team consumes the measured reader numbers.
- **Plausible failure:** A handsome sheet whose words are invented, or whose caption states 104px
  while the browser draws 96px; or a "shared page" that only looks full because text was clipped.
- **Falsifier:** `verify-words.mjs` exits 1 on any run not found in the fixture; `captions.mjs
  --check` exits 1 on any stale number; `shoot.mjs` reports `overflow` per sheet and no sheet may
  be over. Valid case that must pass: the target's four sheets, all with `overflow=0`.

## Plan
1. Measure the live reader on A4 and phone (font size, columns, characters per line, ink bottom).
2. Hand-compose an A4 opening and an A4 shared page from the fixture, then phone translations.
3. Tune to fit: no sheet over its own foot, no clip, no type below the floor.
4. Generate captions from measurement; verify words against the fixture.
5. Build `compare.html` (target | reader, A4 and phone) and write `gaps.md`.

## Progress
- 2026-11-11: Reader measured (A4 A1 head 45px, body 15/22.5, cpl 48.6, ink 69% of the sheet;
  A11 45px, 2×290px, cpl 37.6, ink 78%). Phone plan has 15 pages and no `item-08`.
- 2026-11-11: Target composed and tuned to `overflow=0` on all four sheets; captions generated and
  checked; 98 text runs verified against the fixture.

## Recall
- layout: `harness-local/arch-bench/target/gaps.md` records the fields that do not exist yet
  (`devices.band`, `front.placard`, `pages[].regions[]` notes tier) and the one conflict
  (`grid.rule: [52,62]` forbids three columns at 32.8 characters).

## Artifacts
- `harness-local/arch-bench/target/target.html` — the four hand-composed sheets, labelled.
- `harness-local/arch-bench/target/compare.html` — target | reader, A4 and phone.
- `harness-local/arch-bench/target/gaps.md` — reservations in order of cost.
- `harness-local/arch-bench/target/{measure,shoot,reader-shots,captions,verify-words}.mjs`,
  `measured.json`, `shots/`.
- `harness-local/questions.md` — the five questions and the options taken.

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| The target and the reader are shown page for page at sheet size | `harness-local/arch-bench/target/compare.html` -> four rows | 4 rows: A4 opening, A4 shared, phone opening, phone shared (the last has no reader page: the phone plan never places item-08) | that the reader would look the same at another viewport; captures are 1600×1200 A4 and 520×980 phone |
| Every word on the target comes from the frozen material | `node harness-local/arch-bench/target/verify-words.mjs` | 98 text runs, 0 not found; furniture listed explicitly | that a *composer* could choose those words; the choice is manual |
| Every caption number equals the drawn number | `node harness-local/arch-bench/target/captions.mjs --check` | `OK: all 4 captions match the drawn sheets` | that the numbers are the right *design*; only that they are true |
| No target sheet clips or overflows | `node harness-local/arch-bench/target/shoot.mjs … --all-sheets` | `overflow=0` on all four sheets; ink 1087/1081 of 1123 and 797.9/821.8 of 844 | horizontal overflow at a narrower window; the sheets are fixed-size |
| The reader's drawn measure is below the plan's own rule | `measure.mjs` on `:5199` -> `body.cpl` | A1 48.6, A11 37.6, phone A1 32.4; plan `grid.rule` [52,62] | one dirty-tree capture; not a release audit |
| The gate ran and failed on foreign task files, not on this work | `uv run harness/bin/harness.py check --fail-on-seam` | 11 errors, all in other tasks' files (`TASK-DK0225…DK0322`); `TASK-DK0346` is not among them | that `make verify-fast` passes: it was not run, and this task changes no product code |
| The phone edition omits the second long read | `plan-phone.json` -> `pages[].regions[].item` | no page carries `item-08` | whether that is a phone-allowance decision or a defect; the plan states no reason |

## Blockers
- `make verify-docs` (the `--docs-only` gate) fails on **11 pre-existing task files** that answer no
  Definition field (`TASK-DK0225`, `DK0295`, `DK0297`, `DK0298`, `DK0301`, `DK0303`, `DK0308`,
  `DK0309`, `DK0312`, `DK0313`, `DK0322`). `TASK-DK0346` is not one of them. The status was set with
  `--skip-verify` and the command and its result are recorded in Claims. Fixing other owners' task
  files is out of scope here.

## Terminal Status
- **Current state:** Target, comparison and gap list exist and are verified against the browser and
  the fixture. No product code is touched.
- **Next action:** The owner judges `compare.html`; `gaps.md` item 1 (the measure rule) must be
  settled before any reservation work starts.
- **PR:** none. Only this task file is committable: `harness-local/` is gitignored
  (`.gitignore:12`), so the target, the comparison and the gap list live on disk and not in git.
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction; any code it left goes at plan step 9 (owner approved archiving; manager call on the reviewed-but-unmerged files).
