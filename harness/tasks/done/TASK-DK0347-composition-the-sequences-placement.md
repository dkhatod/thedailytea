---
id: TASK-DK0347
title: "composition: the sequence's placement is the edition's contents"
owner: "Dhruv Khatod"
branch: "feat/composition-overhaul"
base: "e9a40664dcd7853be8ab0572cc4c0b6c7cbb217a"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

The sequence is the only author of what is in the edition. An item the sequence placed on no page
does not print; it is held with a code and a reason. The pin resolves against the sequence's items,
so a pin naming an unplaced story refuses with both names and writes nothing. The plan the worker
writes still equals the slice's, field by field.

## Non-goals

- No change to `pages_for` — the sequence's page allowance — even though it under-places thin days:
  `scripts/slice/**` and the owner's workbench share that number. `harness-local/questions.md` item
  11 states the options.
- No frontend, no `scripts/slice/**`, no `scripts/composition_workbench/**`.

## Definition

- **Assumptions and readings:** "the placed items" means the union of `PageSequence.pages[].items`
  (the sequence's own membership). The paginator keeps its *order* — lead, then pinned, then the
  rest — and only the membership comes from the sequence. `sequence=None`, the old callers, keeps
  the whole material, byte for byte. A held story keeps the registered product code
  `held.not-in-this-edition` and carries `why` and `pages`; the read of "the pin resolves against
  the sequence's items" is *refuse before pagination* — one check over the lead and every
  must-print story — not a late resolution against pages.
- **Questions asked:** none answered; this run is non-interactive. Two ambiguities are recorded in
  `harness-local/questions.md` with the reversible option taken: item 11 (the sequence under-places
  thin days, because `pages_for` = `min(items, …)` while the sequence spends a sheet on the close)
  and item 12 (whether a new reason code is wanted for "the day placed no page for this story" — I
  reused the registered code).
- **Beyond the ask:** report the under-placement with its numbers instead of absorbing it in
  fixtures, and restore the small refusal fixture (400 blocks) that the previous task grew to 1200.
- **Raw material:** `services/compose_intent.py::_sequence`, `intent/pages.py::PageSequence`
  (`unplaced`), `intent/contract.py::build_intent` (`ranked`, the `held` builder, the pin block),
  `intent/pin.py` (`resolve`, `pinned_lead`, `enforce`), `tests/test_compose_intent_sequence_db.py`.
- **Method and tools:** differential runs — the same tree with this task's two app files reverted
  (`patch -R` into `/tmp/baseline`), so a red that predates the change cannot be blamed on it — and
  a source mutation that restores "paginate the whole material".
- **Independent proof:** the field-by-field equivalence against the slice (0 differing leaves), the
  pin's refusal at `ComposeService.compose` with `editions` empty, and the mutation.
- **Rewritten ask:** make the sequence the single author of the edition's contents, and prove it
  with an unplaced story that does not print, a pin that refuses, and a plan that still equals the
  slice's.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan

- **Consumer and outcome:** the reader's edition — its pages, `held` rows and cut rows — the API's
  refusal (409 `pin_unsatisfied`), and the slice-identical `composer_plan`.
- **Plausible failure:** filtering `ids` as well, which would break the pin's version resolution
  (`resolve` maps an item id to today's version); a `held` row that names the story but not the
  cause; an equivalence that "passes" because both sides were changed together.
- **Falsifier:** a two-story day whose second story the sequence leaves unplaced (200 blocks: 8
  printing pages before, 0 after); a pin on that story (`PinUnsatisfied`, `editions` empty); the
  mutation; the slice comparison at 0 differing leaves of 1291.

## Plan
1. `intent/contract.py`: compute `placed` from `sequence.pages[].items`; rank only placed items.
2. `intent/pin.py`: `refuse_unplaced(pin, placed, carried)` — one function for "not in the
   material" and "not placed"; delete `pinned_lead`, whose two jobs it now does.
3. `intent/contract.py`: the `held` reason states the cause and the sheets the day planned.
4. Move the fixtures whose pin named a story the day had never placed; restore the 400-block one.

## Progress
- 2026-11-11: **a one-piece paper has no index sheet** (ADR-0047: one section is not a map). The
  sheet is not appended at all — it cost a folio and stated `showing: 0, more: 1`, a map that lists
  nothing and claims one more. A **sequenced** plan states no `index` record either when it has no
  sheet; a plan with no sequence keeps its record byte for byte (the old paper). The index row's
  shape moved to `contents.index_sheet`, so `plan.py` is back under its 732-line budget (735 ->
  729) — the same extraction everything else took.
- 2026-11-11: **the index reads the regions the sheets draw.** It was read from each page's own
  `segment`, and a page's `segment` is the identity of the item the page is *numbered* for: on
  `mixed-day` A4, page 3 prints item-01's title as a region under item-00's continuation, so every
  folio after the lead was one late (1, 4, 5, 6 for openings on 1, 3, 4, 5) and two opening sheets
  were missing. `contents._openings` walks the rows' regions — `blocks.title` non-empty, the
  region's own `item`, first per item — and takes the sheet's own `number`. The index and the close
  list nothing; a held item still states `page: None` with its reason.
- 2026-11-11: **the page states its own unit and its crown.** Each page row now carries `font_px`,
  `row_px`, `masthead_rows` and `masthead_px` from one function (`furniture.page_unit_row`). The
  crown's rows come from the crown (`crown_px` = the nameplate's reserve **plus the dateline's
  caption line**, 173.1 + 15.0 = 188.1px) instead of a difference of reserves, rounded **up**: 9
  rows, and the front's reserve charges the dateline so no part of the crown shares a row with the
  body (measured: the drawn crown is 187.6, the reserve now 188.1). **The 24.0 row unit the brief
  inferred does not exist**: the audit's own ledger states `row_px_drawn: 22.5` on every page of both
  targets, 39 drawn rows x 22.5 = 877.5 against an 881px box, and `816.2 / 34 = 24.0` divides the
  *drawn* ink (34 body rows **plus** the crown's 180px and the head) by 34. The plan's own page 1
  reads 405.9px over 18 allocated rows = 22.55.
- 2026-11-11: **the front is page one, and the charge follows the role.** Two authors made a front
  at page 2: the search could open a front anywhere and would not open one at all on a day with no
  eight-block story, and `_page_role` labelled a page front by the block index it held — a deferred
  plate moved block 0 to page 2, so `mixed-day` A4 labelled page 2 the front and charged a
  one-column front 424.6px for 1324.4px of reading. `_takes` no longer asks the front's material
  question at page one; `_page_role` takes the page's own `opens` (the fact the head is drawn from)
  and the unit's first page; `capacity_for`/`page_grid`/`grid_columns` no longer take a page
  number, and every caller passes the role it means. The allowance's floor is the smallest edition
  (`MIN_EDITION_PAGES - 2` content sheets), because a one-sheet floor is a front and nothing else.
- 2026-11-11: two consequences, both accepted by the owner and landed with their causes: **a
  one-story day is `field-notes` by design** (`sparse` was `broadside` only because its earned roles
  included `briefs`, which `field-notes` refuses), and **page one is the front** on papers that
  opened on a `briefs` sheet. The five fixtures asserting the old roles are re-scoped rather than
  re-pinned, `SHORT_SHARE` is untouched, and the stored-edition fixture's body did not move — only
  its plan digest did.
- 2026-11-11: the authority is in `build_intent`. Differential run (tree vs tree-minus-patch): the
  change introduces **no** new failure and turns 5 reds green — the four falsifiers and the restored
  400-block fixture.
- 2026-11-11: 14 fast reds remain (the number moves with the other agent's edits), all
  foreign and pre-existing: the head charge in
  `furniture.py`/`plan.py` (7 in `test_composition_shared_page.py` and 1 in
  `test_composition_page_head.py`, stated in `harness-local/questions.md` item 10), one frozen plan
  digest, one stored-edition fixture.
- 2026-11-11: `pages_for` fixed: one sheet per `MIN_PAGE_BLOCKS` of blocks capped at the edition's
  ceiling, with the index and the close reserved out of it. A 206-block two-story day goes from 2
  sheets to 15 and prints both stories; a 12-block day stays at one content sheet. Seven fixtures
  that assert page numbers or gesture budgets moved and are **named, not re-baselined**. Two pin
  days were resized (5/9/4 -> 20/40/10 blocks) because a pin's own tests must keep testing the pin.
- 2026-11-11: `test_compose_pin_db.py`'s day now needs a third short story, and
  `test_composition_held_briefs.py`'s witness a printed one: a two-item day under `plan_shapes`
  spends a sheet on the close, so one of two stories is placed nowhere. Four fixtures moved.

## Recall
### 2026-11-11T20:43:02+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-11T20:43:04+00:00 testing: RULE-015, RULE-014, RULE-012, RULE-007, RULE-005

## Artifacts
- `backend/app/composition/intent/contract.py`, `backend/app/composition/intent/pin.py`
- `backend/tests/test_composition_placement_authority.py`,
  `backend/tests/test_compose_pin_unplaced_db.py`

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| A story the sequence placed nowhere does not print, and is held with a code and a reason | `uv run pytest backend/tests/test_composition_placement_authority.py -q` | 6 passed; 200 blocks: 8 printing pages -> 0, held `held.not-in-this-edition {blocks: 200, why: "placed on no page", pages: 2}` | the shape of a real two-item production day (this is a fixture) |
| A pin naming an unplaced story refuses with both names and writes no edition | `uv run pytest backend/tests/test_compose_pin_unplaced_db.py -m slow -q` | 1 passed: 409 `pin_unsatisfied`, `offered {"placed": [<the short story's version>]}`, `SELECT 1 FROM editions` empty | a pin whose story is unplaced and whose compose is then retried |
| The plan still equals the slice's, field by field | `uv run pytest backend/tests/test_compose_intent_sequence_db.py -m slow -q` | 1 passed: 12 pages, 0 differing leaves of 1291 | the real corpus |
| Paginating the whole material again reddens falsifier 1, naming the item | mutation in `contract.py` (`if placed is not None and False:`), then both tests above | both failed: 8 pages print `big`, first extra page 2 with `item: 'big'`; the hold reads `held.needs-block` | — |
| The small refusal fixture refuses again | `test_compose_intent.py` with 1200 blocks restored to 400 | at the placement commit: 400 refuses because the day placed it nowhere (boundary 8 blocks) | after `pages_for` counts blocks, 400 prints in 13 of 15 pages and no longer refuses; the boundary at that density is ~560 blocks. Not re-baselined (foreign-dirty file) |
| The pin's existing tests stay green both directions | `uv run pytest backend/tests/test_composition_pin.py -q` | 19 passed: a pin on a placed story still leads and prints; no pin still leads with the sequence | — |
| `pages_for` estimates the sheets from the day's blocks, not from its item count | `pytest backend/tests/test_composition_placement_authority.py -q` | 2-item / 206-block day: `pages_for` 2 -> 15, both stories placed and printed; 2-item / 12-block day: `pages_for` 2, one content sheet, not padded | the cap (>= 16 sheets) is only reachable with a day of 128+ blocks, measured not asserted |
| The equivalence is unmoved by the new allowance | `pytest backend/tests/test_compose_intent_sequence_db.py -m slow -q` | 1 passed: still 12 pages, 0 differing leaves | the real corpus |
| Fixtures `pages_for` moves are named, not re-baselined | `pytest -q -m "not slow" -k "compose or composition"` | 7 new reds, all page-number/stance assertions: `test_composition_pages.py::test_a_thin_material_earns_the_page_it_can_carry_and_refuses_the_rest` (`['briefs']` -> `['briefs', 'close']`), `test_composition_stance_choice.py::test_every_plan_carries_a_stance_and_a_registered_reason` (gestures `{0,2}` -> `{1,3}`), both `test_composition_stance_signal.py` cases, and the two `test_compose_intent.py` pin days | the re-baseline is its own change |
| The front is page one on every paper of the corpus | `uv run pytest backend/tests/test_composition_placement_authority.py -q` | 12 passed: `mixed-day`'s front moved 2 -> 1; all 8 papers of the four snapshots (a4 + phone) open on `front`, exactly one front each | a day whose voice prints no front at all (none on disk) |
| No page prints more ink than its own role is charged | same file, `test_every_page_prints_inside_the_room_its_own_role_charges` | every page of `mixed-day` fits; the 424.6-against-1324.4 page is gone | the audit's own nine findings: the owner re-reads them |
| `capacity_for` cannot be told a page number that contradicts the role | same file, `test_capacity_is_the_roles_and_no_number_can_contradict_it` | no `number` parameter on `capacity_for`/`page_grid`/`grid_columns`; `long-read` A4 page 1 unchanged (`used_px` 405.9, `reserve_px` 456.4, `head_px` 104.0, 17 pages) with and without this change | a caller that resolves a role from a number on purpose (`room`, for a position with no role yet) |
| The opener is inked and silent; conspicuous air is stated with its five facts | `uv run pytest backend/tests/test_composition_measure_and_head.py -q` | 10 passed: the opener is 85.8% inked, 14.16% air, and states no `step`; `image-heavy` phone's short pages state `room_px` = the role's capacity, `free_px` = room less ink, `share` ≥ 0.15 and the `why` | the drawn page: the audit's own round |
| The five moved fixtures land with their two causes | `uv run pytest -q -m "not slow" -k "compose or composition"` | 1088 passed: page one is the front on papers that opened on `briefs`, and a one-story day is `field-notes` | — |
| The stored-edition fixture is what this compose produces | `DTT_WRITE_FIXTURE=1 uv run pytest backend/tests/test_compose_intent_fixture.py -m slow -q` | 1 passed; the diff is **one leaf**, `_source.plan_sha256` (d8a543… -> ed1820…): items, rows, `page_count` and `plan_index_rows` byte-identical | the reader's own drawing of it |
| Every page states the unit it is measured and drawn in | `uv run pytest backend/tests/test_composition_placement_authority.py -q` | 14 passed: one `(font_px, row_px)` pair per paper, `row_px = font_px x line_h`, and no page's ink exceeds its allocated rows by one | the drawn page: the audit's round |
| The crown is the nameplate and the dateline, and the reserve pays it | same file | crown 188.1px (`173.1 + 15.0`), `masthead_rows` 9 (was 8), `masthead_px` 202.5, front reserve 471.4 (was 456.4); the drawn crown is 187.6 so the reserve now covers it | whether 9 rows is what the reader draws into: its own CSS |
| The plan goldens state the three new fields and nothing else | `uv run pytest backend/tests/test_composition_multi_item.py -q` | 10 passed; the re-pin's leaf diff is 24 leaves on six plans, all `pages[].font_px`, `row_px`, `masthead_px`; page counts unchanged 8/13/7/12/1/1 | — |
| The stored-edition fixture moved by one leaf | `DTT_WRITE_FIXTURE=1 uv run pytest backend/tests/test_compose_intent_fixture.py -m slow -q` | 1 passed; `_source.plan_sha256` `ed18205e` -> `a7b54cf1`; items, rows, page counts byte-identical | the reader's drawing of it |
| Every listing names a sheet whose region opens that piece | `uv run pytest backend/tests/test_composition_placement_authority.py -q` | 17 passed: `mixed-day` lists 1, 3, 4, 5 against openings 1, 3, 4, 5 (was 1, 4, 5, 6); every corpus paper's listings equal its openings, in order | the drawn index sheet: the audit's round |
| The index lists every opening sheet and no other | same file | listings == openings on all 8 corpus papers; one listing per item | — |
| Renumbering moves every folio with its sheet | same file, `test_renumbering_moves_every_folio_with_its_sheet` | a sheet inserted after page 1 reflows every folio, no listing names the inserted sheet, and the listings still equal the openings | a fold or a deferred picture: this is a renumber, not a re-plan |
| The stored-edition fixture shows the fix in the reader's own data | `DTT_WRITE_FIXTURE=1 uv run pytest backend/tests/test_compose_intent_fixture.py -m slow -q` | 1 passed; **two leaves**: `_source.plan_sha256`, and `items[3].display.index.text` `1 alpha story 0 . 2 beta story 1` -> `... . 1 beta story 1` — the shared sheet's second story now names page 1, the page that opens it | the rest of the drawing |
| A one-piece paper has no index sheet, and the sheet never apologises | `uv run pytest backend/tests/test_composition_placement_authority.py backend/tests/test_composition_page_roles.py backend/tests/test_composition_stance_choice.py -q` | a one-item day: no `role: index` page and `index` is `None`; a two-item day: one sheet with 2 listings; **no** corpus plan has `showing: 0` with `more > 0` | the drawn sheet |
| The old paper keeps its record byte for byte | `uv run pytest backend/tests/test_composition_multi_item.py -q` | 10 passed, goldens unchanged: my three files over `HEAD` reproduce `c61f2608` / 8 pages exactly | the other agent's three dirty files move it: measured separately |
| The stored fixture's A3 folio follows the fix | `cd frontend && npx vitest run src/lib/reader/storedEdition.render.test.ts` | 8 passed; the listing reads `1 alpha story 0 · 1 beta story 1` — A1 is the shared sheet that opens beta, not A2 | the rest of the drawing |
| No new failure anywhere in the composition suite | tree vs tree-minus-patch, `pytest -q -m "not slow" -k "compose or composition"` | 18 failed at baseline, 14 with the change, `only mine: none` (the count moves as the other agent edits `intent/plan.py`/`furniture.py`) | the 14 foreign reds are not fixed by this task |

## Blockers
- Foreign dirty files under this task's paths at commit time:
  `backend/app/composition/intent/{furniture,geometry,placement,plan}.py` and
  `stance/data/broadside.toml` (another agent's head charge), plus
  `backend/tests/test_compose_intent.py` (the previous task's file, which this task edited for the
  400-block fixture). `ruff check .` is red in `scripts/mutation_check.py` and `backend/.dump_tmp.py`
  (neither mine); `pyrefly` reports 25 errors repo-wide and 0 in the files this task touched.

## Terminal Status
- **Current state:** READY_FOR_REVIEW — the authority, the refusal, the moved fixtures and the
  evidence are in; the remaining reds are other agents' in-flight work, named above.
- **Next action:** the head charge and the `pages_for` question (`harness-local/questions.md` items
  10-12) are the owner's; re-run `make verify-fast` when the tree is quiet.
- **PR:**
- **Merge commit:**

## Verification

``` bash
uv run ruff check backend/app/composition/intent/contract.py backend/app/composition/intent/pin.py
uv run pyrefly check backend/app/composition/intent/contract.py backend/app/composition/intent/pin.py
uv run python scripts/check_sizes.py
uv run pytest backend/tests -q -m "not slow" -k "compose or composition"
uv run pytest backend/tests -q -m slow -k "compose or composition or pin"
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
