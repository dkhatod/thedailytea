# legacy-composer-s3-pass2 — work log

## LOG

Backfilled by `ci-green-after-land76-1` (make log-lint red at `3b048f13b`): the lane wrote no block; its Wall clock line reads ~23:50 → 00:15 (~25 min) without a date, so the rows carry `stamp: "none"` and the commands its worklog records.

```jsonl
{"t": null, "stamp": "none", "why": "lane start", "note": "backfilled by ci-green-after-land76-1: wall clock ~23:50 (undated); base lane/legacy-composer-s3 = 1027d161e"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/legacy-composer-s3-pass2 /tmp/wt-s3b lane/legacy-composer-s3", "exit": 0, "why": "worklog §1: branched a fresh worktree off the lane branch as the brief said"}
{"t": null, "stamp": "none", "cmd": "pytest scripts/tests/test_view.py::test_census_bytes_equal_the_recorded_baselines", "exit": 1, "why": "worklog §1: blocker reproduced, assert 18315 == 18327"}
```

**Wall clock:** ~23:50 → 00:15 (~25 min)   **Commands:** ~24   **Guarded seconds:** ~470 s of pytest (2x test_view, 3 short files) + 0 s skipped runs
**Tip at start:** `1027d161e`   **Tip at end:** `febfd1a16` (+ this log/STATE commit)   **Files touched:** 9 (5 fixes + STATE.md + report.{md,html} + tip_stamps.json) + this log

