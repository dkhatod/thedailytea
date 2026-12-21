# repo-hygiene-pass2 — work log

**Wall clock:** 2026-12-16T22:05:19-05:00 → 22:25:00-05:00 (20 min)   **Commands:** 31   **Guarded seconds:** unknown
**Tip at start:** 96cc33350   **Tip at end:** bb0c65110   **Files touched:** 10

## LOG

```jsonl
{"t": "2026-12-16T22:05:19-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~21:57", "stamp": "derived", "cmd": "git fetch origin && git branch -a --contains 96cc33350", "exit": 0, "why": "lane/repo-hygiene is 14 commits ahead of origin/land/final5 and unlanded, so the base stays 96cc33350"}
{"t": "~21:58", "stamp": "derived", "cmd": "git coworktree add -b lane/repo-hygiene-pass2 /tmp/wt-rh2 lane/repo-hygiene", "exit": 0, "why": "worktree off the lane tip"}
{"t": "~22:01", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_projection_census.py::test_the_committed_census_is_what_the_script_prints_now -q", "exit": 1, "why": "reproduce the blocker at the base tip: 1 failed in 2.55 s, census.json stale at byte 37524 (4 != 3)"}
{"t": "~22:03", "stamp": "derived", "cmd": "uv run python evidence/projection/census.py", "exit": 0, "why": "explain total=84 code=40 docs=11 tests=20 records=13; the census.json diff is 2 lines (total 83->84, records 12->13)"}
{"t": "~22:05", "stamp": "derived", "cmd": "make lane-start LANE=repo-hygiene-pass2", "exit": 0, "why": "wrote the worklog header, opening row and sidecar"}
{"t": "2026-12-16T22:06:00-05:00", "stamp": "observed", "cmd": "git commit -m 'wip(lane): state and lane start for repo-hygiene-pass2'", "exit": 0, "why": "first commit inside 10 minutes: STATE.md + the lane-start worklog"}
{"t": "2026-12-16T22:10:51-05:00", "stamp": "observed", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "65/66 pass, 1 red · 0 of 4 walls STALE — the red is the suite receipt (evidence/suite_green.json stale at e058b0691206), the lander's, per the brief; never run land-suite"}
{"t": "~22:11", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "pass 1: census.json updated (96 in universe); report and stamps skipped, dirty tree"}
{"t": "~22:11", "stamp": "derived", "cmd": "git commit -m 'chore(census): re-derive consumers at the final tree'", "exit": 0, "why": "census.json + doc §6 numbers, derived files after the prose commit"}
{"t": "~22:12", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "pass 2: census unchanged; report page updated, --check now green; stamps skipped, dirty tree"}
{"t": "~22:12", "stamp": "derived", "cmd": "git commit -m 'chore(report): regenerate the report page at the re-derived tree'", "exit": 0, "why": "report.md + report.html"}
{"t": "~22:12", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "pass 3 at 5ec3f65f8: every pin matches this tree, 0 of 4 walls to re-read"}
{"t": "2026-12-16T22:12:54-05:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_projection_census.py scripts/tests/test_report.py scripts/tests/test_script_cli_imports.py scripts/tests/test_check_sizes_write_tree.py scripts/tests/test_harness_docs.py -q", "exit": 1, "why": "45 passed, 1 failed: test_check_sizes_write_tree.py — check_sizes --write would lower evidence/projection/census.py 929->781"}
{"t": "~22:13", "stamp": "derived", "cmd": "cd /private/tmp/wt-repo-hygiene && uv run pytest scripts/tests/test_check_sizes_write_tree.py -q", "exit": 1, "why": "same failure at the base tip 96cc33350 (1 failed in 0.42 s): pre-existing, left by the lane's split commit bd76a46cc"}
{"t": "2026-12-16T22:14:20-05:00", "stamp": "observed", "cmd": "make verify-changed BASE=96cc33350", "exit": 0, "why": "0 python files differ vs the base; 16 passed + 6 passed; static stage only, 6.1 s"}
{"t": "~22:15", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --write evidence/projection/census.py", "exit": 0, "why": "filtered write: records the split's shrunk budget 929 -> 781, one row; bare --write was rejected as too wide (it would drop 247 sub-50 rows)"}
{"t": "~22:16", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_check_sizes_write_tree.py -q", "exit": 1, "why": "the budget row passes; the second assert, PINNED_WRITTEN_50, is stale by the 3 >= 50 files added after the last re-pin (census_classes.py, worktree_prune.py, test_worktree_prune.py)"}
{"t": "~22:16", "stamp": "derived", "cmd": "git commit -m 'fix(sizes): record the census split's shrunk budget (929 -> 781) and re-pin the >=50 written set'", "exit": 0, "why": "2746acb2a; test_check_sizes_write_tree.py 12 passed with guard + delta"}
{"t": "2026-12-16T22:17:11-05:00", "stamp": "observed", "cmd": "make walls-refresh", "exit": 0, "why": "1 of 4 walls stale at 2746acb2a (parameter-proofs: scripts/size_budgets.json input moved); re-read in 53.6 s, 17 number(s) · 17 proved · 0 red; recorded in tip_stamps.json"}
{"t": "2026-12-16T22:18:26-05:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_projection_census.py scripts/tests/test_report.py scripts/tests/test_script_cli_imports.py scripts/tests/test_check_sizes_write_tree.py scripts/tests/test_harness_docs.py scripts/tests/test_check_sizes_guard.py scripts/tests/test_explain_targets.py -q", "exit": 0, "why": "63 passed in 18.26 s"}
{"t": "2026-12-16T22:18:50-05:00", "stamp": "observed", "cmd": "make verify-changed BASE=96cc33350", "exit": 0, "why": "selected 1 of 822 test file(s) (test_check_sizes_write_tree.py); 19 passed + 1 passed; static 8.4 s + tests 1.8 s = 12.1 s"}
{"t": "~22:19", "stamp": "derived", "cmd": "make check-sizes-changed BASE=96cc33350", "exit": 0, "why": "1 changed file checked, 0 over budget, 0 over ceiling"}
{"t": "~22:19", "stamp": "derived", "cmd": "make verify-static-delta BASE=96cc33350", "exit": 0, "why": "PASS — 0 introduced, 0 pre-existing, 0 fixed; every remaining failure predates 96cc33350"}
{"t": "~22:19", "stamp": "derived", "cmd": "make verdict BASE=96cc33350", "exit": 2, "why": "UNKNOWN: no verify-fast run in the lake measures this sha; a lane does not run verify-fast (HEAD.md), so the suite evidence is the lander's"}
{"t": "~22:19", "stamp": "derived", "cmd": "make log-lint", "exit": 1, "why": "25 of 56 tracked logs red across the corpus (pre-existing); repo-hygiene-pass2.md is NOT among them"}
{"t": "2026-12-16T22:19:54-05:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_worktree_prune.py scripts/tests/test_script_cli_imports.py scripts/tests/test_explain_targets.py scripts/tests/test_explain_provenance.py scripts/tests/test_view.py scripts/tests/test_projection_census.py scripts/tests/test_static_argv_parity.py -q", "exit": 0, "why": "the 7 owning tests the repo-hygiene worklog names: 100 passed, 1 skipped in 101.57 s — the claim is true again at this tree (the review read 1 failed, 99 passed, 1 skipped at 96cc33350)"}
{"t": "~22:23", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "final pass at bb0c65110: census unchanged, report --check green, 0 of 4 walls to re-read — every pin matches this tree"}
{"t": "~22:24", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q", "exit": 0, "why": "final commit: 10 passed in 2.76 s; the committed-census node alone 1 passed in 3.02 s"}
{"t": "~22:24", "stamp": "derived", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "final commit bb0c65110: 65/66 pass, 1 red (suite receipt — the lander's), 0 of 4 walls STALE, tree clean"}
```

