Lane `corpus-quality-gate-1` · branch `lane/corpus-quality-gate-1` · base `746ebe584` · worktree `/tmp/wt-cqg1`
Lane start read the brief, `docs/harness/HEAD.md` and the 19 Dec curation-quality audit; no
OptMem. Started with red-first tests, committed inside the first few minutes.

## What landed

- `scripts/skip_guard.py` owns `CORPUS_RE`/`is_corpus_guard` (\bcorpus\b, case-insensitive) and
  `corpus_skipped(rows)` (outcome skipped, reason_code not xfail, reason names corpus).
- `scripts/land_rows.py::corpus_skipped` counts those rows from the observed `test_results` lake
  rows; `scripts/land_check.py::run_suite` writes integer `corpus_skipped` into
  `evidence/suite_green.json`, prints `land-suite: N corpus-guarded test(s) skipped (private corpus
  absent) — curation table not measured here`, and refuses a truth run reporting corpus skips while
  the corpus dir exists in this tree. `suite_green` refuses a receipt with no integer
  `corpus_skipped` or one reporting corpus skips on a corpus-present tree, and prints the named line
  when the count is >0. Existing fresh-clone receipt backfilled with the measured 197 corpus-guarded
  skips.
- `scripts/land_suite_config.py` owns `CORPUS_DIR` (`harness-local/corpus/real`),
  `CORPUS_QUALITY_FILES` (the audit's 20 files), `corpus_present`, `corpus_skip_line` and
  `corpus_argv` (reuses `suite_argv`). `scripts/land_corpus.py` (new library; split for the
  700-line ceiling; `harness/scripts.toml` row + dated raise, ceiling 210 -> 211) owns
  `run_corpus` / `corpus_step`: absent corpus refuses exit 2 NOT MEASURED for `make land-corpus` /
  `--corpus`, runs the 20 files with `--junitxml` + `skip_guard.junit_refusal` when present, reds
  on any red test, writes `evidence/corpus_quality.json` only when green; `corpus_step` in
  `run_checks` is exit 0 with the loud NOT MEASURED line when absent (CI) and runs/reds when
  present. `land_check` now sequences eight steps (corpus-quality last); `make land-corpus`.
- Docs: `docs/harness/LANDING.md` new corpus-quality section + lander duty,
  `docs/harness/HOWTO-tooling.md` corpus paragraph, `docs/testing-and-deployment.md` floor stage
  count, Makefile receipt shape; `scripts/explain_non_gates_lane.py` classifies `land-corpus`
  (`SURFACE_PINS` targets 117 -> 118); sabotage `context-map-check` anchor follows the moved
  verified date.
- Honest note: the corpus stage is red-capable. At `746ebe584` with the private corpus the audit
  measured **35 assertion reds (6 A / 20 B / 9 C)**; two named files are slow under load:
  `test_curated_video_credit` 220.7 s and `test_curated_rhythm_corpus_order` 334.1 s (stage budget
  1800 s). The full 20-file corpus run was not repeated in this lane; the red-path proof is a real
  deliberately red test in a named corpus file (`test_a_deliberately_red_corpus_test_reds_the_corpus_stage`).

## Recon that paid

- Read the settled design in the brief's "Recon carried forward"; confirmed the truth run id in the
  old receipt is absent from the shared lake, so measured the fresh-clone receipt's corpus skip count
  by running corpus-guard files with the corpus env absent (78 files: 157 skipped corpus rows) plus
  16 extra backend + 2 edition files (3 more), and the 11 hardcoded-path files in a corpus-free
  `git archive` tree (38, one overlap) = **197**.
- `scripts/land_check.py` was 688 lines and would have crossed 700; moved the unused
  `_junit_counts` helper to `land_corpus` where it is used and inlined `_observer_junit`; land_check
  ends at 699/700, scripts/land_corpus.py 144 lines.

## Recon / paths that did not pay

- Full `pytest` on all 104 candidate corpus files with absent env exceeded the 120 s tool budget
  mid-run; narrowed to the guard files + extra backend/edition files and measured the hardcoded-path
  files in a corpus-free archive instead.
- Running `rederive.py` on a dirty tree updates source pins but skips report/stamps; rederive twice
  after commits (report page and inventory last-change date drifted once each).

## Dead ends, prices, next lane

- `make land-suite` cannot be re-earned in this worktree: the private corpus is present and the
  audited 35 reds are real; the committed receipt is stale for the changed tree and the lander
  refreshes it on a clean corpus-free tree.
- The sabotage `context-map-check` anchor hardcodes the verified date of
  `docs/testing-and-deployment.md`; bumping that page's verified date for the Makefile move broke
  the anchor (caught by `tip-audit`), fixed in the same lane by moving find/replace to 19/18 Dec.
- Next lane: land the curated-fix lane (class B/A/C) before or with this gate; then run
  `make land-corpus` in the repo-context tree and `make walls-refresh` after the final docs commit.
- Estimates: receipt backfill 197 (evidenced by the three junit runs above); slow-file costs carried
  from the audit (evidenced there, not re-timed here); 35 red count carried from the audit at the
  same sha (evidenced there).

## Proof (commands run in /tmp/wt-cqg1)

- `uv run python -m pytest scripts/tests/test_land_corpus.py scripts/tests/test_land_check.py
  scripts/tests/test_land_check_sizes.py scripts/tests/test_land_check_review.py
  scripts/tests/test_land_suite_scope.py scripts/tests/test_skip_guard.py -q` → 57 passed
  (includes the real deliberately-red corpus test and the missing-corpus NOT MEASURED tests).
- `make verify-static-changed BASE=746ebe584` → green 18 files, 0 over budget/ceiling, 0 unmarked
  comments; `uv run python scripts/static_delta.py --base 746ebe584` → PASS new 0 pre-existing 0;
  `uv run harness/bin/harness.py check --fail-on-seam --base 746ebe584` → no seam touches.
- `make verify-changed BASE=746ebe584` → green, 52 selected files, 643 passed, 0 failed, 1 skipped,
  static 20.2 s + tests 587.1 s = 613.4 s (run `20261219T085548-fd2f785924`).
- `make log-lint` → 0 red, 0 §10 unknown values; `make tip-audit` → 96/97, only the lander's
  suite receipt stale (0/4 walls stale, tree clean at 6042ca58f); walls refreshed at dc218d493:
  sabotage 74/74 green (238.2 s), parameter-proofs 17/17 (63.9 s), scenarios 49 (8.9 s),
  parity 77 passed (12.5 s).

## 10. Tools I did not use, and why

- `make find` — not_used: recon read the owning scripts and the audit directly.
- `make explain` — not_used: the gate contract was in the brief and land_check docstring.
- `make cost` — not_used: the two slow corpus files were already timed in the audit.
- `make verdict` — not_used: static_delta --base 746ebe584 showed no red mine.
- `make lanes` — not_used: one lane worktree; no overlapping claim file was edited.

## LOG

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run python -m pytest scripts/tests/test_land_corpus.py scripts/tests/test_land_check.py scripts/tests/test_land_check_sizes.py scripts/tests/test_land_check_review.py scripts/tests/test_land_suite_scope.py scripts/tests/test_skip_guard.py -q", "exit": 0, "why": "57 passed including red corpus test and NOT MEASURED absent path"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=746ebe584", "exit": 0, "why": "static scoped green after context-map refresh"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=746ebe584", "exit": 0, "why": "green 52 files 643 passed 1 skipped 613.4 s"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 0, "why": "0 red 0 unknown values"}
{"t": null, "stamp": "none", "cmd": "make tip-audit", "exit": 1, "why": "96/97; only lander suite receipt stale, 0/4 walls stale"}
```
