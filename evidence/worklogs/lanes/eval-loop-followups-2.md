# eval-loop-followups-2 — work log

**Wall clock:** 2026-12-18T01:57:13-05:00 → 2026-12-18T02:06:00-05:00   **Commands:** 20   **Guarded seconds:** unknown
**Tip at start:** 9c079cb3b   **Tip at end:** see STATE.md   **Files touched:** 6 + this log

## LOG

```jsonl
{"t": "2026-12-18T01:57:13-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git fetch origin; git coworktree add -b lane/eval-loop-followups-2 /tmp/wt-elf2 origin/land/final5", "exit": 0, "why": "worktree"}
{"t": null, "stamp": "none", "cmd": "git merge-base --is-ancestor 6b8577f6a 9c079cb3b; git branch --contains 6b8577f6a", "exit": 1, "why": "premise check: followups-1 not on final5"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/probes/eval.py --bench-json harness/perf/bench.json --perf-dir /tmp/oee1-eval-perf-clean --journey-json harness-local/agent-workflow/records/studies/data/open-edition-eval-1/samples.json --json", "exit": 0, "why": "dry-run snapshot provenance"}
{"t": "~01:58", "stamp": "derived", "why": "between lane start 01:57:13 and the 01:59:08 clock reading", "cmd": "make eval ARGS=\"--bench-json harness/perf/bench.json --perf-dir /tmp/oee1-eval-perf-clean --journey-json harness-local/agent-workflow/records/studies/data/open-edition-eval-1/samples.json --record\"", "exit": 0, "why": "re-record eval.json with explicit journey-json"}
{"t": "~01:59", "stamp": "derived", "why": "between lane start 01:57:13 and the 01:59:08 clock reading", "cmd": "make check-perf", "exit": 0, "why": "gate green after re-record"}
{"t": "2026-12-18T01:59:47-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "pins at 2274b7344; re-read parameter-proofs 60.8 s and scenarios 5.6 s into tip_stamps"}
{"t": "2026-12-18T02:01:40-05:00", "stamp": "observed", "cmd": "uv run pytest -q scripts/tests/test_eval.py scripts/tests/test_eval_open_edition.py scripts/tests/test_eval_readers.py scripts/tests/test_check_perf.py scripts/tests/test_check_perf_bytes.py scripts/tests/test_census_classes.py", "exit": 0, "why": "owning tests: 39 passed in 0.39 s"}
{"t": "2026-12-18T02:01:41-05:00", "stamp": "observed", "cmd": "make check-perf", "exit": 0, "why": "5 journeys, 1 byte pin, 8 family shares green"}
{"t": "2026-12-18T02:01:53-05:00", "stamp": "observed", "cmd": "make verify-static-changed BASE=9c079cb3b", "exit": 0, "why": "1 changed python file, 88/88 budget; doc citation of absent followups-1 test found, STATE wording fixed"}
{"t": "2026-12-18T02:02:18-05:00", "stamp": "observed", "cmd": "uv run python scripts/check_doc_citations.py", "exit": 0, "why": "every pointer names code that is there"}
{"t": "2026-12-18T02:02:35-05:00", "stamp": "observed", "cmd": "uv run python scripts/check_sizes.py --changed 9c079cb3b", "exit": 0, "why": "1 changed file, 0 over budget, 0 over ceiling"}
{"t": "2026-12-18T02:02:38-05:00", "stamp": "observed", "cmd": "uv run python scripts/static_delta.py --base 9c079cb3b", "exit": 0, "why": "PASS: 0 introduced in ruff/format/pyrefly/sizes"}
{"t": "2026-12-18T02:02:44-05:00", "stamp": "observed", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 9c079cb3b", "exit": 0, "why": "no seam touches detected"}
{"t": "2026-12-18T02:02:49-05:00", "stamp": "observed", "cmd": "make verify-changed BASE=9c079cb3b", "exit": 0, "why": "4 of 893 test files selected; 19 passed; static 10.3 s + tests 36.0 s = 49.5 s"}
{"t": "2026-12-18T02:03:45-05:00", "stamp": "observed", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "82/83, 0 of 4 walls STALE; 1 red = lander suite receipt stale (no lane land-suite)"}
{"t": "2026-12-18T02:02:20-05:00", "stamp": "derived", "why": "between verify-static-changed 02:02:18 and sizes 02:02:35", "cmd": "make log-lint", "exit": 2, "why": "pre-existing: 31 tracked historical logs lack ## LOG (all unchanged from base); our log not listed"}
{"t": "2026-12-18T02:05:28-05:00", "stamp": "observed", "why": "ps lstart of orphaned make sabotage; parent uv run python scripts/rederive.py hit the 120 s fabric cap", "cmd": "uv run python scripts/rederive.py", "exit": 124, "why": "timed out; orphaned make sabotage kept running in the worktree"}
{"t": "2026-12-18T02:07:26-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "every pin matches; report/stamps skipped on a dirty tree (transient zz_probe.py from the orphan sabotage run)"}
{"t": "2026-12-18T02:08:48-05:00", "stamp": "observed", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "82/84, 1 of 4 walls STALE (sabotage: census.json input moved since a4f0b4206) + suite receipt red"}
{"t": "2026-12-18T02:09:00-05:00", "stamp": "observed", "cmd": "make walls-refresh", "exit": 0, "why": "recorded sabotage red 59/60 (1 WRONG REASON, 210.1 s) — collided with the orphan sabotage run; clean rerun below"}
{"t": "2026-12-18T02:13:55-05:00", "stamp": "observed", "cmd": "uv run python scripts/sabotage.py --strict-coverage", "exit": 0, "why": "clean rerun: 60/60 guards bit (60 BITE), tree unchanged, 199.7 s"}
{"t": "2026-12-18T02:17:50-05:00", "stamp": "observed", "cmd": "make walls-refresh", "exit": 0, "why": "recorded sabotage green 60/60 (182.1 s) at 39423e7a1"}
{"t": "2026-12-18T02:20:59-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "at 44f9cd711: every pin matches, report unchanged, 0 of 4 walls to re-read"}
{"t": "2026-12-18T02:22:03-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "at d3368a65b: every pin matches, report unchanged, 0 of 4 wall(s) to re-read"}
{"t": "2026-12-18T02:22:22-05:00", "stamp": "observed", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "82/83, 1 red = suite receipt stale, 0 of 4 walls STALE, tree clean at d3368a65b"}
{"t": "2026-12-18T02:22:49-05:00", "stamp": "observed", "cmd": "make verify-changed BASE=9c079cb3b", "exit": 0, "why": "5 of 893 test files, 53 passed / 1 skipped, static 15.1 s + tests 145.0 s = 163.0 s"}
```