## 1. Where I started, and why there

The brief names one blocker and its exact red test. I reproduced the red first (2.55 s) before reading
`evidence/projection/census.py`, then read `scripts/rederive.py` whole to learn the pin order it
enforces. The blocker is real at `96cc33350` and is exactly what the review says: one tracked file
under `evidence/` (the lane worklog) names a file that the `explain` consumer grep matches, and
`consumers()` counts it with `git grep -l` over the working tree, so the committed census predates
the commit that made it stale.

The base check was worth one command: `lane/repo-hygiene` is **not** in `origin/land/final5` (14
commits ahead), so the base is `96cc33350` and not the land branch.

**A second red turned up at the base tree, and I fixed it too** (see §3): the lane's own split left
`test_check_sizes_write_tree.py` failing at `96cc33350` — a recorded budget and a >= 50 pin stale —
which is the same defect class this lane exists to close. Reproduced on the base tip, fixed in one
commit, green after; no land gate should read a red left by the parent lane.

## 2. The recon that paid, and the recon that did not

- `grep -n "def consumers" -A40 evidence/projection/census.py` — paid: the count is
  `git grep -l -E <pattern> -- .`, bucketed by path; `evidence/` is the `records` bucket and
  `docs/projection-layer-design.md` + `scripts/tests/test_projection_census.py` are excluded.
  Consequence: a file only counts once **it is tracked (`git add`ed)**, a prose edit after the derive
  is a stale census, and a bucket is **file-level** — once a pattern string is in a committed file,
  later text edits that add no new pattern keep the census valid.
