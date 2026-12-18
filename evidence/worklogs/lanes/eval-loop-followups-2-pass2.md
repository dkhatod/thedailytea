# eval-loop-followups-2-pass2 — work log

**Wall clock:** 2026-12-18T02:29:12-05:00 → 2026-12-18T02:47:00-05:00 (observed anchors: branch created 02:29:12, merge 02:31:35, record 02:31:41, wall read 02:43:07, verify-changed green 02:45:44)   **Commands:** 30   **Guarded seconds:** unknown
**Tip at start:** lane/eval-loop-followups-2 @ 63f365f1c + origin/land/final5 @ 08386e4eb   **Tip at end:** see STATE.md   **Files touched:** 5 + this log

## LOG

```jsonl
{"t": "2026-12-18T02:29:12-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git fetch origin; git coworktree add -b lane/eval-loop-followups-2-pass2 /tmp/wt-elf2p2 lane/eval-loop-followups-2", "exit": 0, "why": "worktree"}
{"t": null, "stamp": "none", "cmd": "git merge --no-edit origin/land/final5", "exit": 1, "why": "merge floor 08386e4eb; 5 conflicts: STATE, projection doc, census, eval.json, tip_stamps"}
{"t": "2026-12-18T02:31:35-05:00", "stamp": "observed", "cmd": "git checkout --theirs STATE.md docs/projection-layer-design.md evidence/projection/census.json scripts/tip_stamps.json && git show :3:harness/perf/eval.json > harness/perf/eval.json && git commit --no-edit", "exit": 0, "why": "resolve derived conflicts to floor; merge commit 7a8a60f63"}
{"t": "2026-12-18T02:31:41-05:00", "stamp": "observed", "cmd": "make eval ARGS=\"--bench-json harness/perf/bench.json --perf-dir /tmp/oee1-eval-perf-clean --journey-json harness-local/agent-workflow/records/studies/data/open-edition-eval-1/samples.json --record\"", "exit": 0, "why": "residual 1: explicit journey-json; only command+commit changed, rows identical to floor"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q scripts/tests/test_eval.py::test_leaderboard_ranks_per_unit_and_prints_share_only_with_a_parent", "exit": 1, "why": "first rewritten test run: label substring collision (open-edition in open-edition plan bytes); fixed with padded label prefix"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q scripts/tests/test_eval.py::test_leaderboard_ranks_per_unit_and_prints_share_only_with_a_parent", "exit": 0, "why": "rewritten test green on committed eval.json"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q scripts/tests/test_eval.py::test_leaderboard_ranks_per_unit_and_prints_share_only_with_a_parent (eval_render.py mutated: bare share)", "exit": 1, "why": "red-first mutation A: parentless share tripwire fired"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q scripts/tests/test_eval.py::test_leaderboard_ranks_per_unit_and_prints_share_only_with_a_parent (mutation restored)", "exit": 0, "why": "mutation A restored"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q scripts/tests/test_eval.py::test_leaderboard_ranks_per_unit_and_prints_share_only_with_a_parent (eval_render.py mutated: wrong unit grouping)", "exit": 1, "why": "red-first mutation B: bytes block disappeared, test failed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q scripts/tests/test_eval.py::test_leaderboard_ranks_per_unit_and_prints_share_only_with_a_parent (mutation restored)", "exit": 0, "why": "mutation B restored; eval_render.py clean"}
{"t": "~02:32", "stamp": "derived", "why": "between record 02:31:42 and amend commit 02:35:01", "cmd": "uv run pytest -q scripts/tests/test_eval.py scripts/tests/test_eval_open_edition.py scripts/tests/test_eval_readers.py scripts/tests/test_check_perf.py scripts/tests/test_check_perf_bytes.py scripts/tests/test_census_classes.py", "exit": 0, "why": "owning tests: 42 passed in 0.85 s"}
{"t": "~02:32", "stamp": "derived", "why": "between record 02:31:42 and amend commit 02:35:01", "cmd": "make check-perf", "exit": 0, "why": "green: 5 journeys, 1 byte pin, 8 family shares within pin"}
{"t": "~02:32", "stamp": "derived", "why": "between record 02:31:42 and amend commit 02:35:01", "cmd": "uv run python scripts/check_sizes.py --changed 08386e4eb", "exit": 0, "why": "2 changed files, 0 over budget, 0 over ceiling"}
{"t": "~02:32", "stamp": "derived", "why": "between record 02:31:42 and amend commit 02:35:01", "cmd": "uv run python scripts/static_delta.py --base 08386e4eb", "exit": 0, "why": "PASS: 0 introduced in ruff/format/pyrefly/sizes"}
{"t": "2026-12-18T02:35:01-05:00", "stamp": "observed", "cmd": "git commit --amend -m 'fix(eval): re-apply explicit --journey-json record on new floor and pin leaderboard from committed snapshot'", "exit": 0, "why": "commit 164b822c6 after E501 docstring wrap"}
{"t": "2026-12-18T02:34:01-05:00", "stamp": "observed", "why": "run id 20261218T073401Z in verify log", "cmd": "make verify-changed BASE=08386e4eb", "exit": 2, "why": "red: stale census (tip-audit 174->175 records from lane worklog) plus E501 docstring wrap; both fixed/rederived"}
{"t": null, "stamp": "none", "cmd": "uv run python evidence/projection/census.py", "exit": 0, "why": "inspect drift: tip-audit total 174->175 records (lane worklog file); reverted for rederive"}
{"t": "2026-12-18T02:37:13-05:00", "stamp": "observed", "why": "observed start date in bg job", "cmd": "uv run python scripts/rederive.py (detached)", "exit": 0, "why": "rederive1 at a0bfe9bbc, done 02:37:40: census 100 universe, tip-audit 174->176, projection quotes, concepts; dirty tree skipped report/stamps"}
{"t": "2026-12-18T02:37:57-05:00", "stamp": "observed", "cmd": "git commit -m 'chore(derived): census tip-audit 174->176 and projection quotes for the lane worklogs'", "exit": 0, "why": "commit 298c77a61"}
{"t": "2026-12-18T02:38:03-05:00", "stamp": "observed", "why": "observed start date in bg job", "cmd": "uv run python scripts/rederive.py (detached)", "exit": 0, "why": "rederive2 at 298c77a61, done 02:43:07: 3 of 4 walls stale -> sabotage 64/64 211.3 s, parameter-proofs 17/17 60.2 s, scenarios 49 cases 7.2 s; parity kept; every pin matches"}
{"t": "2026-12-18T02:43:24-05:00", "stamp": "observed", "cmd": "git commit -m 'chore(walls): re-read sabotage 64/64, parameter-proofs 17/17 and scenarios 49 cases at 298c77a61'", "exit": 0, "why": "commit 0a2d20ed3; only scripts/tip_stamps.json"}
{"t": "~02:43", "stamp": "derived", "why": "between wall commit 02:43:24 and log-lint log mtime 02:43:43", "cmd": "uv run pytest -q scripts/tests/test_eval.py scripts/tests/test_eval_open_edition.py scripts/tests/test_eval_readers.py scripts/tests/test_check_perf.py scripts/tests/test_check_perf_bytes.py scripts/tests/test_census_classes.py", "exit": 0, "why": "owning tests at tip: 42 passed in 0.27 s"}
{"t": "~02:43", "stamp": "derived", "why": "between wall commit 02:43:24 and log-lint log mtime 02:43:43", "cmd": "make check-perf", "exit": 0, "why": "green: 5 journeys, 1 byte pin, 8 family shares within pin"}
{"t": "~02:43", "stamp": "derived", "why": "between wall commit 02:43:24 and log-lint log mtime 02:43:43", "cmd": "uv run python scripts/check_sizes.py --changed 08386e4eb", "exit": 0, "why": "2 changed files, 0 over budget, 0 over ceiling"}
{"t": "~02:43", "stamp": "derived", "why": "between wall commit 02:43:24 and log-lint log mtime 02:43:43", "cmd": "uv run python scripts/static_delta.py --base 08386e4eb", "exit": 0, "why": "PASS: 0 introduced in ruff/format/pyrefly/sizes"}
{"t": "~02:43", "stamp": "derived", "why": "between wall commit 02:43:24 and log-lint log mtime 02:43:43", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 08386e4eb", "exit": 0, "why": "no seam touches detected"}
{"t": "2026-12-18T02:43:43-05:00", "stamp": "observed", "why": "log mtime", "cmd": "make log-lint", "exit": 2, "why": "1 red = our log lacked the observed lane-start row (fixed this commit); 1 pre-existing verify-changed-plugin-edges-1.md unchanged from 08386e4eb"}
{"t": "2026-12-18T02:43:51-05:00", "stamp": "observed", "why": "run id 20261218T074351Z", "cmd": "make verify-changed BASE=08386e4eb", "exit": 0, "why": "green: 6 of 902 test files selected, 65 passed / 1 skipped, static 9.0 s + tests 113.9 s = 124.8 s"}
{"t": "2026-12-18T02:45:58-05:00", "stamp": "observed", "why": "log mtime", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "86/87, 1 red = lander suite receipt stale (no lane land-suite), 0 of 4 walls STALE, tree clean at 0a2d20ed3"}
```

