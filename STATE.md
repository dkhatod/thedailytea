# STATE — lane extraction-probes-1 (alternative ways to get a site's data; adopt only what proves better)

Base = `origin/land/final5` @ `34d5c55b4`; stacked merge `lane/refresh-decisions-1` @ `0b368a6c6` (`dd7302382`,
conflicts resolved to base and re-derived at the final commit). Worktree `/tmp/wt-ep1`; branch
`lane/extraction-probes-1`; worklog `evidence/worklogs/lanes/extraction-probes-1.md`; raw data
`/Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow/records/studies/data/extraction-probes-1/`;
study `records/studies/extraction-probes-1-2026-12-17.md`; ledger `records/studies/library-decisions-2026-12-17.md`.
No merge, no push; commit on the branch; land-suite/verify-fast/verify-full never run.

## Decisions (13 candidates; probe → number → decision)
- **ADOPT:** YouTube + fetch-layer concurrency 8 → 16 (`HOST_CONCURRENCY`, `SHORTS_CONCURRENCY`):
  app-path p50 3 570 → 2 161 ms (−39.5 %), same `is_short` 15/15; red-first tests failed at 8, green at 16.
- **REJECT with numbers:** YouTube oEmbed/Atom-only (loses is_short 15/15, durations), InnerTube
  (private API, cold-only), Substack fetch_story on free posts (0 truncated; feed=API=page), archive
  >25 (no pagination, 25/25 overlap), JSON-LD articleBody (0/55), srcset at ingest (velvet 215→28
  reads but 3/24 lose the 1600 px form), Wayback (0 bodies; 300–4 809 ms), Google News decode (19/20
  resolve, 40 req / 7 128 ms vs 0 today), WordPress REST (2/16 hosts; 954 vs 485 ms), selectolax
  (−86 % parse, 0 ms off wall < 100 ms), readability/newspaper (F1 0.685/0.798 vs 1.0), aiolimiter
  (story stage already concurrent + paced), ORT batching (fixed batch 1; dynamic copy +56 % slower,
  masks not equal), libvips (absent; pictures 2.2 % < 5 % wall).
- **Merge re-derivation:** `explain_provenance` rows → JSON (700-line budget); 5 stack type ignores
  paid down (380 == frozen); `census_classes` grab-probe class + within 167; projection doc §1/§2/
  §3/§6 re-quoted (97 universe / 89 orphans; 23/27/39; 34+55; map 19 885 B; consumers
  86+87+94+45=312; wall inputs 37/62/111/40); `size_budgets.json` --write (14 lowered, 366 new);
  view baseline 19 885 B; wall stamps re-read (sabotage 46/47 1 baseline red, parameter-proofs 17/17 green,
  scenarios 49 green, parity 76 green).

## Next command
Nothing pending: lane is at its final commit; review/land is the manager's (`make land-suite` is the lander's).

## Last thing that worked
`make tip-audit ARGS=--require-tip`: 69/70 pass, 0 of 4 walls STALE; the single red is the expected
suite receipt at 99eede796287 (never run land-suite in a lane). `make verify-static-delta BASE=34d5c55b4`
PASS; seams passed; `extraction-probes-1.md` log green; owning tests passed. `verify-changed BASE=34d5c55b4`
refuses to scope (merged plugin load sites opened by path → whole-suite fallback, skipped per standard);
scoped `--base dd7302382`: 117 test files, 924 passed, 1 failed (`edition_reel test_scenarios` needs the
gitignored `anilist-art/round5-source.json`, absent in the main checkout too — pre-existing).
