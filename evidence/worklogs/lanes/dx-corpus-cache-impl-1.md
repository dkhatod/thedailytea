# dx-corpus-cache-impl-1 — work log

**Wall clock:** 2026-12-20T13:15:00-05:00 → 2026-12-20T14:18:00-05:00 (~63 min) pass 1; pass-2 docstring/receipt fix follows   **Commands:** 40+   **Guarded seconds:** unknown
**Tip at start:** c95b48ba5   **Tip at end:** pass-2 commit on e1b7cf1ea (docstrings, concepts, worklog)   **Files touched:** 40 in branch (11 in pass 2)

**Reframe + Ambition.** The goal beyond the goal is a repeated edit cycle that does less work — fewer requests, fewer builder entries, fewer waits — while printing the identical ordered paper, the same structured reasons and the same failing tests. I used Altitude (one requested live-day bundle instead of composing/filtering the corpus) and Depth (a content-keyed cache with validated hits, one measured-day resolver, probes in the bundle identity, and strictness in the key); I skipped Range because the problem is a local systems/correctness one. The outside judge is executable: the focused owner tests, mutation/invalidation tests, direct-vs-cached bundle/frame equality, and measured warm/cold wall/hit counts; no cold-plan or cache-hit test claim stands in for a timing claim. Reframed brief: implement slice 1 only, leave shared cache/single-flight/slots/plan-cache reroute out, and report the gated seams.

## LOG

```jsonl
{"t": "2026-12-20T13:58:44-05:00", "stamp": "observed", "why": "lane start"}
{"t": "derived before 7331c9563 (not re-run from clean tip)", "stamp": "derived", "cmd": "uv run pytest scripts/edition_reel/tests/test_probes_digest.py scripts/edition_reel/tests/test_stages.py scripts/edition_reel/tests/test_page_png.py scripts/edition_reel/tests/test_unserved_pictures.py -q", "exit": 1, "why": "derived TDD red: probes digest/strict key/expected-key tests failed before implementation (8 failed, 19 passed); not independently reproducible from clean tip"}
{"t": "derived before 7331c9563 (not re-run from clean tip)", "stamp": "derived", "cmd": "uv run pytest backend/tests/test_curated_measured_plans.py backend/tests/test_curated_rest_sheet_cache.py::test_only_the_two_stable_unoverridden_nights_use_the_rest_cache -q", "exit": 1, "why": "derived TDD red: measured-dir loader/key parity failed (2 failed, 1 passed); not independently reproducible from clean tip"}
{"t": "derived before 7331c9563 (not re-run from clean tip)", "stamp": "derived", "cmd": "uv run pytest scripts/edition_reel/tests/test_compose_timings.py scripts/edition_reel/tests/test_measured_selection.py scripts/tests/test_plan_reader.py -q", "exit": 1, "why": "derived TDD red collection failures: cached_bundle/bundle_input_key absent; not independently reproducible from clean tip"}
{"t": "unmeasured", "stamp": "derived", "cmd": "original combined 143-test command was a placeholder (`uv run pytest 143 focused tests -q`) and was not run as written", "exit": null, "why": "unmeasured placeholder; superseded by the two observed focused commands below"}
{"t": "2026-12-20T14:11:00-05:00", "stamp": "recorded-pass1", "cmd": "uv run pytest backend/tests/test_curated_more_live.py -q", "exit": 0, "why": "pass-1 heavy receipt: cold named live bundle 2 passed in 60.78s, warm rerun 2 passed in 3.33s; not re-run in pass 2 (cold timing limit)"}
{"t": "2026-12-20T14:15:57-05:00", "stamp": "recorded-pass1", "cmd": "/usr/bin/time -p uv run pytest backend/tests/test_curated_rest_sheet.py -q", "exit": 0, "why": "pass-1 warm rest-sheet receipt: 1 passed in 1.01s (real 2.08s); cold prewarm nights 137.97s and 163.28s; not re-run in pass 2 (heavy limit)"}
{"t": "pass 2", "stamp": "observed", "cmd": "uv run pytest scripts/edition_reel/tests/test_probes_digest.py scripts/edition_reel/tests/test_stages.py scripts/edition_reel/tests/test_page_png.py scripts/edition_reel/tests/test_unserved_pictures.py scripts/edition_reel/tests/test_compose_timings.py scripts/edition_reel/tests/test_measured_selection.py scripts/edition_reel/tests/test_bundle_cache_hits.py scripts/edition_reel/tests/test_write_bundle_timings.py scripts/tests/test_plan_reader.py scripts/tests/test_compose_overlay.py scripts/tests/test_check_sizes_write_tree.py -q", "exit": 0, "why": "67 passed in 22.34s (real 23.63s)"}
{"t": "pass 2", "stamp": "observed", "cmd": "uv run pytest backend/tests/test_curated_measured_plans.py backend/tests/test_curated_more_live_reader.py backend/tests/test_curated_rest_sheet_cache.py -q", "exit": 0, "why": "9 passed in 3.07s (real 6.55s)"}
{"t": "pass 2", "stamp": "observed", "cmd": "make verify-static-changed BASE=c95b48ba5", "exit": 0, "why": "green for 30 file(s) against c95b48ba5; comments 0 unmarked added; sizes 30 checked 0 over budget 0 over ceiling; import-contracts green; context-map green"}
```

