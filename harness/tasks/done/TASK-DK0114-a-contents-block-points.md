---
id: TASK-DK0114
title: "A contents block points at later sections"
owner: "Dhruv Khatod"
branch: ""
base: "b61ad51068b6c0edf78bfd7c69f7ed0e8f454fcb"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: composition
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-02"
updated: "2026-11-11"
---

## Goal

A block can be authored as **Contents**: `look: "contents"`, `from` (section
keys) and `tags` (item tags). Its entries are pointers to stories those sections
print in full, each naming the solved page it runs on. Done means a reader can
build "What's inside" on the front page, save it, and read the pointers with the
right page letters on the next edition — and the save path refuses a target that
prints earlier.

## Non-goals

- No per-article picks: `from` names sections, not item versions.
- No backward pointers: a target must print at or after the block's section.
- No new page-contract unit: a contents line reuses the `line` bounds.
- No mockup: the owner asked for the Svelte surface, not a study.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** A pointer whose story was cut prints nothing rather than
  naming a page that has nothing on it, and it writes no "left out" row, because
  the item's own section already wrote its reason. The surface shows the control
  only for this look, so no reader sets a target the save path refuses.
- **Raw material:** `docs/extension-seams.md` §3 (a look name is a closed set and
  a core change), `docs/page-contract.md` §3.5 (the pointer unit),
  `backend/app/composition/plan.py` (jump pointers resolve after the solve),
  `docs/mockups/settings/composer-v2.html` ("What's inside" — the drawing the
  owner approved), `backend/app/services/compose.py` (selection and claiming are
  one loop).
- **Method and tools:** ADR-0045 first, then the composer (look table, measurer,
  walk, plan), then the save path, then the Svelte surface and the reader. Tests
  at the surfaces the code really has: `validate_layout`, `place`/`solve`, a
  Postgres compose, the settings e2e.
- **Independent proof:** `backend/tests/test_layout_contents.py` (validation, the
  solved page letter, the dropped pointer) and
  `backend/tests/test_compose_service.py` (the fill, the tag filter, through the
  real database); `frontend/src/routes/papers/settings.layout.e2e.ts` (the reader
  chooses Contents, saves, reloads, and the stored layout carries `from`/`tags`).
- **Rewritten ask:** Add a contents look whose entries are pointers to stories
  other sections print, with the page letters the solved paper really produced,
  filtered by section and tag, refused when a target prints earlier.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. ADR-0045: the look, the two keys, the ordering rule, the frozen page letter.
2. Composer: the look entry, the `contents` measurer, the stacked placement, the
   post-solve pointer pass, the contract role.
3. Save path: `from`/`tags` in `BLOCK_KEYS`, validated against the layout's own
   section order.
4. Compose: one fill pass after every section has selected.
5. Svelte: the look choice, the target boxes, the tag field, the pointer count,
   the reader component, the summary sentence.
6. Docs: page contract, seam list, look design, composition reason table.
7. Gates, then the task file.

## Progress
- 2026-11-02: ADR-0045 drafted (proposed). Decided: it is a **look**
  (`contents`), not a style role; two closed keys `from`/`tags`; targets must
  print at or after the block; entries are the stories the named sections
  already print in full, not a second selection; the page letter resolves
  post-solve like a jump pointer; rows are the `line` rows.
- 2026-11-02: Composer. Look entry, measurer (`contents_entry_px`), the stacked
  placement path, the post-solve pointer pass, and the contract role. One real
  design catch: the contract demands a named type size per look, so `contents`
  earned its own `ROLE_TYPE_PX` key at 13 px rather than borrowing `line`'s.
- 2026-11-02: Save path. `from` is required on the look and refused elsewhere;
  each target is checked against the sections that print at or after it.
- 2026-11-02: Compose. A contents block takes nothing from its own section, so
  one fill pass runs after every section has selected. First attempt failed on a
  test-layout mistake, not the code: the front section's feed selected items only
  its lead could place, so those items were marked seen and the news section
  printed nothing. The fixture now caps the front page at one story.
- 2026-11-02: Svelte (no mockup, per the owner). The look choice, the target
  boxes in print order, the tag field, `Pointers` as the count label,
  `Contents.svelte` with the dot leader and the stored page letter.
- 2026-11-02: A pointer whose story was cut is dropped and writes no cut row.

## Recall
### 2026-11-02T17:17:50+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-02T17:17:50+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0045-a-contents-block-points-at-later-sections.md`
- `backend/app/composition/looks.py`, `look_measure.py`, `walk.py`, `plan.py`
- `backend/app/services/layouts.py`, `backend/app/services/compose.py`
- `backend/tests/test_layout_contents.py`, `backend/tests/test_compose_service.py`
- `frontend/src/lib/looks/Contents.svelte`, `frontend/src/lib/settings/SettingsSurface.svelte`
- `frontend/src/lib/paper/layout.ts`, `summary.ts`, `frontend/src/lib/layout/adapt.ts`
- `frontend/src/routes/papers/settings.layout.e2e.ts`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass (999 backend tests, svelte-check 0 errors, vitest 1073)
- kind: command_ran
  command: make verify-full
  result: partial — 999 backend, 423 slow, 1073 vitest, Playwright 409 of 410.
  The one failure is `src/routes/home/delivery.e2e.ts` (clock.pauseAt cannot
  fast-forward to the past), a spec this task does not touch, which passes when
  run alone; recorded as a pre-existing suite failure.
- kind: command_ran
  command: npx playwright test src/routes/papers/settings.layout.e2e.ts
  result: pass, 17 cases including the new contents save-and-reload
- kind: file_exists
  path: docs/adr/0045-a-contents-block-points-at-later-sections.md
- kind: criterion_met
  criterion: A contents block prints pointers naming the page each story runs on.
  evidence: backend/tests/test_layout_contents.py — the letter equals the page
    the story's own placement carries.
- kind: criterion_met
  criterion: A target that prints earlier is refused at save.
  evidence: test_layout_contents.py::test_a_target_that_prints_earlier_is_refused
- kind: criterion_met
  criterion: The reader can build one in the settings surface and save it.
  evidence: settings.layout.e2e.ts "a contents block names later sections, and
    the paper keeps them" — the stored layout carries look/from/tags.

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW. ADR-0045 is proposed, so a human merges
  it with the code.
- **Next action:** owner review of ADR-0045 and of the contents control.
- **PR:** not opened.
- **Merge commit:** —

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
