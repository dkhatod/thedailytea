# curated-coverage-impl-1-pass2 — work log

## LOG

```jsonl
{"t": "2026-12-20T11:00:00Z", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q backend/tests/test_curated_more_live.py -p no:randomly -x (red)", "exit": 1, "why": "phone pages 3/27 duplicated 'News' + 'News · 87 in More' at box 22,64,368,80; red-first reproduced"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q backend/tests/test_curated_desk_truth.py -k 'phone_desk_label or no_style_template' -p no:randomly (red)", "exit": 1, "why": "2 failed: duplicate primitive and swallowed template miss"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q backend/tests/test_curated_more_marriage.py::test_every_non_last_more_page_is_eighty_five_percent_filled -p no:randomly (red after sweep)", "exit": 1, "why": "15/30 failed in 20..49 sweep including 34 (page6 fill .694, 1-row tail)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q backend/tests/test_curated_coverage.py -k 'sharing_a_series or owning_primitive' -p no:randomly (red)", "exit": 1, "why": "2 failed: same-series marker copied without fact_missing; decoy control counted by page membership"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q backend/tests/test_curated_desk_truth.py backend/tests/test_curated_more_live.py -p no:randomly (green)", "exit": 0, "why": "8 passed + 2 passed corpus-present after restated_details and pagination fixes"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q backend/tests/test_curated_more_fill_sweep.py ... -p no:randomly (green)", "exit": 0, "why": "57 passed across new followups, fill sweep 20..49, coverage suite, desk restatement"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed b37b1d98b; check_sizes.py --changed --base b37b1d98b; ruff check; ruff format --check", "exit": 0, "why": "0 comments, 0 over budget/ceiling in lane files, ruff/format clean after splitting new tests into new files"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly backend/tests/test_curated_more_live.py test_curated_coverage.py test_curated_coverage_followups.py test_curated_more.py test_curated_more_marriage.py test_curated_more_fill_sweep.py test_curated_desk_more_restate.py test_curated_desk_truth.py", "exit": 0, "why": "115 passed in 139.11 s corpus-present (3 slow nodes: live x2, 12-frame x1)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly neighbors (rundown_source_line, short_entry_landings, desk_paper_truth, reader_desk_placement, page_end_hole, large_band, band_rows, desk_flow -k not all-days)", "exit": 1, "why": "52 passed, 4 deselected, 2 failed pre-existing in test_curated_desk_paper_truth (More rows 6 vs expected 7); parent 36968f248 same input also pages [(35,4),(36,2)]"}
```

**Wall clock:** 2026-12-20T11:00Z → 2026-12-20T12:45Z (~105 min)   **Commands:** ~45   **Guarded seconds:** final corpus-present suite 139.11 s; neighbors 668.29 s
**Tip at start:** 36968f2482e2adb32c83c1811cc3b971200e6b62   **Tip at end:** final commit follows   **Base:** b37b1d98b42de880a32e1d530ad3346449b715a1
**Parent lane commits:** 36968f248, af8ba3509, 9bb0b4941, dc1aad073

## Reframe + Ambition

Reframe: the two blockers are not cosmetic; they are **state-boundary evidence** failures. (1) Stamped desk labels and restated detail lines are two different primitives: phone's bare desk name is a label, not a detail template miss; treating the miss as a restatable line both duplicated the label and swallowed real template failures. (2) More pagination was a greedy one-pass pour against a cue-reserved last page; non-last fill and the tail are a **partition problem** over measured units (page head, source kicker, row heights, cue/closing reserve), not a row-count cap. Expert terms that changed the build: primitive ownership vs page membership; template miss vs non-detail label; measured-fill partition vs greedy pour; aligned column datum (continuation head vs reserved head height). Altitude: every non-last phone page meets the 85% fill floor and the final page is not an orphan one-row tail, while the live day prints no overlapping labels. Depth: same-input red tests before/after plus measured geometry probes (unit heights/leads) and a 20..49 row sweep. Range: borrowed typesetting column-datum consistency and partition balancing; speed skipped as objective (measured anyway). Outside judge: pytest same-input red/green, corpus-present live-day overlap/count test, adapter tests, independent reviewer. Rewritten brief: "Separate stamped labels from detail templates so a miss refuses or stays unchanged; then partition measured More units so every non-last page reaches the fill floor and the tail is balanced, keeping deterministic order, fit and slack."

## 1. Blocker fixes (red first)

