# STATE — lane refresh-10x-1 (source grab: measured, local work cut, wall decomposed)

Branch `lane/refresh-10x-1` from `origin/land/final5` = `90565a148`. Worktree `/tmp/wt-rf1`.

## Result

- Base warm grab wall p50 **12 373 ms** → tip **10 479 ms** (1.18×), 16-source dev pool, scratch DB, worker path.
  - local: parse CPU loop stall **1 345 → 0 ms** p50; picture header reads **2 013 → 1 130 ms** (1 → 4 in flight,
    allowance pinned to the row-ordered plan); DB ~60 ms/run unchanged (measured, no cut needed).
  - wall 10× is blocked by (1) ADR-0091 rule 4 story pacing sleep 9.0–9.4 s/run (owner-gated) and (2) youtube's own
    fan-out floor 3 559 ms. Projections + decisions: study §"The wall 10×".
- Identical stored items: fixed-input stub differential byte-identical (14 rows, sha256 `a32ffd6d…`); live
  back-to-back pair 196/196 rows, differences all upstream.

## Code (final)

- `backend/app/services/picture_headers.py` (new) — the run's header-read allowance, plan and sizes;
  `picture_sizes.py` re-exports them (644 → 398 lines).
- `plugins/substack/substack/__init__.py` + `archive.py` — parse and paid-post rebuild via `asyncio.to_thread`.
- `backend/app/plugins/fullstory.py` + `story_text.py` — story extraction via `asyncio.to_thread`.
- `plugins/rss` unchanged (its parse measured 0.6–2.7 ms).
- Probe `scripts/probes/grab_probe.py` (`make grab-probe`), registered beside `engine-ab`.
- Tests: `test_picture_header_reads.py`, `test_plugin_parse_offload.py`, `scripts/tests/test_grab_probe.py`,
  `scripts/tests/test_census_classes.py` (+ the census/explain/selftest/docs pins they moved).

## Checks (at the final tree)

- `make verify-static-changed BASE=90565a148` green (19 files); `check_sizes --changed --base 90565a148`: 0 over
  budget; seam gate passed (plugins domain = gated review note, no SDK function added);
  `rederive.py` clean: census 96, reachable live 304, report, wall stamps (sabotage 47/47, parameter-proofs 17/17,
  scenarios 49, parity green); `make tip-audit ARGS=--require-tip` **69/70** (one red = suite receipt, lander's);
  `make log-lint` red only from 30 pre-existing lane logs.
- `make verify-changed BASE=90565a148` fell back to the whole suite (a plugin file is opened by path, not imported);
  see the worklog §6.

## Study and raw data

`harness-local/agent-workflow/records/studies/source-grab-10x-2026-12-17.md` (+ `-proof.md`), raw in
`.../data/source-grab-10x-2026-12-17/` (`analyze.py` recomputes every table). Worklog
`evidence/worklogs/lanes/refresh-10x-1.md`.

## Next command

Re-run the tip probe on the final commit, copy raw data, commit, final `rederive.py` + report.
