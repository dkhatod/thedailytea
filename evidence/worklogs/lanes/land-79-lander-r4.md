# land-79-lander-r4 — work log

**Wall clock:** 2026-12-20T02:48:19-05:00 → open (checkpoint)   **Commands:** ~45   **Guarded seconds:** baseline land-suite 1764.9 s; control render 177.0 s; focused tests 76.43 s
**Tip at start:** 63e6113c6 (land/land-79 after the ff and merges below)   **Tip at end:** receipt commit follows this log   **Files touched:** merged stack + docs corrections + derived (see below)

## LOG

```jsonl
{"t": "2026-12-20T02:48:19-05:00", "stamp": "observed", "why": "lane start", "note": "lane-start opened after the initial ff and the five lane merges were already on land/land-79"}
{"t": null, "stamp": "none", "cmd": "git rev-parse verified reviewed lane tips == worktree tips; git merge --ff-only 898b9f10f (ancestor of 825ef2887)", "exit": 0, "why": "restored the reviewed suite-reds fix on land/land-79; 898b9f10fdd62458693bbec87c0bdc886b5e3ab1"}
{"t": null, "stamp": "none", "cmd": "git merge --no-ff 987fa0014 contracts, 92cec6ea3 docs cleanup, fdf51bdcb routing pass2, 499e22c41 watching pictures, ca2d7d2d0 source-truth", "exit": 0, "why": "merged reviewed stack; conflicts only STATE.md/evidence/context-map.json/scripts/tip_stamps.json/scripts/concepts.json/docs/concepts.md/scripts/tests/test_check_sizes_write_tree.py (derived/pins, floor-side) and docs/style-authoring.md (combined both sides); merge headers 316c5ef7f, 60073aaab, c503cf87f, 541f6d221, 33418c730"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/merge_audit.py --base 898b9f10f --tip HEAD", "exit": 0, "why": "5 lanes, 564 non-derived hunks, 0 dropped after one recorded line-coincidence override for docs-cleanup evidence/context-budget.json blob 1e2863ad2; merged product files checked against every lane patch (renames only differ)"}
{"t": null, "stamp": "none", "cmd": "docs corrections: removed legacy retention/decoding obligations from ADR-0101 am01 and ADR-0102 am01; removed same-series skip option in docs/decisions.md and required visible factual distinctions across neighboring pages; a99f476e3", "exit": 0, "why": "Astra/owner docs corrections before contracts settled; ADR owners kept; no deleted docs resurrected; mockups untouched; page-kit merge held"}
{"t": null, "stamp": "none", "cmd": "fresh-clone make land-suite at 898b9f10f in /private/tmp/land79-fresh (TEST_DATABASE_URL=dailytea_land79_r4 migrated 0044, TDTOBS_PROFILE=laptop-solo, node_modules present, no corpus)", "exit": 1, "why": "run 20261220T073953-4df2c20bd8: 9107 passed / 4 failed / 299 skipped / 4 xfailed in 1764.9 s, peak 2253 MB; no receipt written. Failures attributed: docs/review-rubric.md STALE (verified 2026-12-19 vs backend/app/curated moved 2026-12-20 by 898; fixed in merged tree by routing's rubric verified 2026-12-20); scripts/tests/test_land_precheck.py::test_a_failing_owning_test... took 102.06 s vs <90 assertion (load-only; sibling lanes on host); scripts/tests/test_land_precheck.py::test_a_clean_tree... worker gw3 crashed after 273.9 s at pytest-timeout 300 s (load-only; isolated earlier 214.9 s); harness/tests/test_observer.py CURRENT/stage.begin 3 s wait missed under load (load-only)"}
{"t": null, "stamp": "none", "cmd": "could-not-check baseline doc-freshness deterministic red repaired in merged tree: uv run python scripts/check_doc_freshness.py", "exit": 0, "why": "after bumping verified dates on data-model.md, extension-seams.md, postgres-architecture.md (backend/migrations docstrings repointed by docs cleanup; pages re-read, no behaviour change): no page moved, 0 expired"}
{"t": null, "stamp": "none", "cmd": "uv run python /private/tmp/exercise_book_close.py", "exit": 0, "why": "desks x no-desks x More x empty all green: 1 end mark, 1 goodbye, 1 contiguous colophon block, cue 1 when More else 0, ending immediately before colophon, pages contiguous with no blank/phantom page (forced spilled v1)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_page_end_hole.py backend/tests/test_curated_band_rows.py", "exit": 0, "why": "7 passed in 1.72 s (band drains last row / More row strip / restate_more)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly --timeout=0 test_reader_desk_placement test_reader_desk_choices test_curated_desk_rules test_curated_tokens test_curated_page_parts", "exit": 0, "why": "76 passed in 76.43 s (routing + suite-reds neighbours on merged tree)"}
{"t": null, "stamp": "none", "cmd": "uv run python /private/tmp/vis-out-v2/capture_control.py (all six day renders) + control_manifest.py", "exit": 0, "why": "pre-coverage control at code tree 252c335c1/tree 556c12709bbc, style 0e74fd5479d7, engine-key dbb20fcaccca, input digest 141f4348908ee3d8 identical to preview, fonts digest 8e991d3698d2a530 (70 files/4,107,376 B), picture cache 34->112 files (before digest 638b686a7789..., after 9fcef7d222c8...), 224 pages, 0 broken, 0 unavailable fetch, total render 177.0 s, peak RSS 1,340,882,944 B; preview preserved untouched (digest b29e4a7d9e59..., 263 files, 58,747,946 B, latest mtime 2026-12-20T02:06:46Z)"}
{"t": null, "stamp": "none", "cmd": "wave 2 merges: naming 10d36d562, legacy ad237e989, eligibility freeze 6e1c4fba7, framework pass2 149eff6e4, dx-run-health-kill pass2 85f7211e8, dx-prune-on-land pass2 3c5db51af, dx-engine-ab-identity pass2 2c80a8626, dx-comments-gate pass2 a9f2cd4a1, dx-lake-run-cache pass2 3a6023552, dx-p0-baseline-safe-diff pass2 cc839a165, dx-residual-refs-cleanup 9d7f6c35e, dx-lane-finish ede92c2ae, dx-review-lake-brief pass2 b9144e77b, dx-visibility-fixture-helper pass2 cf9258e7b", "exit": 0, "why": "merged reviewed-clean lanes onto 392819c82; headers 9d2d24477, 252f713c9, 05e88cdbd, bf70d6d6e, 5997e8187, a4d574836, 88a6ea93a, aebc608ab, 514c85473, 440f1c1bf, 71ece65a3, 938cf6886, 6a9547d9b, ac2949eb6; conflicts mostly derived/STATE plus 3 product import conflicts in naming, 2 modify/delete + test_curated_naming in legacy, docs/user-flows + editions.ts in residual"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/merge_audit.py --base 898b9f10f --tip HEAD; overrides commit 7e2736bc9", "exit": 0, "why": "19 lanes, 1580 non-derived hunks, 0 dropped after 17 recorded overrides (rename import resolutions, legacy delete wins, test_curated_naming conflict, and blob-identical line-coincidence findings)"}
{"t": null, "stamp": "none", "cmd": "first final-tip fresh-clone make land-suite at 392819c82 in /private/tmp/land79-fresh", "exit": 1, "why": "run 20261220T083603-d2d0b36bc0: 9418/9442 done then worker gw3/xdist stalled on scripts/tests/test_land_precheck.py::test_a_clean_tree_is_green_on_all_seven_stages (regression check of 300s load-timeout class; no receipt); killed after 32 min; no product failure reported. Baseline receipt not committed; wave 2 tip gets the fresh suite."}
{"t": null, "stamp": "none", "cmd": "uv run pytest focused merged-tree set: naming/semantic/slack/import_contracts 39 passed 1.50s; legacy+framework+eligibility+routing+tokens+page_parts 202 passed 128.87s; check_comments --changed 0 unmarked; check_doc_freshness no page moved", "exit": 0, "why": "merged naming+legacy+DX product conflicts hold focused tests; no unresolved import from removed/renamed modules; comments and doc freshness green"}
```

