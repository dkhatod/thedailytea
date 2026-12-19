# lane/land-train — worklog

## Where I started

Worktree `/tmp/wt-landtrain` on `lane/land-train` from `origin/land/final5` = `c7178e1f5`
(brief offered `/tmp/wt-lt`; that path was already another lane's worktree — `lane/lake-truth` —
so the train's tree went to `/tmp/wt-landtrain` and its own runs create `land-train-*` temp
worktrees). Read `docs/harness/HEAD.md`, the brief, `HOWTO-change.md`, `REVIEW.md`,
`scripts/land_check.py`, `scripts/review_verdict.py`, `scripts/rederive.py`,
`scripts/tip_stamps.py`, the Makefile's `land-check`/`land-suite`/`tip-audit`/`walls-refresh`
block and `scripts/explain_targets.py` / `explain_non_gates_lane.py` / `explain_provenance.py`.

## The recon that paid

- `git branch -r --contains 465b402b9` (the parallel land-suite commit): **not landed**, so
  `land_check.suite_argv` does not exist at this base. That changed the design: the train calls
  `land_check.run_suite(tree)` instead of re-spelling the pytest argv, so the parallel argv from
  `lane/land-suite-parallel` arrives for free when it lands (verified: the function is added
  there at `scripts/land_check.py`).
- `git merge-tree --write-tree --name-only <floor> <lane>` on all 25 reviewed-clean lanes
  (read-only prediction): 22/25 conflict on `STATE.md`, 22 on `census.json`, 22 on
  `tip_stamps.json`, 15 on hand-maintained `docs/projection-layer-design.md`, 5 on
  `scripts/tests/test_check_sizes_write_tree.py`, 5 on `docs/concepts.md`. That measurement is
  why `STATE.md` is `TRAIN_OWNED` (the train *is* the lander and writes its own page) and why the
  rest stays a stop: a strict "rederive outputs only" train would have stopped at merge 1 on the
  current queue.
- `scripts/tests/test_kit_receipts.py` / `KIT_GUARD`: `land-check`/`land-suite` do not carry
  the recorder guard, so `land-train` does not either.
- `check_sizes` budgets: `explain_provenance.py` was 699/700; the new `Provenance` row had to be
  the file's one-line style (700/700 after), and `evidence/projection/census.py` was 929/929 —
  its recorded debt reason says "split it if it grows", so `CLASSES` moved verbatim to
  `evidence/projection/census_classes.py` (929 → 782 lines, new file 167 < 700 ceiling).

## Recon that did not pay

- Reading `scripts/land.sh` (the lander runbook): it lives only in the gitignored
  `harness-local/agent-workflow/land.sh` and describes the single-lander rebase flow; the train's
  steps come from the brief + `land_check.py`, so the runbook added no constraint.
- `grep rederive` for a "rederive owners list": there is no such list in the tree; the derived
  set is the constants `rederive.py`, `report.py` and `tip_stamps.py` already export, and
  `land_train.DERIVED` imports them rather than restating the paths.
- Trying to run `make verify-changed BASE=origin/land/final5`: the shared repo's
  `origin/land/final5` moved mid-lane to `480625e49` (land-q58 landed `lane/selection-cost-pass2`),
  so that base shows my older tree as reverting another lane's landing and the selector fell back
  to the whole suite (exit 2 on pre-existing lint-imports + one suite red). The lane's base is its
  start sha `c7178e1f5`; that is the base quoted everywhere below.

## Dead ends and their price

- First `git coworktree add` into `/tmp/wt-lt` collided with an existing worktree (~10 s), and the
  failed add left the `lane/land-train` branch behind, so the retry attached it via
  `git coworktree add /tmp/wt-landtrain lane/land-train`.
- Wrote `scripts/land_train.py` with a `tempfile.mkdtemp(dir=str(worktree_parent or None))`
  (`dir="None"` on a real run) — caught by the CLI seam test, fixed before commit (~1 min).
- `check_sizes --changed` red on `evidence/projection/census.py` (933 > 929 after the CLASSES
  row, then 930 > 929 after shrinking it to one line): two tries at the row before the split.
- First `make sabotage` read 42/43 "1 BASELINE RED" at a dirty tree (uncommitted
  `harness/selftest.toml` + `tip_stamps.json`); re-read at the committed tree: 43/43 BITE, exit 0.
- `parameter-proofs` red at `n_provenance.py: 707 lines, budget 700` — that was the proof's own
  temp probe naming `scripts/explain_provenance.py` at 707 lines (the 8-line `Provenance` row);
  the one-line row took it back to 700/700 and the proof went 17/17.
- First `make land-suite` at the tip: red on 3 of 1 868 in `scripts/tests` (752.9 s, 1 861 passed,
  4 skipped) — all three were my change: `test_check_sizes_write_tree` (new >=50 file
  `census_classes.py` unrecorded -> `check_sizes.py --write evidence/projection/census_classes.py`
  and `PINNED_WRITTEN_50` re-pinned), `test_trial_report` (new `land-train` target missing from
  `trial_report.NOT_A_TOOL`), `test_view` (`view.py`'s census `full_budget_bytes` 18 327 -> 18 339).
- `scripts/rederive.py` is at 214/214 lines: adding two docstring lines made `check_sizes --write`
  refuse a raise; the table row went back to two lines naming `census_classes.py`.
- First sabotage read after the census split: 42/43, the one BASELINE RED was
  `doc-citation-symbol` on `census.py::CLASSES` in `docs/projection-layer-design.md:48` and
  `scripts/rederive.py:91`; both citations now name `census_classes.py::CLASSES` -> 43/43 BITE.

## What I could not find, and where I waited

- No `scripts/land.sh` in the tracked tree (gitignored under `harness-local`).
- Waited once on the verify-fast suite (~305 s) to see the suite red the moved-base
  `verify-changed` fallback reported; the background run's tail is what tells mine from base's.

## The one deletion I believe in

Nothing deleted in code. The census split is a move, not a deletion: `CLASSES` lives in
`evidence/projection/census_classes.py` and `evidence/projection/census.py` imports it as
`evidence.projection.census_classes` (namespace package; no `sys.path` hack, no pyrefly
suppression). `census.json` is byte-identical before/after the split.

## Three lines for the next lane

1. `land_check.suite_argv` exists only once `lane/land-suite-parallel` lands; `land_train.py`
   calls `land_check.run_suite`, so the parallel argv is inherited without touching the train.
2. `STATE.md` is `TRAIN_OWNED`; `docs/concepts.md` (regenerated by `scripts/concepts.py --write`)
   is **not** in `rederive.py`, so a branch whose `concepts.md` conflicts stops the train — adding
   that writer to `rederive.py` is the next train-width win.
3. `scripts/explain_provenance.py` is at 700/700 after the `land-train` row: the next target
   classification there needs the table split out, not a shorter row.

## Estimates

- The train's saving on the queued 24 lanes (one suite per train instead of per landing):
  evidenced by the floor's own numbers (suite 284–380 s, land-check ~4 min per landing in the
  brief's premise) — **unevidenced by me** (no real train was run this lane: no merge, no push).
- The four wall reads at this tip cost 190.1 s of the rederive (sabotage 106 s,
  parameter-proofs 52 s, scenarios 5 s, parity 10 s): **evidenced** (`walls-refresh` output).
- Owning tests `scripts/tests/test_land_train.py`: 18 tests, 14.1 s on a temp git repo with a
  bare origin: **evidenced**.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-16T21:05:12-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git branch -r --contains 465b402b9", "why": "the parallel land-suite commit is not landed, so land_check.suite_argv does not exist at this base"}
```
