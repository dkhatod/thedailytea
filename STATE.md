# STATE — lane refresh-decisions-1-pass2

Base: origin/land/final5 @ 34d5c55b4; stack merge lane/refresh-decisions-1 @ 0b368a6c6 (6eff7e829).
Worktree: /tmp/wt-rfd2. Brief: harness-local/agent-workflow/briefs/refresh-decisions-1-pass2.md.
Review spec: harness-local/agent-workflow/reviews/refresh-decisions-1.json (4 blockers, 11 gap items).

## Blockers closed
1. `backend/tests/test_telemetry_source.py`: the stale mock (`next_fetch_at_map` on an AsyncMock
   session) is replaced with a fake `SourceDeferRepository`; the test pins outcome `deferred`, the
   defer row at now + `DEFER_AFTER_S` (300 s), and the committed defer session. Red at tip
   (`TypeError: 'coroutine' object is not iterable`), green now.
2. `# type: ignore` ratchet: 5 new ignores removed with real typing (`budget.py` sleep type,
   `test_fetch_budget.py` unused `**kwargs`, `test_ingest_accounting.py` `HostContext` cast and
   `LoadedPlugin` cast). Parity wall reads 380.
3. Doc-citation sweep: the tip doc already cites `census_classes.py::CLASSES`; our own STATE wording
   reintroduced an ambiguous citation and was reworded (`check_doc_citations.py` exit 0).

## Gap items closed
5. ADR-0091 am.03 point 3 corrected to the truth: one transaction per source committed after
   `run_ingest` returns; a finished source keeps its rows, the cut source's run rolls back and the
   deferral (own committed session) retries it. Tests:
   `test_a_cut_source_rolls_back_its_uncommitted_rows_and_keeps_its_deferral`, plus the extended
   `test_a_slow_source_is_cut_off_at_the_deadline` (next_fetch_at ~now+300 s; second run skips).
6. YouTube channel cache: a feed 404 for a handle/c/user/video link pops the cached channel id and
   re-reads the page once (`_via_feed` retried flag); `channel_from_page` uses the same key helper.
   Test: stale cached id + feed 404 -> page re-read, new id cached.
7. Mutation guards: `owed_rows` test walks `image_extra_large`, body and `next` slots and respects
   `limit` (reverting to lead-only reds it); removing `deferred.append(source_id)` reds the
   telemetry and DB deadline tests (3 failed, restored 3 passed).

## Numbers re-quoted from `records/studies/data/source-grab-decisions-2026-12-17/tip/results.jsonl`
- Completeness: cold issue 0 offered 202, stored_new 202, pending 64, pictures_skipped 217; warm
  pending 45 -> 25 -> 6 -> 1 -> 0 (guardian 26 -> 16 -> 6 -> 1 -> 0; rss:feeds 19 -> 9 -> 0);
  sources_deferred 0 every issue.
- Floor: per-issue network_floor_ms 2747.6 (youtube), 4028.0 (youtube), 3587.4 (youtube),
  3350.4 (guardian; 2818.4 = 84 % ranged header reads of 27 reads, origin-only 532.0), 2348.4
  (youtube). p50 3350.4; excluding ranged reads p50 2747.6.
- Reader wait warm 12.6, 11.6, 9.7, 10.7, 28.1 -> p50 11.6, range 9.7-28.1; cold issue 0 9114.3 ms.
- Five dev-pool sources fail both base and tip with 0 items: website:Astralcodexten.com,
  website:Smitten Kitchen (plugin_crash); rss:ddsfasdfasdf, rss:sknvslkdnvklsdnv (unreachable);
  rss:Nasa.gov (parse_error).
- Prior study drift fixed in the untracked `source-grab-10x-2026-12-17.md` (61.4 -> 58.0 ms/read
  mean, median 47.4; youtube 3.74-5.05 s warm net) in this worktree and the main checkout copy.

## Derived at the merged tree
- census 97 universe / 89 orphans (23 view / 27 one-off / 39 different; 34 renderer + 55 printer),
  reachable live 306, explain map 19 885 B, explain catalogue 113 targets / 75 non-gate;
  doc §1/§2/§3/§6 re-quoted, view `full_budget_bytes` 19 885; `CLASSES` union keeps land_train +
  grab_probe rows; EXPECTED 173.

## Next command
Commit, re-run `rederive.py` on the clean tree (concepts + report + stamps), re-read the four walls
at the final commit (sabotage 47/47, parity 380, parameter-proofs, scenarios), `tip-audit
--require-tip`, `verify-changed BASE=34d5c55b4`, sizes/static/seam, log-lint.

## Open question
None blocking; the walls-refresh recipe will be run at the final commit.
