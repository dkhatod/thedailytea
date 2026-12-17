# STATE — lane extraction-probes-1 (alternative ways to get a site's data; adopt only what proves better)

Base = `origin/land/final5` @ `34d5c55b4`; stacked merge `lane/refresh-decisions-1` @ `0b368a6c6`
(youtube channel cache / substack archive module / fetch host budget / deferral). Merge conflicts
(`STATE.md`, `docs/projection-layer-design.md`, `evidence/projection/census*`, `scripts/{rederive,view,tip_stamps}.*`)
resolved to HEAD (base) and to be re-derived at the final commit. Worktree `/tmp/wt-ep1`;
branch `lane/extraction-probes-1`; worklog `evidence/worklogs/lanes/extraction-probes-1.md`; raw data
`/Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow/records/studies/data/extraction-probes-1/`;
ledger `records/studies/library-decisions-2026-12-17.md`; study `records/studies/extraction-probes-1-2026-12-17.md`.

## Candidates (probe row first: gets us / expected cost / metric + minimum delta)
1. YouTube: oEmbed / Atom feed vs 1.49 MB channel page + 15 shorts HEADs.
2. Substack: archive + posts API; fetch_story for truncated free posts; archive beyond 25.
3. RSS/fullstory: JSON-LD articleBody fallback; srcset at ingest; Wayback/Memento snapshot fallback.
4. Google News redirects: decoder vs current 302 follow.
5. WordPress REST `after=` on pool feeds.
6. Library probes: selectolax, extractor alternatives, aiolimiter, ORT batching, libvips.

## Next command
Run the YouTube live probe (sizes + wall for channel page / feed / shorts at 8) and write the probe rows.

## Last thing that worked
Merge committed `dd7302382`, conflicts resolved to base; network live (oEmbed 200/868 B, feed 200/17 878 B).