## 1. Where I started, and why there

Origin/land/final5 @ 9c079cb3b (lane/eval-loop-followups-1 is NOT in it — see §5). Read the
brief, its review, brief eval-loop-followups-1, PERF.md, eval.py / eval_sources.py / eval_readers.py,
eval_render.py, test_eval*.py, census_classes*.py, harness/perf/eval.json and perf_baseline.json.

## 2. The recon that paid, and the recon that did not

- **Paid:** `git merge-base --is-ancestor 6b8577f6a 9c079cb3b` + `git branch --contains 6b8577f6a`
  proved residual 3's test is on the unlanded lane branch only (local lane/land-75), not final5.
- **Paid:** a dry-run `eval.py --json` against both /tmp/oee1-eval-perf and /tmp/oee1-eval-perf-clean
  showed only the clean dir matches the reviewed rows (detail 13.1 ms n=20, web 29.0 ms n=20,
  plan_api 22.5 ms n=10); base's committed snapshot still carried the pooled n=44/44/23.
- **Did not pay:** reading the full HEAD/HOWTO pages first; the three residuals are docs/data-only
  and the relevant rules were the brief itself.

## 3. Decisions, and what decided them

- Recorded command adds `--journey-json harness-local/agent-workflow/records/studies/data/open-edition-eval-1/samples.json`
  (repo-relative, matching PERF.md's documented path) and points at the reviewed clean telemetry
  dir; PERF.md names the shared-records requirement and the fresh-checkout NOT MEASURED n=0 failure.
- Docstring edit keeps census_classes_different.py at 88/88 lines (budget): replaced the sentence
  in place instead of adding a line.
- Residual 3 is blocked, not done: the named test and its renderer change are absent on base;
  porting either would duplicate unlanded lane/eval-loop-followups-1 work.

## 4. Dead ends, with their price

- Considered replaying the committed record command with the old /tmp/oee1-eval-perf dir; rejected
  because it re-records the known pooled span n (detail 44) instead of the reviewed clean run.
- Considered adding a production-snapshot leaderboard test to base; rejected because base's
  leaderboard mixes units and prints parent share for parentless rows, so the test would pin the
  old behavior and conflict with followups-1's renderer fix when both land.
- The first rederive at 39423e7a1 hit the 120 s command cap after starting `make sabotage`; the
  orphan kept mutating `evidence/projection/zz_probe.py` while a second `walls-refresh` ran, which
  produced a false 59/60 WRONG REASON reading (210.1 s) and a transient dirty-tree skip. Clean
  rerun: `make sabotage` 60/60 bit (199.7 s); `make walls-refresh` signed it green (182.1 s).

## 5. What I could not find

- The leaderboard test named in the review (in `scripts/tests/test_eval.py`) on origin/land/final5:
  absent (`git diff 6b8577f6a..9c079cb3b` deletes it; followups-1 added it). Also absent:
  `test_open_edition_fixture_note_is_data_and_printed_on_row_and_ladder`,
  `test_committed_snapshot_carries_the_open_edition_pin_and_targets` and the `fixture` row field.

## 6. Where I waited

- `make eval` reused harness/perf/bench.json (no bench rerun); verify-changed 49.5 s, rederive
  ~69 s (parameter-proofs 60.8 s + scenarios 5.6 s), sabotage clean 199.7 s / walls-refresh 182.1 s;
  everything else < 2 s.

## 7. What I would delete, and what I would keep

- **Keep:** the explicit `--journey-json` in eval.json.command and the PERF.md shared-records
  sentence; the clean telemetry dir provenance.
- **Delete:** nothing new; the stale census_classes_different.py sentence is gone.

## 8. What I would tell the next lane, in three lines

1. origin/land/final5 @ 9c079cb3b does not contain lane/eval-loop-followups-1 (6b8577f6a); its
   leaderboard test and followups 2/3/4/5 changes are not on this tree.
2. After followups-1 lands, rewrite its leaderboard test to build its doc from
   `eval_sources.measure()/snapshot()` or the committed harness/perf/eval.json.
3. Re-recording the browser rows needs the shared records file present; pass `--journey-json`
   explicitly and use a clean telemetry dir.

## 9. Checks and receipts

- Owning tests: 39 passed in 0.39 s (test_eval*, test_check_perf*, test_census_classes).
- `make check-perf`: green — 5 journeys, 1 byte pin, 8 family shares within pin.
- `make verify-static-changed BASE=9c079cb3b`: green — 1 changed python file
  (census_classes_different.py 88/88, 0 left), doc sweeps green (after removing a citation of the
  absent followups-1 test from STATE.md).
- `static_delta --base 9c079cb3b`: PASS, 0 introduced in ruff/format/pyrefly/sizes.
- `check_sizes --changed 9c079cb3b`: 0 over budget, 0 over ceiling.
- seam: no seam touches detected.
- `verify-changed BASE=9c079cb3b`: green, 5/893 test files (test_view joined after the derived
  census/projection quotes), 53 passed / 1 skipped, static 15.1 s + tests 145.0 s = 163.0 s.
- `make walls-refresh`: sabotage re-read green 60/60 at 39423e7a1 (182.1 s); parameter-proofs
  and scenarios green 60.8 s / 5.6 s at 2274b7344; parity 5e30d6b51.
- `tip-audit --require-tip`: 82/83, 1 red = lander suite receipt stale at this tree (no lane
  land-suite), 0 of 4 walls STALE; see the final audit in STATE.md for the final commit sha.
- `log-lint`: exit 2 pre-existing — 31 tracked historical logs lack `## LOG`, all unchanged from
  base 9c079cb3b; this lane's log is not in the red list.
- `rederive.py` at the final clean commit: every pin matches, report page unchanged, 0 of 4
  walls to re-read; `tip-audit --require-tip` 82/83, 1 red (suite receipt), 0 of 4 STALE.

## Estimates

- Time spent: ~25 min (evidenced by lane-start 01:57:13 and the 02:21 clock reading).
- Re-record + docs/docstring: ~2 min (evidenced).
- Checks + rederive + wall re-reads + commits: ~20 min (evidenced by LOG stamps).

## 10. Tools I did not use, and why

- `make find` — `not_needed`: the brief named the exact review, followups and files
- `make explain` — `not_needed`: no red gate needed an explanation
- `make cost` — `not_needed`: every command was seconds or reused harness/perf/bench.json
- `make verdict` — `not_needed`: owning tests and static_delta attributed the diff directly
- `make lanes` — `not_needed`: one lane; no contested shared file claim in this checkout
