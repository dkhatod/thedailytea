# dx-pacing-option-a-impl-1-pass2 — work log

**Wall clock:** 2026-12-20T06:02:50-05:00 → (open)   **Commands:** see LOG   **Guarded seconds:** see LOG
**Tip at start:** 34c0331c8c228d7709bfbccbbd8e697bd2a32147   **Tip at end:** lane tip after final derived commit   **Files touched:** see git diff

## LOG

```jsonl
{"t": "2026-12-20T06:02:50-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_pacing_homes.py -q", "exit": 1, "why": "red-first: 6 failed 1 passed in 9.22s; reviewer duplicate b1 in news left-2 still emitted air:b1 before=8 after=8, foreign/same/duplicate-home spans were accepted, and unmeasured aspect_label ranked 0.0"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_pacing_homes.py -q", "exit": 0, "why": "green: 7 passed in 0.13s (reviewer scenario, 8-own unique positive, foreign id in span, same feature in both desks, same item in both desks, duplicate home outside spans, aspect_label fallback)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_pacing_homes.py backend/tests/test_curated_breather.py backend/tests/test_curated_pacing_flow.py backend/tests/test_curated_pacing_permission.py backend/tests/test_curated_pacing_direction.py backend/tests/test_curated_pacing_sheet.py backend/tests/test_curated_direction_arc.py backend/tests/test_curated_direction.py backend/tests/test_curated_opener.py backend/tests/test_curated_opener_rail.py backend/tests/test_curated_rest_plate.py backend/tests/test_curated_longread.py backend/tests/test_curated_quote_display.py backend/tests/test_curated_rest_sheet.py -q -k 'not no_desk_page_prints_ink and not phone_lead_body and not dec_1_and_2'", "exit": 0, "why": "green focused unit/neighbor suite: 149 passed, 4 deselected in 3.75s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_pacing_homes.py backend/tests/test_curated_rest_plate_night.py -q", "exit": 0, "why": "green room-wire corpus spent_art veto preserved + synthetic plate twin + homes controls: 8 passed in 26.84s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_rest_sheet.py -q", "exit": 0, "why": "green Dec 1/2 corpus no breather/opener control: 1 passed in 53.66s"}
{"t": null, "stamp": "none", "cmd": "matched base 34c0331c8 vs tip compose_one room-wire-2026-12-02 and day-2026-12-01 both frames", "exit": 0, "why": "perf: room-wire 23.68s -> 23.74s (+0.3%), day-2026-12-01 25.64s -> 25.94s (+1.2%); no >5% regression, no added I/O or network"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=7e2736bc9", "exit": 1, "why": "all scoped static gates green (ruff/format/pyrefly, sizes, comments, primitive duplication, contract check) except pre-existing docs/style-authoring.md:105 flow/desks.py::format_spec citation absent at base"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=7e2736bc9", "exit": 0, "why": "PASS: 0 introduced failures; 4 pre-existing ruff findings stated"}
{"t": null, "stamp": "none", "cmd": "uv run python harness/devx/worklog_lint.py", "exit": 1, "why": "only pre-existing land-79-lander-r4.md missing lane-start row; own worklog passes LOG and section 10"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed 7e2736bc9", "exit": 0, "why": "0 unmarked comments added since 7e2736bc9"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 7e2736bc9", "exit": 0, "why": "21 changed files checked, 0 over budget, 0 over ceiling; breather.py 443/447, new evidence/pacing/homes files under 700"}
{"t": null, "stamp": "none", "cmd": "uv run ruff check/format --check and pyrefly check on changed files", "exit": 0, "why": "all passed; 0 pyrefly errors"}
{"t": null, "stamp": "none", "cmd": "rm -f /private/tmp/pacing-*.txt; git worktree remove --force /private/tmp/wt-pacing2-base", "exit": 0, "why": "cleanup own scratch: 0 pacing-*.txt left and own temp perf worktree removed; no old worktrees/storage deleted"}
```

## Reframe + Ambition

