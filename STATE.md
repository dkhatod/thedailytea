# STATE — lane extraction-probes-1-pass3 (remove the stale citation the final STATE note added; prove the citation sweep green at the final commit)

Base = `lane/extraction-probes-1-pass2` @ `79b754cb9` merged with `origin/land/final5` @ `ab6df69e9`
(merge commit; derived/docs/pins resolved to final5, `explain_provenance.py` kept as the rows-JSON
loader with final5's row drops applied to the JSON, `trial_report.py` merged, `STATE.md` kept --ours),
then re-derived at the final commit. Worktree `/tmp/wt-ep1p3`; branch `lane/extraction-probes-1-pass3`;
worklogs `evidence/worklogs/lanes/extraction-probes-1.md` (pass 1) and
`evidence/worklogs/lanes/extraction-probes-1-pass2.md`; raw data
`/Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow/records/studies/data/extraction-probes-1/`;
study `records/studies/extraction-probes-1-2026-12-17.md`; ledger
`records/studies/library-decisions-2026-12-17.md`. No merge, no push; commit on the branch;
land-suite/verify-fast/verify-full never run.

## Decisions
- **Blocker closed:** pass-1's worklog line 144 names a test the explain consumer grep matches;
  after merging final5 and committing this pass's worklog, the census is re-derived at the final
  commit (universe 96; explain 101 = 43 code + 14 docs + 21 tests + 23 records; selftest 90;
  tip-audit 114; the fourth tool 46; sum 351), and `docs/projection-layer-design.md` §6 /
  `scripts/view.py` re-quoted by `rederive.py`. `test_projection_census.py` is green at the final
  commit.
- **Concurrency adoption stands:** `HOST_CONCURRENCY = 16`, `SHORTS_CONCURRENCY = 16`; app-path p50
  3 570 → 2 161 ms, per-video `is_short` map identical 15/15 (`yt_app_probe.json`).
- **Followups taken:** `test_fetch_budget.py` now asserts `HOST_BURST == 8` and
  `HOST_RATE_PER_S == 32.0` (mutations 8→16, 32→64 red); `yt_app_probe.json` stores the
  per-video `id → is_short` map (15/15 live re-run); study/ledger cite `srcset_probe3.json` rows
  (1456×1456→1600×1600, 1456×1007→1600×1106, 1456×983→1600×1080) instead of the unsaved theankler
  example; selectolax rejection cites article_blocks p50 22.8 ms + off-loop parse (no wall delta
  claimed); `substack_probe2.json` stores the returned slug lists (25/25 overlap on page2/before).
- **Merge re-derivation:** `check_sizes --write` filtered to the 50 touched code paths (14 lowered,
  28 added; the 247 sub-50 rows kept), both ≥50 pins moved (`PINNED_ROWS_50`, `PINNED_WRITTEN_50`);
  report and wall stamps refreshed at the committed tree.
- **Merge defect fixed:** the projection doc's citation to the old provenance source line pointed
  past the end after pass 1 split the rows into `scripts/explain_provenance_rows.json`; re-pointed to
  `scripts/explain_provenance_rows.json:863` (the tip-audit row). Pass3 removed the stale backticked
  citation in this STATE note that had re-broken `check_doc_citations.py` at `79b754cb9`; the sweep
  exits 0, sabotage 47/47 BITE green (was 46/47, 1 BASELINE RED).
- **Pass3 merge onto final5:** 4 dropped targets removed from the provenance rows JSON
  (`dead-names`, `faces`, `reel-serve`, `reel-warm`) and the tip-audit row takes final5's
  `ci:verify.yml` invoker; `trial_report.py` keeps `grab-probe` and drops `faces` (budget 695 -> 691,
  both >=50 pins moved); census-budget fixtures in the projection-quote and land-train tests move
  19777 -> 19801; this STATE names none of the consumer-grep words the land-train page omits,
  so the page swap keeps the census counts stable; re-derived at the final commit.

## Next command
Nothing pending: lane at its final commit; re-review and landing are the manager's (`make land-suite`
is the lander's).
