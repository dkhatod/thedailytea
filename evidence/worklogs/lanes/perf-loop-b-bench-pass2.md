# perf-loop-b-bench-pass2 — work log

**Wall clock:** 2026-12-16T22:38:10-05:00 → 2026-12-16T23:00:00-05:00 (lane-start ran late; see §1)   **Commands:** 30   **Guarded seconds:** unknown
**Tip at start:** b0ad601a9   **Tip at end:** 4be808750   **Files touched:** 8

## LOG

```jsonl
{"t": "2026-12-16T22:38:10-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git fetch origin && git merge-base --is-ancestor b0ad601a9 origin/land/final5", "exit": 1, "why": "recon: base is not in final5"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/perf-loop-b-bench-pass2 /tmp/wt-plb2 lane/perf-loop-b-bench", "exit": 0, "why": "worktree"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_explain_provenance.py::test_every_target_has_one_row_and_no_row_is_a_ghost scripts/tests/test_projection_census.py::test_the_committed_census_is_what_the_script_prints_now -q", "exit": 1, "why": "red first: both blockers fail at b0ad601a9"}
{"t": null, "stamp": "none", "cmd": "sed -n '65,125p;190,250p' scripts/explain_provenance.py", "exit": 0, "why": "shape of non-gate rows"}
{"t": null, "stamp": "none", "cmd": "cat scripts/explain_queue.py", "exit": 0, "why": "derived_invokers reads only [[instrument]] and workflow run: lines"}
{"t": "2026-12-16T22:30:38-05:00", "stamp": "observed", "cmd": "git commit -m 'fix(explain): a PROVENANCE row for make bench (manual, 0 readers, registered not instrument)'", "exit": 0, "why": "first green commit (amended after size fix)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_explain_provenance.py scripts/tests/test_explain_targets.py scripts/tests/test_explain.py -q", "exit": 0, "why": "51 passed"}
{"t": null, "stamp": "none", "cmd": "make explain ARGS=bench", "exit": 0, "why": "non-gate answer still prints"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census updated 62->63 / 23->24"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q", "exit": 1, "why": "doc numbers stale from census"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q", "exit": 0, "why": "10 passed after doc + view budget update"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed b0ad601a9", "exit": 1, "why": "explain_provenance.py 713 lines > 700 budget"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed b0ad601a9", "exit": 0, "why": "700/700 at budget after one-line row"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=b0ad601a9", "exit": 2, "why": "test_view budget 18327 != 18341 live/census"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_view.py -q", "exit": 0, "why": "34 passed, 1 skipped (dirty tree)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base b0ad601a9", "exit": 0, "why": "PASS"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "suite pre-existing red + 4 walls stale on explain_provenance.py"}
{"t": null, "stamp": "none", "cmd": "make lane-start LANE=perf-loop-b-bench-pass2", "exit": 0, "why": "ran late: after the edit and first commit"}
{"t": "2026-12-16T22:40:14-05:00", "stamp": "observed", "cmd": "git commit -m 'docs(worklog): perf-loop-b-bench-pass2 — the two blockers, the row at 700/700, the pins re-derived'", "exit": 0, "why": "worklog + STATE committed before the final rederive"}
{"t": "2026-12-16T22:40:53-05:00", "stamp": "observed", "cmd": "git commit -m 'chore(pins): re-derive census.json, the doc numbers and view.py map budget at the final tree'", "exit": 0, "why": "derived files last (census 86/13, tip-audit 64/25)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/sabotage.py", "exit": 2, "why": "BASELINE RED doc-citation-symbol: 2 stale census.py::CLASSES citations"}
{"t": "2026-12-16T22:46:41-05:00", "stamp": "observed", "cmd": "git commit -m 'fix(docs): the two census.py::CLASSES citations point at the split census_classes.py'", "exit": 0, "why": "makes the sabotage wall green again"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "walls-refresh at clean tree: sabotage 43/43 BITE green, parameter-proofs 17/17, scenarios 49, parity 76"}
{"t": "2026-12-16T22:49:49-05:00", "stamp": "observed", "cmd": "git commit -m 'chore(pins): walls re-read at 5e036317f'", "exit": 0, "why": "tip_stamps.json committed last"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=b0ad601a9", "exit": 0, "why": "green: 16 files selected, 220 passed, 1 skipped, 175.8 s"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "65/66, 0 walls STALE, only the lander suite receipt red"}
```

## 1. Where I started, and why there