## 1. Where I started, and why there

Started at the brief and pinned c95b48ba5, read studio/backend rules, r2 plan/review, and inspected the existing cache, review, reel and reader tests. The first premise that mattered: `read_house_bundles()` composed/filtered the full corpus for each live-day module, and `cached_compose` did not bind strictness or validated hits.

## 2. The recon that paid, and the recon that did not

- Read `review.real_day_plans`, `real_cache.cached_plans/cached_bundle`, `compose_days._cached_once`, `reel.reuse_or_compose`, `cover.stored_for`, `page_png.miss_reason`, and `day_source.measured_day`; the measured-dir gap was real (loader read day_source.MEASURED while metadata/key read plain measured/<day>.json).
- Found budgets at full: compose_days 430/430, reel 503/503, test_compose_timings 58/58, stages 192, cover 205, plus review.py near 700. Split helper modules (day_input, cached_bundle, probes_digest, reel_diff) and moved timing tests rather than raising ceilings or compressing code.
- Recon that bought nothing: assuming block-row strict failure would propagate from station bundle_of; it is caught as a refusal, so compose_one now checks the style invariant under strict before station composition (ADR-0117 unchanged).
- Pre-existing neighbor red reproduced on base c95: `backend/tests/test_curated_dev_review.py::test_the_reel_styles_the_day_the_product_routes` returns `art.route None`.

## 3. Decisions, and what decided them

- **Live reader:** request `(LIVE_DESK_DAY,)` once, skip only when neither CORPUS nor REFETCHED is a directory, and require the mapping's exact key; empty/missing/duplicate keys fail. Fake sources spy the requested tuple, compare named vs full snapshot, and count station plans (named 1 vs full 2).
- **Probes digest:** separate `probes_key` under `backend/app/curated/probes`, length-framed sorted repo-relative paths/bytes, excluding `__pycache__`/pyc/pyo, including `pagelint_baseline.json`, rejecting symlink escapes; `_NOT_DATA` now says probes, and `engine_key` includes the probes digest plus composer fingerprint (which now covers the new cache modules).
- **Strict + hit validation:** `strict` is bound in `input_key` independently of variant/desks/cannot_serve; both picture passes pass it; reel forwards it to pending workers and no longer reuses previous output unless picture cache and bundle/frame structure validate. `read_valid_bundle` parses bundle/frame JSON, checks review schema, unique expected frame IDs, matching plan edition/frame/day, and legitimate null-plan refusals without requiring invented files; malformed/missing/mismatched is a miss, composer exceptions propagate.
- **One measured resolver:** `resolve_day_input` wraps `day_source.measured_day`; one key builder binds capture bytes + selected role + relative filename + selected bytes + overlay SHA separately; threaded into `review.one_day_edition/_one_edition/_edition_from_path/_corpus_plans`, `compose_one`, `_cached_once`, reel previous lookup, cover and page_png. `review.MEASURED` swap removed; selection is rechecked before publication; drift publishes nothing.
- **Rest reader:** only day-2026-12-01/02 without overrides use `cached_compose` with nightly/measured dirs, style/engine keys, desks/strict True, fixed rest variant, no picture retry; other days/overrides stay direct; validated hits prevent malformed entries; direct-vs-cached bundle/frame parity is asserted. The focused test uses a relabeled cheap real bundle to count 4 calls→2 builder entries without paying two 135s cold nights; the existing rest test still composes the real nights (1 passed in 187.61s; final per-night prewarm timed 137.97s + 163.28s).
- **Gated seams:** `backend/app/curated/probes/review.py`, `real_cache.py` and the mechanical citation update in `docs/adr/0095-a-source-has-one-name.md` are gated. They are **not** in a separate prerequisite commit: commit 7331c9563 contains all three alongside 22 other scripts/tests files (25 files total). All three gated seams are flagged for human review before merge. No shared cache, single-flight, slots, or plan-cache reroute.

## 4. Dead ends, with their price

- Tests importing `cache_helpers` failed pyrefly because scripts/edition_reel is the search path but tests/ is not; fixed with explicit ignore pragma, not a config widen.
- Adding expected frame checks initially made a stub composer hit miss because frame IDs were relabeled; fixed the test fixture to keep real plan schema and matching frame IDs, not the validator.
- One rest-sheet failure was a real 300s pytest timeout under shared CPU load on the two cold nights; ran the cache prewarm outside the per-test timeout and got the final warm receipt instead (cold nights 137.97s + 163.28s; warm test 1.01s).

