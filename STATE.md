# STATE — lane/land-precheck-merged-1 (rot #4: fast merged-tree precheck)

**State: feature complete, proofs green, in the final verification pass.**

## What this lane adds

- `scripts/land_precheck.py` (new, 328 lines) — six ordered bounded stages, stop at the first red,
  one line each with exit + seconds: `static` · `doc-freshness` · `static-delta` · `sizes` ·
  `owning-tests` · `derived-pins`. `--base <pre-merge sha>` is required (exit 2 NOT MEASURED).
- `scripts/land_check.py` — a fourth mode `--precheck` (the lander's verb:
  `make land-check BASE=<pre-merge sha> ARGS=--precheck`) and `pins(root, run, pins_only=True)`.
  Its six steps, its 900 s cap and `make land-suite` are **untouched**.
- `harness/scripts.toml` — `land_precheck` row + dated `[[raise]]`; census/inventory/quotes/size
  pins re-derived at the tip.
- `scripts/tests/test_land_precheck.py` (23 tests: 17 injected-runner + 1 mutation per stage + 5
  scratch-worktree cases).
- `docs/harness/LANDING.md` — the new section "The merged-tree precheck, before the suite".
- `evidence/worklogs/lanes/land-precheck-merged-1.md` — the work log (## LOG + §1–§10).

## Next command

`make walls-refresh` is running detached (`/tmp/lpm1-walls.log`); then commit
`scripts/tip_stamps.json`, re-derive once more, then `uv run python scripts/tip_audit.py
--require-tip` and `uv run python scripts/verify_changed.py --base 08386e4eb`.

## Open question

The scratch-worktree cases add ~3 min to `make land-suite` (95 + 65 + 23 + 4 + 3 s). Kept: they are
the only proof that the precheck sees a defect on a real tree. A future lane could share one
worktree across the four red cases.

## Last thing that worked

`uv run python -m pytest scripts/tests/test_land_precheck.py -q -p no:randomly` — 23 passed:
the precheck reds on an E501 in 0.1 s, an expired page in 4 s, a failing owning test in 23 s, a
stale derived pin in 65 s; a clean landing with its pins re-derived is **6 of 6 green in 41.5 s**.
