# STATE — lane refresh-decisions-1-pass2

**Status: complete on branch `lane/refresh-decisions-1-pass2` (no merge, no push).**
Base: origin/land/final5 @ 34d5c55b4; stack merge lane/refresh-decisions-1 @ 0b368a6c6 (6eff7e829).
Worktree: /tmp/wt-rfd2. Brief: harness-local/agent-workflow/briefs/refresh-decisions-1-pass2.md.
Review spec: harness-local/agent-workflow/reviews/refresh-decisions-1.json (4 blockers, 11 gap items).

## Blockers closed (red -> green)
1. `backend/tests/test_telemetry_source.py`: the stale AsyncMock session was red at the tip
   (`TypeError: 'coroutine' object is not iterable`) and asserted the old `cancelled` outcome. The
   test now fakes `SourceDeferRepository` and pins: callback outcome `deferred`, defer row at
   fixed now + `DEFER_AFTER_S` (300 s), and the defer session committed (1 commit). Red at tip,
   green (1 passed).
2. Parity wall: the 5 new `# type: ignore` removed with real typing (`budget.py` sleep type
   `Awaitable[object]`, `test_fetch_budget.py` unused `**kwargs` dropped, `test_ingest_accounting.py`
   `cast(HostContext, ...)` and `cast(LoadedPlugin, ...)`). Parity trio 76 passed; the frozen
   count reads 380.
3. Sabotage baseline doc-citation green: the tip doc already cites `census_classes.py::CLASSES`;
   `scripts/check_doc_citations.py` reads 0 bad citations. §6's provenance line citation moved to
   `scripts/explain_provenance_rows.py:606` after the split.
4. Completeness figures re-quoted from
   `harness-local/agent-workflow/records/studies/data/source-grab-decisions-2026-12-17/tip/results.jsonl`
   in the study, ADR-0091 am.03, ADR-0009 am.01 and here: cold issue 0 offered 202, stored_new 202,
   pending 64, pictures_skipped 217; warm pending 45 -> 25 -> 6 -> 1 -> 0 (guardian 26 -> 16 -> 6 ->
   1 -> 0; rss:feeds 19 -> 9 -> 0); sources_deferred 0 in every issue.

## Gap items
5. ADR-0091 am.03 point 3 corrected to the tested truth: one transaction per source committed only
   after `run_ingest` returns; a finished source keeps its rows, the cut source's uncommitted run
   rolls back, and the deferral (own committed session) retries after `DEFER_AFTER_S`. Tests in
   `backend/tests/test_refresh_defer_db.py` (rollback + deferral) and
   `test_substack_refresh_db.py::test_a_slow_source_is_cut_off_at_the_deadline`.
6. YouTube channel cache: a feed 404 for a handle/c/user/video link with a cached id pops the
   cached key and re-reads the page once (`_via_feed(..., fresh=True)` -> `channel_from_page`
   re-reads); test `test_a_stale_cached_channel_id_is_refreshed_when_its_feed_answers_404` red
   before (returned TypedFailure unreachable), green after; file 863 lines (budget 865).
7. Mutation guards: `test_owed_rows_walks_every_slot_and_respects_the_limit` reds when `owed_rows`
   is reverted to lead-only (verified M8: 1 failed then restored 4 passed); removing
   `deferred.append(source_id)` from refresh.py reds 3 tests (telemetry + both DB deferral tests),
   restored green.
8. Floor honesty: study + ADR-0091 am.03 restate the floor per issue (network_floor_ms 2747.6
   youtube, 4028.0 youtube, 3587.4 youtube, 3350.4 guardian, 2348.4 youtube; p50 3350.4 is 84 %
   ranged header reads: 2818.4 of 3350.4, 27 reads, origin 532.0; p50 excluding ranged reads
   2747.6). Reader wait warm range 9.7-28.1 ms p50 11.6; cold issue 0 reader wait 9114.3 ms. Five
   dev-pool sources fail both base and tip with 0 items: website:Astralcodexten.com and
   website:Smitten Kitchen (plugin_crash); rss:ddsfasdfasdf and rss:sknvslkdnvklsdnv (unreachable);
   rss:Nasa.gov (parse_error).
9. Prior study drift fixed in the untracked
   `harness-local/agent-workflow/records/studies/source-grab-10x-2026-12-17.md` (both this worktree
   and the main checkout copy): warm guardian reads 61.4 -> 58.0 ms/read mean (median 61.3 -> 47.4);
   youtube warm net 3.74-5.05 s.

## Merge and derived re-quotes
- Merge lane/refresh-decisions-1 @ 0b368a6c6 onto 34d5c55b4 (6eff7e829): conflicts resolved to the
  tip, `CLASSES` union (land_train + grab_probe), census.py takes the tip package import.
- Size-ceiling re-derivations: `scripts/explain_provenance.py` hit 701/700 with both land-train and
  grab-probe rows -> split rows to `scripts/explain_provenance_rows.py` (696) and the public door
  re-exports; `evidence/projection/census_classes.py` hit 171/167 -> `different` rows moved to
  `census_classes_different.py` (88) and CLASSES merges; DB deferral tests moved to
  `backend/tests/test_refresh_defer_db.py`; youtube fix fits 863/865.
- Census 97 universe / 89 orphans (23 view / 27 one-off / 39 different; 34 renderer + 55 printer),
  reachable live 307, EXPECTED 174, explain map 19 885 B, explain catalogue 113 targets / 75
  non-gate, consumers explain 86/42, selftest 85/30, tip-audit 94/27 docs 5 (STATE names the wall),
  scorecard 44/19, sum 309; wall inputs parameter-proofs 69 / scenarios 120. Doc §1/§2/§3/§6
  re-quoted; `view` full_budget_bytes 19 885; concepts ledger 2639.

## Checks
- Owning backend tests (17 files incl. DB deferral/rollback + plugin tests): 63 passed + 153 passed.
- Parity trio: 76 passed (type-ignore population 380). Projection/census/explain/blind/sizes/rederive
  scripts tests green; `test_check_sizes_write_tree` pins re-pinned for the split files.
- `static_delta --base 34d5c55b4`: PASS (0 introduced); `check_sizes --changed --base 34d5c55b4`:
  54 changed, 0 over budget; seam gate passed (plugins + schema checks executed).
- `make verify-changed BASE=34d5c55b4` fell back: `--plan` names plugin files opened by path
  ("load site: plugins/rss/rss/__init__.py, plugins/substack/substack/__init__.py,
  plugins/youtube/youtube/__init__.py is opened by path, not imported") and the whole-suite fallback
  was not run in the lane (HEAD: never verify-fast/full in a lane); owning tests + walls run instead.
- `rederive.py` at the final commit fa9... (clean): census 97, EXPECTED 174, reachable live 307,
  report --check green, 0 of 4 walls stale.
- Walls re-read at 409fb8a28 (green each): sabotage 47/47 BITE exit 0 (136.1 s), parameter-proofs
  17/17 (65.4 s), scenarios 49 (6.9 s), parity 76 passed (11.9 s); stamps committed alone
  (fa8722300). `tip-audit --require-tip`: 69/70, 0 of 4 STALE, only red = the suite receipt
  (lander's `make land-suite`).
- `log-lint`: this lane's log passes (not in the red list; 36 pre-existing red histories).

## Next command
Lander: review, merge, land-suite for the suite receipt at the merge tree, push. Gated tier: both
ADR amendments need a human review; followups remain in the study.