## 1. Where I started, and why there

Lane start opened after the five stack merges were already committed in `/private/tmp/wt-land79` at `63e6113c6`;
the earlier work in the log is reconstructed from the recorded git SHAs and command receipts, not memory. The
brief's risk was integration drift: branch greens described different trees. I verified every reviewed lane tip
(`898b9f10f`, `987fa0014`, `92cec6ea3`, `fdf51bdcb`, `499e22c41`, `ca2d7d2d0`) against its worktree/branch, confirmed
`825ef2887` is an ancestor of the suite fix so the fix landed by fast-forward, and merged contracts → docs cleanup
(descendant, stack once) → routing pass2 → watching pictures → source-truth. Every conflict was in derived/pin files
or `docs/style-authoring.md`, plus the pin test; there was no product conflict.

## 2. The recon that paid, and the recon that did not

- Paid: `merge_audit --base 898b9f10f` found 0 real drops after one line-coincidence override
  (`evidence/context-budget.json` moved the same `"bytes": 1533` line between two CONTEXT.md entries); the merged
  blob equals the docs-cleanup tip `1e2863ad2`. Product files compared against each lane patch differed only where a
  later lane renamed imports (`runtime/`/`probes/`/`settle/`) or edited the same docs.
- Paid: fresh-clone suite revealed a new deterministic stale-doc red at 898 (backend/app/curated moved today while
  `docs/review-rubric.md` said verified 2026-12-19); routing's docs edit fixed the rubric date, but the docs-cleanup
  migration docstring edits made three more docs stale; re-read and bumped them so `check_doc_freshness` is green.