The reported leak looked like one wrong count, but it was three provenance failures in the same seam: ownership (a foreign ID counted toward a desk's ink), duplicate homes (one item printed in two desk spans still sponsored a plate), and predicate parity (an unmeasured legal photo ranked with aspect 0.0 instead of its stated label). Reframed brief: after body reflow, a rows plate exists only when each contiguous desk span has at least 8 primary IDs actually owned by that desk, no ID has a foreign or duplicate home anywhere else in the edition, and the selected still is owned by that projected seam; the shared still predicate reads the same aspect fact the layout does. Altitude: a legal plate or an honest refusal, never an unauthorized break. Depth: final emitted sections, desk ownership, actual picture keys and the shared rank predicate rather than editor claims. Range: print-production ownership/reconciliation. Speed skipped. Outside judge: independent reviewer reproduction and corpus compose receipts, not self-graded tests.

## 1. What changed (smallest active slice)

- `breather_evidence._rows_seam` replaces raw `_primary_ids` counting: it derives own-desk IDs from section features/items/parts, uses `DeskPlan.item_ids` plus booked fields as ownership, checks each span ID against its unique owning desk, and checks all edition section homes so an item cannot have a foreign or duplicate desk home (More/colophon excluded as references). Foreign, merged, duplicated or out-of-span homes veto with `lost_neighbor` and measured `before`/`after` own-desk counts.
- `breather._rows_arc` uses `_rows_seam`; density still reports own-desk counts, so the reviewer 7-own duplicate scenario refuses with `before=7, after=8` instead of emitting `air:b1`.
- `editor/breathing._desk_assignments` uses the same `item_ids` ownership so editor permission and flow evidence share one ownership fact; all other permission, commerce, still/own-head, mast, one-frame reasons and old-plan behavior untouched.
- `contracts/pacing.rest_still_rank` adds the `picture_aspect` aspect_label fallback for legal unmeasured photos; no ceiling, rank order or predicate weakened.
- New red-first test file `backend/tests/test_curated_pacing_homes.py` (7 tests). No comments added; no gated docs, contract/schema/wire, body/folio or coverage files edited.

## 2. TDD red -> green

Red-first command: `uv run pytest backend/tests/test_curated_pacing_homes.py -q` exited 1 with 6 failed, 1 passed (reviewer scenario emitted a breather; foreign/same/duplicate-home spans accepted; aspect 0.0 instead of 1.5). Reviewer reproduction before fix: duplicate watching item b1 into news left-2 features and drop a8 produced `air:b1 before=8 after=8`. After fix the same test file exits 0 (7 passed); focused suite 149 passed/4 deselected; room-wire and rest-sheet corpus controls pass (room-wire still refuses spent_art available=0; Dec 1/2 no sheet).

## 3. Performance, cleanup, friction and limits

- Performance matched adjacent base 34c0331c8 vs tip: room-wire 23.68s -> 23.74s (+0.3%), day-2026-12-01 25.64s -> 25.94s (+1.2%); `_rows_seam` adds one linear homes pass per rows candidate, no I/O, network, pours or redraws.
- Cleanup: removed own `/private/tmp/pacing-*.txt` (21 files) and own temporary `/private/tmp/wt-pacing2-base`; /private/tmp/astra-pacing-live-898.json (scout artifact not owned by this lane) left in place; no old worktrees or storage deleted.
- Friction: corpus compose tests share CPU/one rest-sheet class run took 53s and an unrelated heavy suite was running concurrently; smallest fix: cache reuse/run corpus tests after focused unit tests, not in parallel.
- Limits: Provisional active branch only; owner confirmation of active plate/opener vs ballot "later design" remains outstanding; gated steward edits not made (ADR-0102 amendment 01 §1 pair/status/§§2-4, 0102 §6, 0088 am11, GAP-77 links, decisions/composition-engine wording, style reason words). Body/folio owner edits unchanged (A4 News/NEWS opener head and phone OPENER/ARTICLE folio leak). Coverage/body late post-pour seam validation/redraw and non-item ColophonRow reader visibility remain owner gaps. Old stored PagePlan/wire untouched; no edition writes; no style JSON deletion. Pre-existing reds not introduced: docs/style-authoring.md:105 citation and land-79-lander-r4.md log-lint. No merge or push.

## 10. Tools I did not use, and why

- `make verdict` — not_run: no merge or landing in this lane.
- `make explain` — not_used: read plan/HANDOFF/tests directly.
- `make cost` — not_used: matched compose timings were the cost evidence.
- `make lanes` — not_used: isolated worktree; no shared checkout edits.