- `grep -n "consumer\|83" docs/projection-layer-design.md` — paid: §6 quotes the explain row
  (`83 · 40 · 11 · 20 · 12`) and the sum line (`83 + 82 + 63 + 43 = 271 file mentions`), and
  `test_the_doc_quotes_the_consumer_counts_the_census_holds` compares both against `census.json`.
  It also pins the tip-audit row, so rewriting `STATE.md` (which mentions `make tip-audit` and sits
  in the `docs` bucket by the `.md`-not-under-`evidence/` rule) moved tip-audit docs **3 -> 2**
  while my worklog added a record **24 -> 25** — net total unchanged at 63.
- `grep -n "census" scripts/report_facts.py scripts/report.py` — paid with a negative: the report
  page does not read `census.json`, so a census-only move cannot drift `--check`. (It did drift for
  the measured-at sha, and `rederive.py`'s report step caught it.)
- `cat docs/harness/WORKLOG.md` — paid: the rule was not stated anywhere, so the brief's "point,
  don't copy" branch did not apply and one paragraph belongs in `WORKLOG.md` (the page every lane
  reads about the `## LOG` block).
- `grep -n "929" scripts/check_sizes_guard.py scripts/size_debt_reasons.json` — paid: the written
  reason row stays valid at 781; the guard's doc sentence "census.py 929 keeps its written reason" is
  about the reason surviving, not the number.
- `git log -S <old pin>` + a diff of the >= 50 name sets — paid: named the exact three files the
  pin was behind (census_classes.py, worktree_prune.py, test_worktree_prune.py), so the re-pin is
  explained rather than rubber-stamped.
- Not paid: `git grep -c` over the four tool patterns for candidate files — informative, but cheaper
  to let `rederive.py` print the counts itself.
- Dead-end cost: none material this lane; `timeout` is absent on this macOS host (HEAD.md warned), so
  the guard is the tool's own `timeoutMs`, not a shell `timeout`.

## 3. Decisions, and what decided them

- **Base `96cc33350`, not `origin/land/final5`** — `git branch --contains` shows the lane unlanded;
  branching from land would have dropped the lane's 14 commits. Cost to reverse: none.
- **Prose first, derive last, derived files in their own commit** — a `LOG` row naming a file is a
  tracked change to a census input; `rederive.py` skips the commit-pinned pins (report page, wall
  stamps) on a dirty tree, so the order is whichever commit leaves the tree clean for the last pass.
  It took **three** `rederive.py` passes: census (dirty) -> report page (dirty) -> all green.
- **Keep the worklog honest about commands (it names `make tip-audit`)** — the file stays a
  `tip-audit` `records` consumer; `consumers()` is file-level (`git grep -l`), so the count is
  settled once the string is in a committed row, and every later text edit that adds no new pattern
  keeps `census.json` valid.
- **Fix the pre-existing `test_check_sizes_write_tree.py` red** — reproduced at the base tip (1
  failed in 0.42 s, `{'evidence/projection/census.py': (929, 781)}`). Two facts were stale from the
  lane's split commit `bd76a46cc`: the recorded budget (929, never lowered with `--write`) and
  `PINNED_WRITTEN_50` (behind the three >= 50 files added after the last re-pin). Used the tool's own
  filtered `--write evidence/projection/census.py` (one row; the bare `--write` would have dropped
  247 sub-50 rows, a 591-line diff, so it was reverted), re-pinned with the delta named in the
  comment. Cost: one 61 s parameter-proofs wall read (`scripts/size_budgets.json` is one of its 68
  inputs) and 1 commit. Reversible in one revert.
- **Do not edit `evidence/worklogs/lanes/repo-hygiene.md`** — its "100 passed, 1 skipped" claim is
  true again at this tree (measured 22:19:54, 100 passed, 1 skipped in 101.57 s); the wrong part was
  the 21:42 stamp, before the 21:44 commit. That lesson belongs in the rule line in `WORKLOG.md`,
  not a rewrite of another lane's log.
- **No new test in `test_projection_census.py`** — the owning red test already exists; the file is at
  **700 of 700 lines** (its recorded ceiling) and the standard forbids raising a ceiling or
  compressing to pass. The habit that made the mistake is closed by the `WORKLOG.md` line every lane
  reads before writing its block.

## 4. Dead ends, with their price

- `timeout 300 uv run pytest ...` — `timeout: command not found` (macOS). Price: 1 command, ~5 s.
  HEAD.md's note is right; use the tool timeout instead.
- Bash process substitution in a `/bin/sh` context — `syntax error near unexpected token '('`. Price:
  1 command, ~5 s; wrap in `bash -c`.
- `check_sizes.py --write` unfiltered — would have rewritten 249 rows (dropped every sub-50 budget);
  its stdout (`budgets recorded for 1752 file(s)`) does not say how much moved, the `git diff` does.
  Price: 2 commands + one `git checkout --` (~20 s). The filtered form is the right one.

