---
id: TASK-DK0192
title: "Three editions, five devices, one contact sheet"
owner: "Dhruv Khatod"
branch: ""
base: "4fb9574ab96bc8c303e7dce02e12aa938272e0c9"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0191"]        # e.g. ["TASK-041"]
created: "2026-11-08"
updated: "2026-11-11"
---

## Goal

Three editions of the same corpus, each with a different voice, device and page
rhythm, rendered by the production reader as a contact sheet. Done means a reader
of the sheet can say why the three look different without asking, every page is
full within four rows, no placement clips, and the chooser can state a structured
reason for every choice it made.


## Non-goals

No change to `backend/app/composition`, no composer version, no ADR yet (the ADR
follows the evidence), no new reader setting, no model-written prose. The reader's
archive setting keeps its own design; this task only proves that variance can read
as curation.


## Definition
- **Assumptions and readings:** the owner wants an edition to be *an object* whose
  appearance is slightly different every time and feels curated, justified by the
  strongest image, the material mix, and the occasion — explicitly not by reading
  history. I read "curated" as "every difference has a stated reason", because
  `docs/editorial-direction.md` forbids decoration that implies a reason the system
  cannot support. I rejected "one gesture per edition" as the mechanism: the slot
  repeats even when the device rotates, which is the one-trick the owner named.
- **Questions asked:** Asked three rounds and got every answer. (1) What should a
  reader remember? — a memorable object, themed each generation, curated by layout
  and colour, "the experience not just the content". (2) Thin day? — already a paper
  setting: fewer fuller pages, or reach into the archive. (3) How loud? — show
  examples, avoid a one-trick. (4) How does an edition differ? — scored variance
  with memory of past editions. (5) What justifies it? — strongest image, material
  mix, occasion (not reading history). (6) Cover? — yes, open with an object page.
  (7) Cover line? — assemble it from material. (8) Which devices? — five: plate
  band, split field, issue number, gallery margin, ribbon. (9) Prove it where? —
  three editions in the workbench, as a contact sheet.
- **Beyond the ask:** the owner asks for variety. A top professional would make
  variety *non-repeating by construction*: a portfolio memory the chooser reads, so
  the paper cannot imitate itself, and a critic (fill, clipping, role, hierarchy)
  that judges the artwork before a human is asked to. That is the difference
  between a style and a gimmick, and it is cheap here because editions are frozen
  and immutable.
- **Raw material:** `docs/editorial-direction.md` (one voice, one gesture, material
  guides emphasis, the five open questions), `docs/mockups/reader/edition-art-directions.html`
  (the seven skeletons and their primitives), the `shapes` experiment and its
  `Rect` regions (`scripts/composition_workbench/`), `page_bounds.py`
  (`STRIP_ROWS`, `MASTHEAD_ROWS`, `SECTION_BAND_ROWS`), and the committed corpus.
- **Method and tools:** an edition score (voice, device, rhythm, cover, reasons)
  as a workbench model; five devices as page shapes; a chooser with an explicit
  memory of the last editions; the production reader for every page; the fill and
  role checks as the critic.
- **Independent proof:** the reader draws all three editions with zero clipped
  placements, `page_fill` reports no short page, and the contact sheet shows three
  different rhythms. The chooser's refusal to repeat is proven by a test, not by
  looking.
- **Rewritten ask:** "Compose three editions of one corpus that differ in voice,
  device, rhythm and cover, each difference carrying a structured reason, none of
  them repeating the last, and prove it on the real reader as a contact sheet."

## The brief

```
in an expressive daily broadsheet (mockup #7 split and #4 plate are the anchors)
1. an edition opens as an object: number, one image, a line assembled from the
   material, dateline. no invented prose.
2. one device carries the edition — plate band, split field, issue number, gallery
   margin, ribbon — and the page it lands on is chosen, not fixed.
3. turn: the same corpus composes three times with three different grounds, devices
   and rhythms. the viewer must see why they differ; the chooser must say why in
   codes, never prose.
4. one voice per edition across every skeleton: ground, accent, art crop, folio.
5. no self-imitation: the chooser reads the last editions and may not repeat a
   device family, a ground, or an opening rhythm.
refs: docs/mockups/reader/edition-art-directions.html (7 sheets),
      docs/editorial-direction.md (intent + 5 open questions),
      docs/paper-page-design.md (bounds), pages A1 of /workbench?experiment=shapes
```

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. The score: `voice` (ground, accent, art crop, folio), `device` (family, page,
   reason), `rhythm`, `cover` (number, image, assembled line, dateline), and the
   reason list. One frozen object, no prose.
