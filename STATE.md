# STATE — lane refresh-decisions-1-pass2

Base: origin/land/final5 @ 34d5c55b4; stack merge lane/refresh-decisions-1 @ 0b368a6c6 (6eff7e829).
Worktree: /tmp/wt-rfd2. Brief: harness-local/agent-workflow/briefs/refresh-decisions-1-pass2.md.
Review spec: harness-local/agent-workflow/reviews/refresh-decisions-1.json (4 blockers, 11 gap items).

## Plan (red first for each)
1. Blocker 1: backend/tests/test_telemetry_source.py — mock SourceDeferRepository.next_fetch_at_map
   (async -> {}) and assert outcome "deferred"; pin the defer row written.
2. Blocker 2: remove 5 `# type: ignore` with proper typing (budget.py 1, test_fetch_budget.py 1,
   test_ingest_accounting.py 3) -> parity 380.
3. Blocker 3: the doc-citation sweep must read 0 bad citations (sabotage baseline green ->
   47/47); our merge keeps the tip doc's census_classes.py CLASSES citation, and this
   STATE page must not reintroduce the moved-symbol citation.
4. Blocker 4 + gap 8/9: re-quote completeness/floor/reader-wait/failing-sources numbers from
   tip/results.jsonl in study, both ADR amendments, STATE; fix prior 10x study drift.
5. Gap 5: ADR-0091 am.03 point 3 — make the ADR say the truth (single commit after run_ingest
   returns; the cut source's run rolls back; the deferral re-fetches) + test pinning it.
6. Gap 6: YouTube channel cache — feed 404 pops the cached key and retries the page lookup once;
   delete test.
7. Gap 7: tests pinning owed_rows wiring (image_extra_large/body/next + limit) and
   deferred.append(source_id) on CancelledError (next_fetch_at + skip on re-run).

## Next command
uv run pytest -q backend/tests/test_telemetry_source.py (red now; update mock -> green).

## Open question
ADR point 3: honest ADR wording vs per-source commit. Chosen: honest ADR (deferral re-fetches;
rows roll back) + a test that pins the rollback-and-defer behaviour.

## Last thing that worked
Merge lane/refresh-decisions-1 @ 0b368a6c6 onto 34d5c55b4: 8 derived conflicts resolved to tip,
CLASSES union keeps land_train + grab_probe rows; derived re-run next.