## 5. What I could not find

Nothing blocked. Two tools would have saved a loop:
- `scripts/rederive.py` prints "`census.json` updated (96 in universe)" but not *which* consumers
  moved; printing `explain total 83 -> 84 (records 12 -> 13)` would name the doc rows to edit
  without diffing `census.json` by hand.
- `test_check_sizes_write_tree.py` fails on its **second** assertion (`PINNED_WRITTEN_50`) only after
  the first (`changed == {}`) is fixed, and its message gives two hashes without the name delta. A
  failure line naming the added/removed `>= 50` files would have answered it in one run instead of
  three scripts.

## 6. Where I waited

- `make walls-refresh`: 53.6 s for the one stale wall (parameter-proofs, 17 numbers proved, 61.3 s
  recorded total wall cost) — measured 22:17:11 -> 22:18:05.
- The 7-file owning-tests selection: 101.57 s (22:19:54 -> 22:21:36), dominated by the census
  measurement of the tree.
- Everything else was under 30 s (`rederive.py` passes ~10 s, `verify-changed` 12.1 s).

## 7. What I would delete, and what I would keep

- **Delete:** the habit of stamping owning-tests before the last commit of a lane. The worklog's row
  belongs to the *final* tree; a row written before the worklog itself is pushed is a row about a
  tree that no longer exists.
- **Keep:** the 700-line ceiling on `test_projection_census.py` even though it blocks adding a guard
  test here — the guard lives in `WORKLOG.md` where lanes actually read it, and a test that re-ran
  the census inside the census test would only red after the fact anyway.

## 8. What I would tell the next lane, in three lines

1. A worklog `LOG` row that names a file is a tracked change to a census input: write every prose
   edit first, commit, then `uv run python scripts/rederive.py`, and commit the derived files last.
2. `consumers()` is `git grep -l` over tracked files, so a string only counts after `git add`, and
   the count is **file-level** — once a pattern is in a committed file, numeric and prose edits do
   not move it; a new pattern in a tracked, non-excluded file does.
3. `rederive.py` takes as many passes as derived files exist: census dirties the tree (report and
   stamps skipped), then the report dirties it (stamps skipped), then it prints green — commit
   between passes and run it once more at the final commit.

## 9. Honest numbers

- Red reproduced at the base tip: 1 failed in 2.55 s (`evidenced`). Final-commit owning selection:
  63 passed in 18.26 s; 7-file owning set 100 passed, 1 skipped in 101.57 s (`evidenced`).
- Census delta at the final tree: `explain` 83 -> 85 total, records 12 -> 14 (one from the
  repo-hygiene worklog row, one from THIS worklog's own 7-file owning-tests row — the rule catching
  itself); `tip-audit` docs 3 -> 2 (STATE.md rewritten), records 24 -> 25 (this worklog), total
  unchanged 63; sum 271 -> 273; `census.json` diff 2 values in each of two passes, doc §6 three
  values (`evidenced`).
- `mine` (this lane's diff): 10 files, 7 commits; `verify-changed` 12.1 s green; `static_delta`
  PASS; `check-sizes-changed` 1 file 0 over; `walls` 1 of 4 re-read in 53.6 s (`evidenced`).
- Pre-existing reds reported, not mine: `make verdict` UNKNOWN (exit 2 — no verify-fast run in the
  lake at this sha, which a lane must not run); `make log-lint` exit 1 (25 of 56 tracked logs red
  corpus-wide, `repo-hygiene-pass2.md` not among them); `make tip-audit ARGS=--require-tip` exit 1
  with the 1 suite-receipt red (the lander's `make land-suite`) — 65/66, 0 of 4 walls STALE, tree
  clean at the final commit `bb0c65110` (`evidenced`).
- Fixed while here: `test_check_sizes_write_tree.py` 1 failed at base -> green at the final tree
  (12 passed with guard + delta) (`evidenced`).
- Dead-end + recon cost: ~40 s total, `unevidenced` rough.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find TERM=…` — not_needed: the brief names the files (`census.py`, `rederive.py`, the two
  docs).
- `make explain ARGS=<gate>` — not_needed: the gate named by the review is the owning test, and its
  fix text is in the assertion.
- `make cost CMD='…'` — not_used: no run in this lane was big enough to threaten the machine (the
  longest was 101.57 s for a 7-file pytest selection).
- `make verdict` — not_known: run at the final commit and it answered UNKNOWN (no lake run at this sha; verify-fast is not a
  lane's to run).
- `make reds` — not_used.
- `make lanes CLAIM=…` — not_used: single lane on its own worktree off an unlanded lane branch.
- `make walls-refresh` — run once (1 stale wall, 53.6 s), not skipped.
- `make land-suite` — not_run: the brief forbids it for a lane (the suite receipt is the lander's).