## 1. Where I started, and why there
Read the brief, then `docs/harness/HEAD.md` (served as a stub by the read tool; re-read with `ctx_execute` — the
brief's own warning about cuts applied here). Fetched origin: `lane/legacy-composer-s3` (`1027d161e`) is **not**
an ancestor of `origin/land/final5`, so branched a fresh worktree off the lane branch exactly as the brief says
(`git coworktree add -b lane/legacy-composer-s3-pass2 /tmp/wt-s3b lane/legacy-composer-s3`). Both blockers reproduced
on the fresh worktree before any edit: `static_delta --base 8abaa7ce6` exit 1 (ruff E501 + format in
`backend/tests/test_papers_api.py`), `pytest scripts/tests/test_view.py::test_census_bytes_equal_the_recorded_baselines`
→ `assert 18315 == 18327`.

## 2. The recon that paid, and the recon that did not
- Paid: `git merge-base --is-ancestor lane/legacy-composer-s3 origin/land/final5` → not ancestor (told me to base on
  the lane branch, not final5; 1 command).
- Paid: `awk` on the two files showed E501 was the docstring line 49 (102 chars) and the format drift was a
  wrapped `session.execute` (1 command).
- Paid: `python3` on `evidence/projection/census.json` showed `byte_baselines["explain map"] = 18315` and that the
  census view's baseline is a per-view literal in `scripts/view.py`'s `VIEWS` table, not read from the JSON (1 command).
- Paid: `grep pytestmark.*slow backend/tests/*.py` + `grep test_migration_legacy_engine_drop` showed the pin test is
  10 lines, no fixtures, 0.04 s under `-m "not slow"`; moving the marker (not the file) keeps `size_budgets.json`'s
  291-line row for that file intact (1 command).
- Bought nothing: `sed -n '1,80p' scripts/view.py` — cut at 6 KB by context-mode and returned as a stub, re-fetched
  the slices I needed with `grep -n` instead (~1 min).
- Bought nothing: `make verify-changed BASE=8abaa7ce6` — I started it on the brief's HEAD suggestion; at a 101-file
  lane diff it ran past 900 s and timed out, burning ~15 min and leaving stray xdist workers I had to kill. It was
  not in the brief's check list; the brief's own scoped checks (`verify-static-changed`, the two test files, seam,
  tip-audit) were the right width.

## 3. Decisions, and what decided them
- **Census baseline: keep the literal 18315, do not read it from `census.json`.** The `View` table stores a
  first-measured integer per view (`walls` 413, `failures` 7051, …); reading the census literal from the JSON would
  turn `test_census_bytes_equal_the_recorded_baselines` (`len(full) == base["explain map"] == row.full_budget_bytes`)
  into `x == x` and delete the independent copy that catches drift. Cost to reverse: one line.
- **Version pin: move `pytest.mark.slow` onto the DB test, not the pin test into a new file.** A new test file would
  need its own `size_budgets.json` row and would move test-count/taxonomy pins for no gain; the pin is pure Python.
- **atlas_snapshots clause: drop it from both owners (0043 docstring, ADR am.38).** Table exists only on the unlanded
  atlas branch 0045; both files are prose, no gate reads the clause (`adr_index --check` exit 0).

## 4. Dead ends, with their price
- `make verify-changed BASE=8abaa7ce6` — ~15 min, killed, no result. Signal: whole-stack diff + `-n auto` over 4
  test roots at a 101-file base; the brief never asked for it.
- `uv run python scripts/rederive.py --help` — prints "unexpected argument(s)" (no help text; rederive is a no-arg
  verb). 1 command, 0 s cost once known; worth a line in HOWTO-tooling.
- `uv run python scripts/check_sizes.py --changed` with no base refuses (`exit 2`, nothing changed vs HEAD after
  commit) — needs `--changed 1027d161e`; 1 command.

## 5. What I could not find
Why `pytest scripts/tests/test_view.py -q` still reports `1 skipped` at a clean commit: the skip is
`test_walls_clean_page_equals_the_recorded_baseline`, which skips when tip-audit is not 70/70 (the stale
`evidence/suite_green.json` receipt, lander-owned). The brief's phrase "(the census pin)" matches — the census pin
passed in the same run — but a newcomer reading "34 passed, 1 skipped" will re-ask. A one-line `pytest -q -rs` summary
(or tip-audit's RED line printed by the test) would answer it.

## 6. Where I waited
- `scripts/tests/test_view.py -q` ×2: 76 s + 77 s (each spawns explain/view subprocesses).
- `make verify-static-changed BASE=8abaa7ce6`: ~40 s.
- `make verify-changed BASE=8abaa7ce6`: ≥900 s, timed out (see §4).
- `make tip-audit ARGS=--require-tip`: ~10 s.

## 7. What I would delete, and what I would keep
- **Delete:** the module-level `pytestmark = pytest.mark.slow` habit where one fast pin lives next to DB tests (this
  lane's followup 4 is exactly that pattern; check other `*_drop.py`/migration test modules).
- **Keep:** the literal `full_budget_bytes` in `scripts/view.py` — a deliberate second copy that the census test can
  compare against, even though the brief floated reading it from `census.json`.

## 8. What I would tell the next lane, in three lines
- Reproduce both reds first on a fresh worktree (`git coworktree add`), they both reproduce in <1 s.
- Fix the static red in two steps: wrap the docstring (E501), then `ruff format` (it joins the `session.execute`
  call into one line that must fit 100).
- `rederive.py` is a no-arg verb: run it after the fix commit, commit the derived `report.{md,html}` + `tip_stamps.json`
  it writes, then run it again to confirm `walls-refresh: 0 of 4`.

## 9. Honest numbers
- Saved by reproducing first: unevidenced ~2 min (no wrong fix attempted).
- Lost to `make verify-changed`: evidenced by the 900 s command timeout (~15 min wall clock, zero result).
- Lost to one cut read of `scripts/view.py`: unevidenced ~1 min.

## 10. Tools I did not use, and why
- `make find` — not_needed (exact files named in the brief).
- `make explain` — not_needed (both reds were plain ruff/pytest output with file:line).
- `make cost` — not_known-to-be-needed; skipped `verify-changed` would have been the candidate.
- `make verdict` — not_needed (base reds fixed, `static_delta` PASS proves it).
- `make lanes` — not_needed (single-lane brief, fresh worktree).
- `make verify-changed` — wrong_shape at a 101-file lane diff (timed out at 900 s; `verify-static-changed` + named
  test files passed the brief's checks).
- `make land-suite` — forbidden for a lane (the 1 tip-audit red is the lander's stale receipt).