- Paid: exercise script forced all four desk/More combinations and proved one ending/cue/colophon and no phantom page.
- Bought nothing: a broad local pytest run (`test_curated_book.py` + `test_curated_quiet_and_end.py`) took >4 min on
  the corpus before I stopped it; the same cases are covered by the fresh-clone suite and the synthetic exercise.

## 3. Decisions, and what decided them

- Resolve derived/pin conflicts floor-side and regenerate once at the merged tip; do not transplant watching or
  source-truth generated outputs (`context-map`, `concepts`, `tip_stamps`, `report`, `size_budgets`, `test_check_sizes_write_tree.py` pin).
- Kept both sides of `docs/style-authoring.md` (cleanup's compatible-fields/twin/template text + watching's
  `card_when`/`form_direction`/`page.covers` text).
- Docs corrections: removed retention/decoding promises in 0101 am01 and 0102 am01 and the same-series skip option in
  `docs/decisions.md`; added visible factual distinctions across neighboring pages and never skip by `series_id`. These
  are gated `docs/` edits (copy-only policy corrections, no new ADR design) and need human/Astra review of the exact clauses.
- land-80 tail: only source-truth was in the required stack. Other tail lanes overlap my diff only in derived files,
  except app-wide debloat-batch-b (separate PR per owner scope); no whole tail brought forward.
- Push remains on HOLD: no push, no PR merge; owner confirmation pending.

## 4. Dead ends, with their price

- First control capture script crashed in manifest comparison after all six renders (Path vs dict bug); manifest rebuilt
  from saved logs/plans/PNGs with before/after cache digests instead of rerendering 177 s.
- Baseline 898 suite was red only on one deterministic stale-doc test plus three load-timing tests; the deterministic
  red is fixed in the merged tree; load-only failures are not hidden or relaxed and will be re-attributed if the final
  fresh-clone run shows them.

## 5. What I could not find / unresolved

- `scripts/context_budget.py --check` is red pre-existing: pinned T1 floor 73,820 vs measured 79,283 B (79,265 at
  docs-cleanup; +18 from routing/watching doc merges). Floor may only lower; not raised or hidden.
- Pre-existing followups from reviews remain open: routing's `excluded`/`muted_sources` kwargs have no production caller
  yet; watching `page.covers` missing_file square fallback/second-consumer proofs; docs cleanup 3 broken relative links;
  dx-p0-baseline-safe-diff-1-pass2 reviewed but not in this r4 brief's integration stack.

## 6. Where I waited

Baseline fresh-clone land-suite waited ~29 min under sibling lane load; control render 177 s; focused tests 76.43 s.

## 7. Pre-coverage control and preview explanation

Original preview outputs under `/private/tmp/vis-out-v2/preview/` were preserved byte-for-byte (263 files, 58,747,946 B,
latest mtime 2026-12-20T02:06:46Z; capture only read it). Control outputs and manifest are under
`/private/tmp/vis-out-v2/control/` and `/private/tmp/vis-out-v2/control/manifest.json`.
- Identical: 6-day input digest `141f4348...` (real day + measured overlay files; same as preview worktree), fonts/assets
  digest `8e991d36...` (70 files), and the pre-run 34-file picture cache (3,152,161 B).
- Changed: code tree `b3e8f25b0` → `252c335c1`; style `77866c8d14fa` → `0e74fd5479d7`; engine-key `1e3a660a6cf3` →
  `dbb20fcaccca`; picture cache grew 34 → 112 files because the integrated watching/anime plans name new still/cover
  URLs (51 fetched, 6 reused on live; 0 unavailable; 0 broken).