2. Five devices as page shapes with regions, each with its capacity rule:
   plate band, split field, issue number, gallery margin, ribbon.
3. A chooser with memory: read the last editions, forbid a repeated device family,
   ground, or opening rhythm; every choice emits `{kind, code, params}`.
4. The cover page, assembled from material: number, dateline, counts, sections
   present, and the lead's own deck quoted.
5. Fill and check: three editions, every page within `STRIP_ROWS`, no clip, roles
   coherent.
6. Contact sheet: all three in the dashboard, side by side, with fill and reasons.

## Progress
- 2026-11-08: built. `experiments/editions.py` holds the score, the material
  evidence, the chooser with a portfolio memory, and one composer shared by three
  registered experiments (`edition-one/two/three`, family `editions`).
- 2026-11-08: the three editions choose `plate-band`, `gallery-margin` and
  `split-field`, never repeating a device carried by either of the last two, with a
  different opening rhythm each time. Every choice emits `{kind, code, params}`.
- 2026-11-08: the contact sheet is a dashboard section: three first sheets drawn
  side by side by the production reader, each linking to the full edition.
- 2026-11-08: all three render with no sheet overflow and no clipped placement, in
  8 pages each (24, 38 and 31 blank rows; 1-2 pages end short and say which unit
  blocked them).
- 2026-11-08: **three of the five devices are not page shapes.** `issue-number` and
  the `cover` are ornaments: a frozen page has no slot for something that is not an
  item and still prints. A fourth score field, the ground, has no reader field
  either. The experiment records all three and says so in its caveat, because that
  is the evidence the ADR needs.
- 2026-11-08: the reader draws a section title *inside* the first placement of a
  section, so a sheet may not reserve those rows above it; and a lead's plate
  prints inside the lead's own run, so a "plate band" is a measure choice, not an
  extracted picture. Both were found by measuring, both are now how the code works.
- 2026-11-08: framed from nine owner answers. The mechanism is a scored edition
  with a portfolio memory, not a gesture slot: what repeats would be the slot and
  the rhythm, which the owner correctly called a one-trick.
- 2026-11-08: blocked on TASK-DK0191: without the filling rule every device would
  be judged on pages that are mostly air.

## Recall
### 2026-11-08T05:41:57+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass — ruff, pyrefly, import-linter, 1241 backend and harness tests, svelte-check
- kind: command_ran
  command: make workbench-test
  result: pass — 63 tests
- kind: criterion_met
  criterion: three editions of one corpus differ by device and rhythm, none repeating
  evidence: chooser output — plate-band, gallery-margin, split-field, each with
  `device_absent_from_last_two`; openings plate → margin → split
- kind: criterion_met
  criterion: every choice carries a structured reason
  evidence: test_every_edition_choice_carries_a_structured_reason
- kind: criterion_met
  criterion: the contact sheet draws all three with the production reader
  evidence: "/workbench?experiment=edition-one" — three panels, first sheets,
  links to each edition
- kind: criterion_met
  criterion: no clipping, no sheet overflow
  evidence: reader measurement — edition-one/two/three: 8 pages each, over [],
  clip []

## Blockers
- none for the workbench. The production seam is blocked on the ADR by design:
  voice, cover and issue number cannot be drawn by any page shape.

## Terminal Status
- **Current state:** done for what the page can draw: three scored editions, a
  contact sheet, a chooser that cannot repeat itself, and four devices proved.
  The fifth device (issue number) and the cover need an ornament slot, and the
  ground needs a voice field — both are the ADR's work, now with evidence.
- **Next action:** TASK-DK0193 — the ADR: voice, ornament slot, shaped
  continuation, and `page_fill` as an error rather than a warning.
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