`/tmp/wt-plb2` on `lane/perf-loop-b-bench-pass2` off `lane/perf-loop-b-bench` = `b0ad601a9`
(checked `git merge-base --is-ancestor b0ad601a9 origin/land/final5` → exit 1, so the branch is not
in `final5`; base is `b0ad601a9` as the brief said). Read `docs/harness/HEAD.md`, the brief,
`harness-local/agent-workflow/reviews/perf-loop-b-bench.json`, and the two owning test files.
Both blocker tests were red at the base in the first command (exit 1 for each: `1 make target(s) are
in no PROVENANCE row at all: ['bench']`; `evidence/projection/census.json is stale`).

`make lane-start` ran **late** (22:38, after the edit and first commit) because the brief did not
name it and I went straight at the blocker tests. The header's start is the lane-start stamp, not
my first probe; the commit row carries `git log`'s `%cI`.

## 2. The recon that paid, and the recon that did not

Paid:
- `scripts/explain_provenance.py`'s `brief-check` and `ops` rows: both are `manual`/0 in the
  queue, and `brief-check` spells out why a `[[registered]]` row is neither invoker nor reader.
  `scripts/explain_queue.py::derived_invokers` reads only `[[instrument]]` commands and workflow
  `run:` lines, so `bench`'s `[[registered]]` row (harness/selftest.toml:762) gives `manual`.
- `scripts/explain_non_gates_probes.py` already declares `bench` a non-gate beside `engine-ab`
  (`make explain ARGS=bench` answers), so the missing piece was only the provenance row.
- `evidence/projection/census.py::consumers` runs `git grep -l`, so a *committed* worklog counts
  and an untracked one does not: the worklog has to land before the final `rederive.py`.
- `scripts/explain_provenance.py` was at **699/700** lines: a 15-line `declared=` row measured 713
  and reddened `check_sizes`; the compact one-line row lands at 700/700.

Did not pay: grepping for a code reader of `harness/perf/bench.json` — there is none on this tree
(only `compose_bench_summary.py` itself and `test_compose_bench.py`; the design's C pin
`scripts/perf_baseline.json` is not here). So `readers=0` is the honest count, not 1.

## 3. Decisions, and what decided them

- **Row shape**: `Provenance("bench", "harness/perf/bench.json", 0, "manual"),  # [[registered]],
  no code reader` — one line, at 700/700 lines (700 budget, 699 at base), sitting beside
  `engine-ab`. A multi-line `declared=` row is not possible without splitting the file; the comment
  carries the reason and the worklog carries the full one. Reversal: one line.
- **`manual` + 0** rather than inventing a reader: `derived_invokers` ignores `[[registered]]`,
  the `[[instrument]]` convention does not apply, and nothing else reads `bench.json`. Cost: `bench`
  prints in `make explain`'s deletion queue (`--map` grows 7 B, 18334→18341); that is the truthful
  state and the row names itself in the queue.
- **`scripts/view.py` `full_budget_bytes` 18327→18341**: `test_view.py` pins live `--map` bytes ==
  census `explain map` == `view.py`'s budget. At base the committed census read 18334 while
  `view.py` still read 18327, so that test was red at base for the same stale-pin class; after the
  rederive all three agree at 18341.
- **`docs/projection-layer-design.md`**: the doc's quoted numbers moved twice (after the worklog
  commit, the final census reads explain 85 = 41 code / 11 docs / 20 tests / 13 records, tip-audit
  64 = 25 / 3 / 11 / 25, map 18 334→18 341, wall inputs parameter-proofs 69→70 and scenarios
  128→129; sum line 271→274).
- **Two stale citations fixed** (`docs/projection-layer-design.md:48`,
  `scripts/rederive.py:91`): both named `evidence/projection/census.py::CLASSES`, which the
  previous lane moved to `evidence/projection/census_classes.py`; `doc-citation-symbol` was
  BASELINE RED at b0ad601a9, so the required `make walls-refresh` recorded the sabotage wall red.
  Pointing both at `census_classes.py::CLASSES` made it 43/43 BITE green. Two words, no logic.

## 4. Dead ends, with their price

- **The 15-line row with a full `declared=` string** (713/700, `check_sizes` 1 over budget, 1 over
  ceiling): ~3 min to write and revert; fix was the compact one-line row. Signal: `check_sizes
  --changed b0ad601a9`.
- **Assuming the two blocker tests were the whole red**: after the rederive, `test_projection_census`
  was 3 red on the doc's quoted numbers and `verify-changed` (15 files, 153.2 s) was 1 red in
  `test_view` on the `full_budget_bytes` pin. Cost ~3 min + one 140 s test run. Lesson: rederive is
  not done until `test_view` and `test_projection_census` are both run.