**Cleanup.** Removed the base c95 extraction temp dir; no old worktrees/storage deleted; lane cache entries left warm in this worktree for review warm receipt; sidecar scratch is lane-local.

## 5. What I could not find

No existing single owner combined measured selection, cache identity, and hit validation across scripts and probes; I created small sibling modules rather than duplicating a second key formula. No measured paired cold-plan timing; 60–63s plan / ~55s live figures remain context, not paired controls. The pre-existing route-None neighbor red is not caused by this change (reproduced on c95 archive).

## 6. Where I waited

Waited through cold rest-sheet compositions (~138s Dec 1, ~163s Dec 2 under shared load), cold live bundle composition (~61s), and background land-suite CPU contention; no lock or network wait.

## 7. What I would delete, and what I would keep

Delete the old full-corpus live fixture reader path; keep the conservative key bindings and validated-hit gate even if a reader is later reverted to direct/full calls (the brief's safe-identity rule).

## 8. What I would tell the next lane, in three lines

Do not assume station `bundle_of` propagates strict FlowError; check style invariants before station composition if direct strict failure is required. Preserve `probes_key` as a separate digest — editing any file under backend/app/curated/probes changes the bundle key. Budget-split before adding tests to files already at 100%.

## 9. Honest numbers

- Pass-1 recorded receipts (not re-run in pass 2): named live test cold 2 passed in 60.78s; warm rerun 2 passed in 3.33s (real 8.61s); warm rest-sheet 1 passed in 1.01s (real 2.08s); cold rest prewarm nights 137.97s + 163.28s; earlier rest-sheet test passed 187.61s. The original combined "143 focused tests" line was a placeholder and is unmeasured; its slot is replaced by the exact pass-2 commands in the LOG (67 passed in 22.34s and 9 passed in 3.07s). Unevidenced: full-corpus live full-snapshot wall (not run; fake-source count shows 1 named plan vs full set).
- Pass-2 verified: restored docstrings in review.py and public helpers (review.py, compose_days.py, reel.py, day_input.py, cached_bundle.py, probes_digest.py, reel_diff.py), documented read_valid_bundle caveat, regenerated concepts; comments gate 0 added, sizes 0 over budget/ceiling, verify-static-changed BASE=c95b48ba5 green for 30 files.
- Friction: rest-sheet cold night composition costs 138s/163s under shared load and a two-night pytest run hit the 300s per-test timeout once; smallest fix is to compose/prewarm outside the per-test timeout or split cold nights, without relaxing the timeout. Also `check_sizes.py --write` refuses to raise a budget that pass 1 lowered below the base budget, even to restore removed docstrings; restored the base budget values for compose_days.py/reel.py then re-recorded their current sizes (393/447, both below base 430/503).
- Limits: gated backend/app/curated/probes/{review,real_cache}.py and docs/adr/0095 citation need human review before merge (all in 7331c9563, not a separate prerequisite commit); slice 1 intentionally leaves shared cache, single-flight, slots and plan-cache reroute out; selector gap: new test helpers/tests have no lake rows and were verified by focused pytest, not a full selection run.
- Pass-2 limit: docstring restoration changed the bytes of composer files, so pass-1 warm bundle-cache entries no longer match the current engine key; cold live (~60.78s) and cold rest-night (~137.97s/163.28s) heavy receipts were **not** re-run in pass 2. Recorded pass-1 timings are context, not re-measured here.
- Deferred 2a hardening (next slice / cache owner): cached_plans keys only the plan stage and measured-dir file sweep (no probes_key) and unpickles without envelope/cohort validation; cached_bundle does not bind desks_of/desks_stated/measured.stale in its variant and neither accepts explicit cache_dir overrides.
- Validator caveat: read_valid_bundle validates bundle/frame plan schema, unique expected frame IDs, plan edition/frame matches, refusal shape and date-from-day, but accepts a valid bundle from a different same-date edition because variant day stems carry no edition id and only minimally validates frame-box/kind schema. Documented in its docstring; no tightening test added.
- Test-coverage limit: rest-sheet direct-vs-cached parity is demonstrated with a relabeled watching-2026-11-28 stub for both nights; no real-night direct fresh compare was run. loop.py calls reuse_or_compose without picture_cache, so its validated previous-output shortcut is disabled there and relies on cached_compose hits.
- No cold-plan speedup claim; no test claims lake evidence (new tests have no lake rows yet); no full suite, full corpus audit or full-corpus compose was run.

## 10. Tools I did not use, and why

`make explain`: not_needed — the brief and repo files answered the contracts.
`make cost`: not_run — no spend decision in this local code slice.
`make verdict`: not_run — no merge/landing, lane only.
`make lanes`: not_used for editing — used for claims/discovery; ledger cap limited to 5 paths per claim.
