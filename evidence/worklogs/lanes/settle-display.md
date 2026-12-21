# Lane `settle-display` — the pointer line is by design, and the pointer is drawn elsewhere

**Settled.** `edition-display-pointer-unreachable` is now `accepted` (`evidence/reds.jsonl`, owner: the
legacy reader surface, expiry 2027-01-15). No product code changed.

## The settling read

`git show -s --format=%B 57f2e1caf` is a workbench checkpoint: *"A checkpoint, not a reviewable
change"*, listing the reader change among workbench controls. Its own message does not settle the
row — the docstring it added 4 lines above the guard does:

> The workbench addresses a sheet with `?sheet=`; a production edition has no such route, so the
> pointer prints as text there rather than as a dead link. — `PlacedSheet.svelte:10-17` (as added)

So the `?experiment` guard the row blamed is about **linking**: `pointerHref` returning null draws a
`<span>`, not nothing (`PlacedSheet.svelte:592-602`). The line's real unreachability is the other
half of the gate:

| half | writer | state |
|---|---|---|
| `display.pointer` | `backend/app/composition/plan.py:181` (ADR-0045 contents line) | alive, composition engine |
| `display.summary` | none in this tree | ADR-0065's marker; ADR-0065 **expired 13 Nov 2026**; its only producer was the experimental composer deleted in `27e02e47c` |

And a curated edition — all 13 191 measured rows — never evaluates the gate: `Sheet.svelte:62-73`
mounts `CuratedPage` when the plan is present and falls back to `PlacedSheet` only for a legacy
edition, and the read does not even select `ei.display` on the curated branch
(`backend/app/api/v1/editions.py:378-386`, comment: *"A curated row prints nothing from `display`
either: the plan draws it"*).

## What replaces the pointer, since the design brief promises one

- **Legacy/composition edition:** `jumpLine()` (`frontend/src/lib/layout/page.ts:730-741`) prints
  *"Full story on page N"* from the stored `continues_on_page` that `plan.py:149-155` writes for a
  brief (ADR-0020); `frontend/tests/compact-brief.e2e.ts:52` asserts the phrase.
- **Today's product (curated edition):** the contents row carries `page_ref` — *"The page this
  primitive points at: a contents row's name and number turn the reader to the page its desk (or
  its read) prints on"* (`backend/app/curated/contracts/page_plan.py:247-252`) — made pressable by
  `frontend/src/lib/curated/Page.svelte:49-51` through `planKeyOfPage`
  (`frontend/src/lib/curated/reader.ts:42-50`).

## Proof

- `reds.shape(row)` → `''`; `reds.faults(all rows)` → `0 faults` (so: no repeated id, no expired
  acceptance); open rows 21 → 20.
- `pytest scripts/tests/test_reds.py -q` → 28 passed.
- Printer row: `edition-display-pointer-unreachable  accepted  2027-01-15  the legacy reader surface …`.
- `scripts/reds.py` still exits 1 on this tree, from 11 `scripts/tests` failures that fail identically
  in a clean `land/final5` worktree (`/tmp/base-land`, detached 88b84959a): `test_check_doc_citations`,
  `test_check_doc_freshness`, `test_concepts`, `test_kit_wiring`, `test_quick`, `test_report`,
  `test_tip_inputs` ×5. Not this lane's, not fixed here.

**Costs.** The settling command could not answer alone; the docstring four lines above the gate did,
which is the check the brief's own single command would have missed. 25 min budgeted, ~45 used, of
which 4 were a base-worktree run that only restated "pre-existing".

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-15T19:14:58-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "pytest scripts/tests/test_reds.py -q", "exit": 0, "why": "28 passed; reds.shape/faults clean"}
```