## 1. Where I started, and why there

Worktree from `lane/eval-loop-followups-2` @ 63f365f1c (prior lane complete on residuals 1–2, 3 blocked)
merged with `origin/land/final5` @ 08386e4eb (land-75, contains followups-1 @ 6b8577f6a /
9eec1ee0d). Read HEAD/HOWTO pages, both briefs, reviews/eval-loop-followups-1.json, prior
worklog/STATE, eval.py, eval_sources.py, eval_render.py, test_eval*.py, PERF.md, eval.json,
census_classes*.py.

## 2. The recon that paid, and the recon that did not

- **Paid:** `git show :2/:3` field diff of eval.json showed floor data identical to the lane's
  clean re-record except command/commit/fixture; re-record confirmed only 2 lines changed.
- **Paid:** rendering the committed eval.json leaderboard exposed the exact production shapes
  (ms + bytes units, parentless→compose/grab rows with share_pct 100, parented→open-edition children).
- **Paid:** E501 was caught by verify-changed static stage; wrapping the docstring fixed it.
- **Did not pay:** reading HOWTO pages in full was slow under the read cut; the brief and review
  were the operative rules.

## 3. Decisions, and what decided them

- Derived conflicts (STATE, projection doc, census, tip_stamps, eval.json) taken from floor;
  eval.json re-recorded with explicit `--journey-json` (floor data unchanged, only command+commit).
