---
id: TASK-DK0123
title: "Let the paper flow: allowance, quiet notes, two previews"
owner: "Dhruv Khatod"
branch: ""
base: "7f4444ca6eb4f47cd5cdb5f7a4e39164a4bdd920"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-02"
updated: "2026-11-11"
---

## Goal

A section's pages become an **allowance** measured in rows, so content flows and
a quiet section costs one line instead of a sheet. The paper's page count is
what its content needs, so printing never wastes a sheet. The settings preview
can answer both "what prints tomorrow" (Today) and "what is this section at its
fullest" (Fullest), with a fill reading that separates a quiet section from a
broken source.

`docs/paper-flow-design.md` is the accepted design. ADR-0047 records the rule.

## Non-goals

- Synthetic content in any preview. Every picture is real items.
- Automatic type scaling to fill a page.
- Per-section flow overrides; `overflow` is paper-level.
- New page sizes, grid changes, new looks, or a change to "Compose now".
- A page *floor* for readers who want a stable paper length (named as a later
  possibility in the design's risks).

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** make the fill reading a first-class part of the compose
  response, so "quiet vs broken" is answerable from data instead of by eye; and
  keep every cross-reference rule explicit, because sections point at each other
  (`from_sections`, contents blocks, briefs that name a page).
- **Raw material:** `docs/paper-flow-design.md` (accepted), `docs/composition.md`
  §9 and `docs/layout-and-rendering.md` §6 (the rule this reverses),
  `backend/app/composition/sheet.py` (`Cursor`, `Paper`, rows),
  `backend/app/composition/walk.py` (`_budget_of`, `_within`),
  `backend/app/composition/plan.py` (`_number_parts`, pointers),
  `backend/app/composition/arrange.py` (`pages_of`, `Section.pages`),
  `docs/extension-seams.md` §3 (page geometry and the dynamic-last rule are core
  facts, changed by ADR).
- **Method and tools:** test first at the page contract
  (`backend/tests/test_composition_layout.py`, `test_page_contract.py`): write
  the row-accounting case, the quiet-section case and the page-count case, watch
  them fail, then change the walk. `harness capture` every failure.
- **Independent proof:** a composed edition on a quiet day prints N sheets where
  N equals the pages its placements occupy, with no blank sheet; and
  `GET /editions/{id}` shows a quiet section's note plus the next section's
  content on the same page letter.
- **Rewritten ask:** make the page allowance a cap spent in rows, let content
  flow across sections, give a quiet section one line and no sheet, let overflow
  continue later when the reader asks, and add a Fullest preview with a fill
  reading — all recorded in ADR-0047.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
Slices follow `docs/paper-flow-design.md` §10. This task owns slices 1 and 2;
slices 3-5 become their own tasks when this gates.

1. ADR-0047 (proposed). No code in this step: the two source-of-truth rewrites
   land with the code that makes them true, so no doc describes behaviour that
   does not exist yet.
2. Composer R1/R2/R3/R6: allowance in rows from the section's start row, the
   next section continuing on the same page, a quiet section emitting one note
   placement, and `page_count` counting content.
3. Page-contract tests: row accounting, mid-page start, quiet note, page count,
   plus the cross-reference expectations that move with reasons.

## Progress
- 2026-11-02: Scope corrected before code. The design assumed a section's pages
  were a *reservation*; the composer never reserved (`_over_budget` counts pages
  a unit starts on, `start_section` shares the previous sheet, an empty section
  costs nothing). The waste is the paper's *silence*: a quiet section is
  invisible and its notice lives in reader chrome, which never prints. ADR-0047
  and `docs/paper-flow-design.md` §1 now record the code's real behaviour, and
  the slices were reordered by value.
- 2026-11-02: Slice 2 done — `mode` (`today` | `fullest`) on the preview, a
  per-section `fill` reading, two tabs plus the fill sentence in the pane.
  Backend: `select(ignore_window=...)`, `plan(fullest=...)`, `Composed.fill`.
  Frontend: the preview policy keys a drawing per (mode, draft), so a tab switch
  never recomposes.
- 2026-11-02: Slice 3 partial — the two doc corrections landed (`7f59572`), so no
  source-of-truth file claims a page a quiet section never had. Printing the note
  is parked: it needs a row on a real page, and `editions` has nowhere to keep
  it. The owner chose a stored `editions.notes` column; that is its own slice.
- 2026-11-02: Slice 4 done — `layout.overflow` (`strict` | `continue`), absent
  meaning `strict`; the composer prints a full section's leftovers at the back
  instead of cutting them; a preset ships `continue`; the settings surface has
  the choice under the page. The no-JS form path reads it too, and a page that
  does not show the control leaves the stored choice alone.
- 2026-11-03: The printed quiet note landed (`998750d`): `editions.notes`, the
  composer's row, the sheet draws it. Sketch samples travel as their own row
  (`1210aa1`) after the version lookup dropped every row a plan-only preview
  produced.
- 2026-11-03: `fill[*].starts_on` (`f443a96`): the composer's own letter per
  section, so the pane states the letter the paper prints. Quiet sections report
  `null`.
- 2026-11-03: The index line (`d9b1823`, ADR-0048). One row under the nameplate
  when the paper has two or more sections; letters read from the placements; a
  quiet section is not named. Furniture yields to the news: a front page that
  cannot start its lead in the rows the index leaves is solved again without it.
  Two older bugs surfaced: the sheet drew a section band on page 1 that the
  composer never charged (two labels on one row), and the `looks` fixture lost
  its opening section when page 1 shrank by a row.
- Next: measure the drift ("Art: B1 in 18 of 20 editions") from stored editions,
  then e2e for the quiet note, and the 16 tasks are ready to gate.

## Recall
### 2026-11-02T21:37:31+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-03T23:27:02+00:00 testing: RULE-012, RULE-007, RULE-005, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0047-a-quiet-section-says-so.md` — the decision, corrected to the
  composer's actual behaviour
- `docs/paper-flow-design.md` — the accepted design, §1 corrected
- `backend/tests/test_edition_preview.py` — the two modes and the fill reading
- `backend/app/composition/pipeline.py` — `ignore_window`
- `backend/app/services/compose.py` — `plan(fullest=...)`, `_fill()`
- `backend/app/api/v1/editions.py`, `backend/app/schemas/editions.py` — `mode`,
  `SectionFill`
- `frontend/src/lib/settings/preview.ts` — `PreviewMode`, `SectionFill`, the
  per-question cache
- `frontend/src/lib/settings/SettingsSurface.svelte` — Today / Fullest / As
  printed, and the fill sentence
- `frontend/src/routes/papers/settings.preview.e2e.ts` — the two questions

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>

## Blockers
- none

## Claims
- kind: criterion_met
  criterion: The preview can show a section full, using real items and the same caps.
  evidence: `backend/tests/test_edition_preview.py::test_the_day_and_the_fullest_differ_by_the_window`
- kind: criterion_met
  criterion: A short section says why it is short (allowance, spend, what the sources held).
  evidence: `test_the_fill_names_the_allowance_and_what_was_spent`, and the pane's sentence in `settings.preview.e2e.ts`
- kind: criterion_met
  criterion: Already-seen items are off in the fullest view and on in today's.
  evidence: `test_the_seen_set_is_off_in_the_fullest_view`
- kind: command_ran
  command: make verify-fast
  result: pass

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
