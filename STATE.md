# STATE — lane extraction-probes-1 (alternative ways to get a site's data; adopt only what proves better)

Base = `origin/land/final5` @ `34d5c55b4`; stacked merge `lane/refresh-decisions-1` @ `0b368a6c6` (`dd7302382`,
conflicts resolved to base and re-derived at the final commit). Worktree `/tmp/wt-ep1`; branch
`lane/extraction-probes-1`; worklog `evidence/worklogs/lanes/extraction-probes-1.md`; raw data
`/Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow/records/studies/data/extraction-probes-1/`;
study `records/studies/extraction-probes-1-2026-12-17.md`; ledger `records/studies/library-decisions-2026-12-17.md`.

## Decisions (probe → number → decision; 13 candidates)
- **ADOPT:** YouTube + fetch-layer concurrency 8 → 16 (`HOST_CONCURRENCY`, `SHORTS_CONCURRENCY`);
  app-path p50 3 570 → 2 161 ms (−39.5 %), same is_short 15/15; red-first tests failed at 8, green at 16.
- **REJECT with numbers:** YouTube oEmbed/Atom-only (loses is_short 15/15, durations), InnerTube
  (private API, cold-only), Substack fetch_story (0 truncated free posts), archive >25 (no
  pagination, 25/25 overlap), posts API (feed=API=page), JSON-LD articleBody (0/55), srcset at
  ingest (velvet 215→28 reads but 3/24 lose larger form), Wayback (0 bodies, 300–4 809 ms),
  Google News decode (19/20 resolve, 40 req/7 128 ms vs 0), WordPress REST (2/16 hosts, 954 vs
  485 ms), selectolax (0 ms off wall < 100 ms), readability/newspaper (F1 0.685/0.798 vs 1.0),
  aiolimiter (already concurrent+paced), ORT batching (fixed batch 1; dynamic +56 % slower,
  masks not equal), libvips (absent; 2.2 % < 5 % wall).

## Next command
Run checks on the final commit: owning tests, `make verify-changed BASE=34d5c55b4`,
`make check-sizes-changed BASE=34d5c55b4`, `make verify-static-changed BASE=34d5c55b4`,
`make verify-static-delta BASE=34d5c55b4`, seam `harness.py check --fail-on-seam --base 34d5c55b4`,
`uv run python scripts/rederive.py` at the clean final commit, `make tip-audit ARGS=--require-tip`,
`make log-lint`.

## Last thing that worked
Concurrency-16 commit `55279dadd`: red-first proof (2 failed at 8) → green (6 passed at 16); app-path
probe recorded `records/studies/data/extraction-probes-1/yt_app_probe.json`.
