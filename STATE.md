# STATE — lane/land-precheck-merged-1 (rot #4: fast merged-tree precheck)

**State: done at 2d829920f (tree clean, walls fresh at bd7de3139, every pin derived).**

## What this lane adds

- `scripts/land_precheck.py` (new, 328 lines) — six ordered bounded stages, stop at the first red,
  one line each with exit + seconds: `static` · `doc-freshness` · `static-delta` · `sizes` ·
  `owning-tests` · `derived-pins`. `--base <pre-merge sha>` required (exit 2 NOT MEASURED).
- `scripts/land_check.py` — a fourth mode `--precheck` (`make land-check BASE=<pre-merge sha>
  ARGS=--precheck`) and `pins(root, run, pins_only=True)`. Its six steps, its 900 s cap and
  `make land-suite` are **untouched**.
- `harness/scripts.toml` row + dated `[[raise]]`; census, scripts inventory, projection quotes and
  size pins re-derived at the tip.
- `scripts/tests/test_land_precheck.py` — 23 tests: injected-runner, one mutation per stage, and
  five real scratch-worktree cases.
- `docs/harness/LANDING.md` — "The merged-tree precheck, before the suite".
- `evidence/worklogs/lanes/land-precheck-merged-1.md` — the work log (## LOG + §1–§10).

## Next command

`make land-check BASE=<pre-merge sha> ARGS=--precheck` after the merge **and** the re-derivation;
then `make land-suite` for the receipt. Nothing is left running.

## Open questions

- The five scratch-worktree cases add ~3 min to `make land-suite` (95 + 65 + 23 + 4 + 3 s). A
  later lane could share one worktree across the four red cases.
- On a landing whose diff is as wide as this lane's own (23 test files attributed), the
  `owning-tests` stage is killed at its 240 s budget and says so: measured 421 s serial and 450 s
  with the suite's own `-n auto --dist loadfile`, so the width did not buy the time and the flags
  were reverted. `MAX_TEST_FILES = 25` is the other half of that bound.

## Last thing that worked

`uv run python scripts/verify_changed.py --base 08386e4eb` → green (static 19.7 s + tests
421.7 s, 23 test file(s)); `scripts/rederive.py` → every pin matches this tree; `tip_audit
--require-tip` → 86/87, 0 of 4 walls STALE (the one red is the land-suite receipt, which a lane
must not write).