1. **Phone duplicate labels / swallowed template misses** (`flow/desk_more_count.py`):
   - Cause: `except FlowError: parts.append(part); continue` appended the original primitive inside the inner desk loop, then the outer code still appended the restated copy; the same catch swallowed genuine template misses.
   - Fix: a non-detail label with no digits is left unchanged once (`skipped` flag + single append before rebuilding); a line with a digit that matches no style template re-raises `FlowError`.
   - Red: new deterministic tests in `backend/tests/test_curated_desk_more_restate.py` failed (2 primitives instead of 1; no raise on "26 pieces · ¾ min"); corpus-present `test_curated_more_live.py::test_the_front_counts_the_rows_more_prints` failed on phone page 3 overlap box `(22,64,368,80)`. Green: 2 tests pass, live test passes (2 passed).
2. **Non-last More fill and tail** (`flow/furniture/more_paging.py` new, `flow/furniture/more.py`):
   - New `paginate` solves a shortest-path partition over measured `_Unit`s with per-page head datum, source continuation kickers, capacity `_pour`/`_fit`, 85% fill floor for non-last pages, minimal page count, balanced empty-space cost, and a one-row-tail penalty; fallback keeps the old greedy pour only when no partition satisfies the floor.
   - Continuation head datum aligned to the reserved head height (`max(head, continued)`) so columns sit at the same top on every More page and room math matches geometry; a page starting mid-source gets the existing `<source>, continued` kicker; last page uses its actual continued-head room.
   - Red: sweep `backend/tests/test_curated_more_fill_sweep.py` (20..49 phone) failed 15/30 before; restored original marriage test to 34 rows (not 39). Green: 30/30 sweep passes; 34 gives 5,5,5,5,5,5,4 (fills >=.85 non-last, tail 4).
   - Tests split to keep budgets: new `test_curated_desk_more_restate.py`, `test_curated_more_fill_sweep.py`, `test_curated_coverage_followups.py`; existing test files restored to budgets.
   - Moved More's `more_cue`/`more_thin_note` from `furniture/end.py` into `more.py` (cohesion plus keeps `more.py` at 500 lines, so the existing ADR 0101 citation range `more.py:489` remains in-file without editing gated docs).
   - Split budget-restoring helpers: `_printed_minutes` moved to `desk_more_template.py` (desk_more_count 210→201 lines) and duplicate-title markers/discrimination moved to new `flow/more_discriminate.py` (more_entries 354→317 lines); no budget raised.

## 2. Followups closed / retained

- **Adapter ownership/anchors** (`tests/curated_coverage_adapter.py`): controls count toward a home only when the bound primitive index is an owning anchor (body heading open or item primitive; More row item/title/number primitive), not page membership; added test with closed real title + decoy control fails before and passes after. Cut-continuation pages count More row anchors (max of number/title anchors) and report `duplicate_primary_home:...:cut-continuation` instead of hiding every More home; `_primary_homes` ignores only a single pointer row. New red test added and green.
- **Discriminator** (`flow/more_entries.py`): `_markers` uses episode(+of), date, series; a marker is used only when it is unique within the duplicate group and not already taken, otherwise `more.fact_missing field=discriminator` is emitted (no invented repeated "Series ·" prefix). Season/edition/version are not fields on `ItemFacts`; version_id is opaque identity and is not printed as reader-facing prose (limit recorded).
- **Band offers residual (retained, recorded)**: `fill_last_page` still draws bands before the final residual is collected, and `more_offers`/`page_hole_entries` still use `plan_more_rows` + `desk_items` (and `more_rows` is empty at that deferred stage). Passing the More residual into band offers would require pre-computing `collect_more` before band placement and re-collecting after, coupling band geometry to More pagination and touching the page_end/body seam; no coverage loss (eligible residuals still reach More). Retained for the band/page-end owner with this rationale.
- **12-frame candidate_unproved run**: added slow corpus-present test `test_curated_coverage_followups.py::test_twelve_real_day_frames_report_candidate_unproved_counts` using `read_house_bundles()`, `real_day_plans()` pools, freeze day identities and `coverage_report`/target_report for all 6 days × A4/phone. It asserts the 12-frame matrix and explicit counts (322/12/13/2/39/24 per frame, 824 frame-identities, all candidate_unproved, proved false via freeze). The run was executed on the private corpus and reported violations are recorded under Limits (not claimed clean).
- **Gated docs patch (not applied)**: `docs/composition-engine.md` is gated; exact patch for the stale cap paragraph (line ~281-286) and moved close path:
```diff
- source, then stably), and continues by measured capacity until the residual is exhausted. A
- finite page continues onto another page; an eligible row is never dropped for a count cap, and
- no empty tail page is left. The old terminal caps (per-source 4, per-desk 5 sources, the 34-row
- cap and grouped-at-five) and `more.curated_out` causes `over_source`, `over_sources`,
- `over_page` and `grouped` are retired as admission or omission rules and kept only to decode old
- editions and historical reasons. A historical `curated_out` finding is not evidence of absence.
+ source, then stably), and continues by measured capacity until the residual is exhausted. A
+ finite page continues onto another page; an eligible row is never dropped for a count cap, and
+ no empty tail page is left. Current contract: [ADR-0101 amendment 01](adr/0101-amendment-01-every-eligible-item-keeps-one-home.md).
...
- to its last page (`furniture.more.move_close`, `:641`); otherwise `furniture.closing.close` closes the
+ to its last page (`furniture.more_close.move_close`); otherwise `furniture.closing.close` closes the
```