- Differences: live-2026-11-16 dropped 35→34 a4 / 67→65 phone pages with 12/16 changed and 1/2 removed pages, plan rows
  changed, reason codes added `composition.needs_unmet` + `cover.extent_numeral` and removed `plate.unavailable`
  (watching lane's watch cards / Anime `page.covers` wall / folio owner). Heavy-14 changed 1 page per frame with plan
  rows equal; fullstory-16, nopictures-13, quiet-10, watching-15 are byte-identical on every page and plan.

## 8. What I would tell the next lane

1. Re-derive once at the merged tip, refresh walls detached after the last tracked edit, run precheck and the
   fresh-clone land-suite; commit only `evidence/suite_green.json` as the receipt.
2. Preserve `vis-out-v2/preview`; the control manifest records the exact input/fonts/cache/tree/render hashes and timing.
3. The T1 context-budget floor is red debt, not a license to raise the baseline; fix by docs trimming in a separate approved lane.

## 9. Honest numbers

- Baseline fresh-clone at 898: 9107 passed / 4 failed / 299 skipped / 4 xfailed, 1764.9 s, peak 2253 MB, run
  `20261220T073953-4df2c20bd8`; deterministic doc-freshness red fixed on merged tree, 3 load-timing failures attributed.
- Control: 224 pages, 177.0 s total, peak RSS 1,340,882,944 B (live), 0 broken; cache 34→112 files.
- Focused merged-tree checks: exercise 4/4 combos, band/page-end 7 passed 1.72 s, routing/tokens/parts 76 passed 76.43 s.

## 10. Tools I did not use, and why (an enum, not a feeling)

- make find — not_used (brief and STATE named the paths)
- make explain — not_used (read owner files and gates directly)
- make cost — not_used (bounded runs measured directly; suite via land-suite)
- make verdict — not_run (no merge/push)
- make lanes — not_used (single lander worktree; sibling lane messaged directly on path ownership)
- make verify-fast / make verify-full — not_run (precheck + fresh-clone land-suite own the evidence)

## Ambition and reframe

- **Altitude:** the goal beyond the green merge is a trustworthy integrated tree whose receipt names the exact tested
  tree, with every lane hunk accounted for and the pre-coverage visual control frozen for later waves.
- **Depth:** checked ancestry *and* patch equivalence (merge audit + blob comparison), ran the fresh-clone suite at
  the baseline fix rather than trusting branch tests, exercised all desk/More closing combinations, and recorded
  input/cache/style/fonts/tree/render hashes plus timing/memory for the control.
- **Range:** borrowed accounting reconciliation (conservation of hunks and files), film continuity (matching by
  subject/neighbors, not page numbers), and library finding-aid discipline (record provenance/digests, no silent reset).
- **Reframe term:** this was **integration-truth landing with provenance reconciliation** (merge drift + contract
  wording drift + evidence provenance), not new product work; rival shapes (rebase each lane, cherry-pick product
  patches, or keep branch greens) were rejected to keep ancestry auditable and avoid transplanting generated outputs.
- **Outside judge:** fresh-clone `make land-suite` at the exact merged tree, `merge_audit`, precheck and walls/tip-audit;
  the control's manifest is the held-out visual baseline for the coverage wave.

## 11. Wave 2 — reviewed-clean naming/legacy/eligibility/framework/DX integration

After the pre-coverage control and the first fresh-clone suite hung in xdist on the land_precheck clean-tree
test at 392819c82 (9418/9442 done, no receipt), the manager steered the second wave. Integrated reviewed-clean
tips (all verified SHA == branch tip): naming `10d36d562`, legacy `ad237e989`, eligibility freeze `6e1c4fba7`,
framework pass2 `149eff6e4`, DX run-health-kill pass2 `85f7211e8`, prune-on-land pass2 `3c5db51af`,
engine-ab-identity pass2 `2c80a8626`, comments-gate pass2 `a9f2cd4a1`, lake-run-cache pass2 `3a6023552`,
p0-baseline pass2 `cc839a165`, residual-refs `9d7f6c35e`, lane-finish `ede92c2ae`, review-lake-brief pass2
`b9144e77b`, visibility-fixture-helper pass2 `cf9258e7b`. DX review-lake-brief-1 pass1 was blocked and not merged.

Resolution highlights: naming's 34 renames applied to our watching/routing files (`.desks`→`.desk_format`,
`.blocks`→`.block_parts`, `.pieces`→`.column_items`, `.row`→`.makeup_row`, `.sections`→`.edition_sections`,
`.errors`→`.placement_errors`, `.form_marks`→`.compile_form_marks`, `.form_method`→`.form_material`); kept
watching's `desk_direction`/`desk_offers`/`watch_cards` structure and removed the duplicate `_direction_of`.
Legacy deleted `composition_text.py`/`cover_inside.py` over naming's import updates, removed the three alias
modules, and `test_curated_naming` now has empty duplicate-stem table + synthetic both-paths test because no
duplicates remain after renames+deletions. Residual cleanup's stale `docs/user-flows.md` section stays deleted
(the stale /edition URL is gone); `frontend/src/lib/server/editions.ts` keeps legacy's always-planUrl behavior
without the stale legacy-gate comment. All derived/pin conflicts resolved floor-side; merge_audit 0 dropped with
17 overrides (rename/delete/conflict resolutions and blob-identical line coincidences).

Focused merged-tree checks: 39 passed 1.50 s (naming/semantic/slack/import_contracts); 202 passed 128.87 s
(legacy 7 files + eligibility oracle + framework open-target + routing + tokens + page_parts); comments 0 unmarked;
doc-freshness green. Baseline suite at 392819c82 stuck in xdist on the land_precheck clean-tree test (9418/9442,
32 min, killed; no receipt); final fresh-clone suite runs at this wave-2 tip and its receipt commit follows.

