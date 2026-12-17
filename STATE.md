# STATE — lane grab-completeness-2

**Status: complete on branch `lane/grab-completeness-2` (no merge, no push); tip bbd4f25e1.**
Base: `origin/land/final5` @ 34d5c55b4 + merge `lane/refresh-decisions-1` @ 0b368a6c6 (merge commit
894127268). Worktree `/tmp/wt-gc2`. Brief `harness-local/agent-workflow/briefs/grab-completeness-2.md`.
Skip OptMem. Worklog: `evidence/worklogs/lanes/grab-completeness-2.md`. Study:
`harness-local/agent-workflow/records/studies/grab-completeness-2-2026-12-17.md` (also copied to
the main checkout's `harness-local`).

## What landed
- `docs/adr/0091-amendment-04-never-defer-past-the-window-and-backfill.md` (gated tier, human
  merges): source deferral bounded by the source's retention window (1 min–30 d estimate from
  stored item history) → priority backfill in-run, bounded re-check inside window; backfill paging
  for RSS/Atom rel=next (3 pages + queued next) and Substack archive cursor (4 pages); honest
  closed source state + reasons; scorecard in grab-probe; caps audit (youtube duration owed,
  fullstory capped/evicted/refetched).
- `backend/app/services/refresh_defer.py`: `deferral_plan`, `source_windows`; `record_deferrals`
  returns backfill ids; `due_source_ids` oldest-owed-first.
- `backend/app/repositories/source_defer.py`: `recent_published` (item history).
- `backend/app/services/source_state.py` + `completeness.py`; `ingest_result.py`;
  `refresh_batch.py`; `edition_counts.frozen_sources`; `repositories/edition_pool.py`.
- `backend/app/plugins/feedpages.py`; `plugins/rss/rss/paging.py`; `plugins/youtube/youtube/durations.py`.
- `scripts/probes/grab_probe.py`: completeness scorecard per source and paper.

## Checks at the final code commit (061db8cb0 unless noted)
- Owning fast tests: 279 passed, 19 skipped; slow Postgres: 40 passed (both new DB proofs green).
- `check_sizes --changed --base 34d5c55b4`: 64 changed, 0 over budget, 0 over ceiling.
- `static_delta --base 34d5c55b4`: PASS (ruff, format, pyrefly, sizes all 0 introduced).
- `rederive` clean at 061db8cb0: census 97/89, reachable 306, report updated; walls read (sabotage
  46/47 red read, 1 baseline red, parameter-proofs 17/17, scenarios 49, parity 76) recorded.
- `tip-audit --require-tip`: 69/70 · 1 red · 0/4 walls STALE — only RED is the suite receipt
  (stale at 99eede796287), the lander runs `make land-suite`; four walls OK.
- seam gate PASS (3 checks: plugins, schema); `log-lint` clean for `grab-completeness-2.md` (target exit 1 is other lanes' reds).
- `make verify-changed BASE=34d5c55b4`: NOT run — `make impact-base` names the fallback
  (plugins opened by path → whole-suite `verify-fast`), which a lane must never start.

## Next command
Lander: review (gated: ADR-0091 am.04), merge, `make land-suite` at the merge tree for the suite
receipt, then `make rederive` for the stamps at that tree.