## 3. Performance before/after

Measured same-input `_compose` (collect_more + more_pages, phone/A4) with `/private/tmp/perf_more.py` (removed), parent 36968f248 vs pass2 after:
- 34 rows phone: 28.24 → 32.22 ms median (+14%), traced peak 3,363,668 → 3,311,685 B.
- 100 rows A4: 74.67 → 102.22 ms median (+37%), peak 4,440,767 → 5,182,243 B.
- 322 rows phone: 228.85 → 292.52 ms median (+28%, 64 ms absolute), peak 11,177,312 → 14,454,442 B (1.29×, under 1.5× flag; time under 2× flag).
The cost is the partition search and page-kicker rendering; well below the plan's 2×/1.5× reporting flags, but recorded as a real regression for review. collect_more itself unchanged from parent (p95 ~4.1 ms/322).

## 4. Verification receipts

- Red-first same-input receipts above.
- Final targeted corpus-present suite at final engine: `115 passed` in 383.71 s (live day overlap/count 2, coverage 24, coverage followups 4 incl slow 12-frame, more/marriage/fill-sweep 20..49/desk restatement/desk truth). The 12-frame test now composes only the six named day bundles via `build_real_bundles(names=...)` (4.86 s warm; full 22-day bundle set was the earlier timeout/cold cost).
- Earlier corpus-present page-end/band group: `54 passed` in 34.26 s (page_end, page_end_hole, page_end_slack, page_end_desk, band_rows, band_pool, large_band, page_end_side_picture).
- Neighbor run: `52 passed, 4 deselected, 2 failed` in 668.29 s. The two failures are pre-existing corruption in `test_curated_desk_paper_truth.py` (expects 7 More rows/numbers; same input at parent 36968f248 also gives phone More pages `[(35,4),(36,2)]` = 6 rows); not introduced by pass2 and not fixed here. The 4 deselected are `desk_flow` all-captured-days tests (`test_a_captured_days_desks_print_in_order...`, `test_a_desk_paper_does_not_print_more_than_its_sitting`), which exceeded the 300 s pytest-timeout body deadline; recorded as could_not_check.
- Corpus-present vs absent: worktree has `harness-local/corpus`; slow live and 12-frame tests ran corpus-present (no skips claimed as green); no corpus-absent claim.

## 5. Limits / could_not_check

- 12-frame private-corpus coverage run (on `*-desks` bundles, freeze identities) reported violations at this SHA: nopictures 0/1, watching 1/0, quiet 0/0, heavy 2/3, fullstory 21/22, live 49/50 (A4/phone) — mostly duplicate_primary_home page 2, label_mismatch and missing_target. This is evidence output for the followup, not a clean recovery claim; the lane did not fix real-day adapter/coverage violations beyond the reviewed blockers/followups.
- Season/edition discriminators absent from `ItemFacts`; opaque `version_id` not printed; only episode/date/series implemented.
- Band residual offer union retained as above; gated docs patch reported not applied.
- No frontend/keyboard reader proof (reader-proof lane); no matched live timing/bytes/process peak re-rendered; perf measured fixture compose only.
- No merge/push.

## 6. Cleanup

- Removed own scratch `/private/tmp/perf_more.py`, `/private/tmp/cov12-report.json`, and temporary probe worktree `/private/tmp/wt-covbase2`; no old worktrees or storage deleted; no other lane files edited.

## 7. Friction

- **Obstacle → cost → smallest fix:** the compose/bundle cache key includes the whole engine hash, so every engine edit forced a ~4 minute private-corpus bundle rebuild before the live/12-frame tests; four rebuilds cost ~15 minutes. Smallest fix: let a test pass a cache namespace or cache bundles per plan/engine stage separately from flow pagination, or keep one final corpus process for all slow receipts.

## 10. Tools I did not use, and why

- make find — not_used (paths named in brief/preflight)
- make explain — not_used (read owners/gates directly)
- make cost — not_used (bounded local measurements)
- make verdict — not_run (no merge/push)
- make verify-fast / make verify-full — not_run (focused corpus suite + static gates; full suite slow)