- **The first `walls-refresh` recorded sabotage red (42/43 BITE, 1 BASELINE RED)**: the one guard
  was `doc-citation-symbol` on the two `census.py::CLASSES` pointers above — a baseline red at
  b0ad601a9, not the mutation. Cost one 87 s `sabotage.py` run + one 103 s re-read after the fix.
  Signal: `uv run python scripts/sabotage.py` prints the BASELINE RED guard and its two citations.

## 5. What I could not find

Whether `harness/perf/bench.json` is read by any code on a landed tree: no code path, no gate, no
script reads it today (only `compose_bench_summary.py` and its test). A tool that listed the
`git grep` hits for a record path with their bucket would have answered it in one line instead of
three greps. Also: no way to fit a `declared=` string in `scripts/explain_provenance.py` without
a split; the 700-line ceiling is now exactly reached and the next provenance row has to move rows
into a sibling module (the docstring already says the split is the honest shape).

## 6. Where I waited

- `make verify-changed BASE=b0ad601a9`: first 153.2 s (15 files, 1 red on the `view.py` pin), final
  175.8 s (16 files, 220 passed, 1 skipped).
- `uv run pytest scripts/tests/test_view.py -q`: 76.8 s (34 passed, 1 skipped on a dirty tree).
- `walls-refresh` (inside `rederive.py`): sabotage 103.0 s, parameter-proofs 54.0 s, scenarios
  6.1 s, parity 9.3 s; total measured 267.8 s then recorded. The first pass was 82.1 s sabotage
  baseline-red on the stale citations.
- `make lane-start`, `rederive.py`, `census.py`, `check_sizes`, `static_delta`: each ≤ 3 s.

## 7. What I would delete, and what I would keep

Keep: `scripts/view.py`'s `full_budget_bytes` equality test — it is what caught the second home of
the `explain map` byte count when the committed census and `view.py` disagreed. Would delete (next
pass, not here): that second pin itself; `view.py` could read `evidence/projection/census.json`'s
`byte_baselines["explain map"]` instead of carrying its own literal, which is the reason it was 7 B
stale at base. (The one deletion this lane did believe in and make: the two `census.py::CLASSES`
pointers, which were pointing at a symbol that no longer lived there.)

## 8. What I would tell the next lane, in three lines

- `scripts/explain_provenance.py` is at **700/700**; any new row needs the split the module
  docstring asks for first, not a shorter row.
- After any edit to `scripts/explain_provenance.py`, run `uv run python scripts/rederive.py` **at
  the final commit** and then fix three places from its numbers: `docs/projection-layer-design.md`
  (§2, §6, §9, §10), `scripts/view.py::full_budget_bytes`, and `evidence/projection/census.json`.
- Check `test_view.py` and `test_projection_census.py` explicitly; `verify-changed --plan` names 15
  tests for this file and does NOT include `test_projection_census.py` (it is not in that import
  closure).

## 9. Honest numbers

- Elapsed since the first probe ~22:20 → 22:39 (~19 min), **derived** from the commit time
  22:30:38 and `lane-start` at 22:38:10; not an observed start.
- Red→green: `test_explain_provenance.py::test_every_target_has_one_row_and_no_row_is_a_ghost`
  exit 1 → 0; `test_projection_census.py::test_the_committed_census_is_what_the_script_prints_now`
  exit 1 → 0; `test_projection_census.py` 10 passed; `test_explain_provenance.py` +
  `test_explain_targets.py` + `test_explain.py` 51 passed; `test_view.py` 34 passed, 1 skipped.
- `verify-changed` final at `cb75214c8` (receipt-d52b55c993bff6af): selected 16 test files
  (test_rederive joins after the `rederive.py` citation fix), **220 passed, 1 skipped, 126.3 s**
  (static 7.1 s + tests 116.4 s); the prior clean run at `80086e89e` was 175.8 s
  (receipt-cdf14826cb46ec0f). `test_view.py`'s one skip is the clean-tree baseline, asserted
  separately as 34 passed.
- `tip-audit --require-tip` final at `cb75214c8`: 65/66, 0 of 4 walls STALE, walls green reads at
  `5e036317f`; the sole red is `suite` (`evidence/suite_green.json` read at `e058b0691206`) —
  the lander's, never run `land-suite` in a lane.
- No seconds saved estimate; this lane is a pin fix, not a speed change.

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief named the two files and I read them directly.
- `make explain` — `not_used` as a lookup (the brief named the convention); I ran `make explain
  ARGS=bench` only to prove the answer still prints.
- `make cost` — `not_used`: the runs are known cheap except `verify-changed` (153.2 s, caught by
  its own receipt); no command was re-run blind.
- `make verdict` — `not_used`: the lane is not a merge and the suite red is the lander's.
- `make lanes` — `not_used`: single worktree, nobody else edits these two files.