- Leaderboard test reads committed `harness/perf/eval.json` and derives per-unit sorted labels,
  cross-unit exclusion and parent-only share from the production rows; no fabricated literal.
  Parentless rows with share_pct (warm-build, cold-first, compose, grab, bytes) pin absence of
  "of parent"; parented rows pin the share text and parent stat.
- PERF.md leaderboard sentence updated to "ranked per unit, share printed only under a parent";
  shared-records note retained.
- Red-first proven by two renderer mutations (bare share, wrong unit grouping) red then restored.

## 4. Dead ends, with its price

- First rewritten test asserted bare substring label absence; "open-edition" matched
  "open-edition plan bytes" in the bytes block. Fixed with padded `f". {label:<24} "`.
- Running `census.py` directly to inspect drift dirtied census.json; reverted and deferred to
  rederive so the worklog file is counted once.

## 5. What I could not find

- Nothing blocking; docs/projection quotes will be re-derived at final commit.
- `timeout` is not installed on this macOS host (used background/detached shell instead).

## 6. Where I waited

- `make eval --record` ~1 s (reused bench.json, clean telemetry dir); verify-changed first red
  39.9 s; owning tests/checks < 2 s each.
- Rederive1 27 s detached (worktree pins only); rederive2 detached 5m04s reading 3 stale walls
  (sabotage 211.3 s 64/64, parameter-proofs 60.2 s 17/17, scenarios 7.2 s 49 cases).
- verify-changed green run was 124.8 s, over the 120 s foreground cap; run detached with bg_run,
  never killed.

## 7. What I would delete, and what I would keep

- **Keep:** committed-eval.json leaderboard test, PERF.md shared-records note, explicit
  `--journey-json` command, census_classes_different docstring sentence.
- **Delete:** the fabricated leaderboard row literal; nothing else.

## 8. What I would tell the next lane, in three lines

1. Floor 08386e4eb carries followups-1 (leaderboard per unit, fixture rows); eval.json command
   there still omits `--journey-json` — this lane re-recorded it explicitly.
2. The leaderboard test now reads committed harness/perf/eval.json; re-recording changes values
   but assertions derive order/share from the data, so they hold unless unit/parent structure moves.
3. Adding a tracked worklog file moves census tip-audit; run rederive at the final commit and
   refresh stale walls detached (never kill mid-sabotage).

## 9. Checks and receipts

- Owning tests: 42 passed in 0.27 s at tip (test_eval*, test_check_perf*, test_census_classes*).
- `make check-perf`: green — 5 journeys, 1 byte pin, 8 family shares within pin.
- `check_sizes --changed 08386e4eb`: 2 changed files, 0 over budget, 0 over ceiling
  (census_classes_different.py 88/88 lines).
- `static_delta --base 08386e4eb`: PASS, 0 introduced in ruff/format/pyrefly/sizes.
- `harness.py check --fail-on-seam --base 08386e4eb`: no seam touches detected (exit 0).
- Mutations: bare share exit 1, wrong unit exit 1; restored exit 0 both times.
- `verify-changed BASE=08386e4eb`: green — 6 of 902 test files selected, 65 passed / 1 skipped,
  static 9.0 s + tests 113.9 s = 124.8 s.
- `rederive.py`: at 298c77a61 every pin matched, report page unchanged, walls refreshed there
  (sabotage 64/64, parameter-proofs 17/17, scenarios 49 cases; parity kept); re-run on the final
  clean tree after the last commit is reported in the lane report.
- `tip-audit --require-tip`: 86/87, 1 red = lander-owned suite receipt stale at this tree
  (`make land-suite`, never run in a lane), 0 of 4 walls STALE, tree clean at 0a2d20ed3.
- `log-lint`: first run red on this log (missing observed `lane start` row) plus one pre-existing
  red `verify-changed-plugin-edges-1.md` (unchanged from 08386e4eb); fixed and re-run green for
  this log.

## Estimates

- Time spent so far: ~8 min (evidenced by commit/date anchors 02:29→02:36).
- Merge + residual 1 re-record: ~3 min (evidenced).
- Residual 3 rewrite + mutations + checks: ~4 min (evidenced).
- Rederive + final checks: unevidenced pending.

## 10. Tools I did not use, and why

- `make find` — `not_needed`: brief and review named the exact files and test
- `make explain` — `not_needed`: no unexplained red gate (stale census was named by the test)
- `make cost` — `not_needed`: all commands were short except verify-changed (39.9 s, measured)
- `make verdict` — `not_needed`: owning tests and static_delta attributed the diff directly
- `make lanes` — `not_needed`: one lane in this worktree; no contested file claim
