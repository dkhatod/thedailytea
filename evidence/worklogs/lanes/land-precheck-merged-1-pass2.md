# land-precheck-merged-1-pass2 — work log

Lane `lane/land-precheck-merged-1-pass2` off `lane/land-precheck-merged-1` @ `84aaa43c9`, merged
with the floor `origin/land/final5` @ `08386e4eb` (already an ancestor: merge was a no-op). Worktree
`/tmp/wt-lpm1p2` (`git coworktree add -b lane/land-precheck-merged-1-pass2 /tmp/wt-lpm1p2
lane/land-precheck-merged-1`). Reviewed: `reviews/land-precheck-merged-1.json` — 5 followups, no
blockers. This pass closes all five. No merge, no push; never land-suite/verify-fast/verify-full.

## LOG

```jsonl
{"t": "04:48", "stamp": "observed", "cmd": "git coworktree add -b lane/land-precheck-merged-1-pass2 /tmp/wt-lpm1p2 lane/land-precheck-merged-1 && git merge --no-edit origin/land/final5", "exit": 0, "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -p no:randomly -k 'budget_kill or depth or colour or all_skip'", "exit": 1, "why": "red first: 6 new unit tests fail before the land_precheck.py edit"}
{"t": "~05:00", "stamp": "derived", "cmd": "git commit (ca82f4d8a → amended b61df89a3)", "exit": 0, "why": "budget-kill skip, depth+NO_COLOR child env, ANSI strip, doc fourth mode, §10 rows"}
{"t": "~05:02", "stamp": "derived", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -p no:randomly -k selects_this_file", "exit": 0, "why": "new scratch case: a diff selecting test_land_precheck.py skips it inside the precheck (101.8 s total incl. scratch tree)"}
{"t": null, "stamp": "none", "cmd": "uv run python harness/devx/worklog_lint.py", "exit": 1, "why": "own log green; 1 red = pre-existing verify-changed-plugin-edges-1.md (base same 1, not 6)"}
{"t": null, "stamp": "none", "cmd": "uv run python harness/devx/worklog_lint.py --repo /tmp/lpm-wt", "exit": 1, "why": "base 08386e4eb: 165 tracked logs, 1 red (verify-changed-plugin-edges-1.md)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "scripts_inventory land_precheck lines 328 → 360; every other pin unchanged"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 08386e4eb", "exit": 0, "why": "PASS — every remaining failure predates 08386e4eb; pre-existing 0"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 08386e4eb", "exit": 0, "why": "5 changed file(s), 0 over budget, 0 over ceiling"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 08386e4eb", "exit": 0, "why": "no seam touches detected"}
{"t": "05:11", "stamp": "observed", "cmd": "uv run python scripts/land_precheck.py --base 08386e4eb", "exit": 1, "why": "own-diff precheck: owning-tests exit 0 skipped — killed at the 240 s budget on 23 test file(s) (244.5 s); derived-pins refused tree is dirty (untracked worklog)"}
{"t": "~05:21", "stamp": "derived", "cmd": "make verify-changed BASE=08386e4eb", "exit": 2, "why": "first run: 294 passed, 1 failed, 1 skipped — the new depth case's wall bound (took < 90) under two workers, not a code failure"}
{"t": "05:25", "stamp": "observed", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -p no:randomly -k selects_this_file", "exit": 0, "why": "the depth case passes in 42.6 s; owning-tests stage skipped in 4.7 s on exit 5"}
{"t": "~05:25", "stamp": "derived", "cmd": "uv run python -m pytest scripts/tests/test_explain_targets.py -q -p no:randomly", "exit": 0, "why": "14 passed in 0.48 s; no make target added, surface unchanged"}
{"t": "05:36", "stamp": "observed", "cmd": "make verify-changed BASE=08386e4eb", "exit": 0, "why": "green: 23 of 903 test file(s) selected, static 17.9 s + tests 585.2 s = 608.4 s, 295 passed, 1 skipped"}
{"t": "~05:36", "stamp": "derived", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "86/87, 0 of 4 walls STALE at 499990ae1; the one red is the land-suite receipt (the lander's)"}
{"t": "05:37", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "every pin matches this tree at 499990ae1; report page unchanged, 0 of 4 walls to re-read"}
{"t": "05:54", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "re-read the sabotage wall 64/64 (336.4 s) at dbc000e4d after the census commit moved its inputs; tree unchanged 0 -> 0"}
```

**Wall clock:** 04:48 → (see STATE.md)   **Commands:** ~40   **Guarded seconds:** the precheck's own
owning-tests run exercises the 240 s budget (not a wide gate)

## 1. Where I started, and why there

Read `HEAD.md`, the three HOWTOs, the brief, `reviews/land-precheck-merged-1.json` (5 followups),
the original worklog + `STATE.md`, then `scripts/land_precheck.py` (328 lines),
`scripts/land_check.py` (616 lines, not 613), `docs/harness/LANDING.md` and
`scripts/tests/test_land_precheck.py`. Verified the review's numbers before editing: `wc -l`
`land_check.py` = 616 (586 at 08386e4eb, +30 net — 39 added, 9 removed), and `worklog_lint.py`
on base `/tmp/lpm-wt` = 1 red (`verify-changed-plugin-edges-1.md`), not 6.

## 2. The recon that paid, and the recon that did not

Paid: reading `harness/devx/worklog_lint.py`'s §10 parser (`_verb`, `_value_candidates`,
`defects`) — the row block wants a marked kit verb and one of the seven enum values, so the fix
was a rewrite of five bullets, not formatting; and measuring pytest's exit code for a module skipped
by `LAND_PRECHECK_DEPTH` — `allow_module_level=True` gives `1 skipped` but **exit 5**
(`NO_TESTS_COLLECTED`), which `stage_owning_tests` would have called a red defect. That is a
second skip shape, fixed with the budget kill.

Did not pay: probing which test `impact.select` attributes to a diff touching
`scripts/land_precheck.py` — the selector answers `fallback: no importer` (declared subprocess
consumer, no static importer), so the real-tree proof touches `scripts/tests/test_land_precheck.py`
itself (the pytest changed-test rule selects it). Also paid for nothing: trying to drop `_rederive`
from that scratch case — `scripts/scripts_inventory.json` records `land_precheck.lines`, so
derived-pins reds without the re-derivation.

## 3. Decisions, and what decided them

- **A budget kill is a skip, not a defect.** `stage_owning_tests` returns `(0, "skipped — owning
  tests exceeded the 240 s precheck budget on N test file(s); make land-suite owns them")`; the
  existing `SKIP` prefix already makes `run_precheck` count it and exit 0. Cost to reverse: one
  return.
- **pytest exit 5 is also a skip** (`PYTEST_NO_TESTS`): a selected test file that skips itself
  under `LAND_PRECHECK_DEPTH` collects nothing, and that must not red the precheck.
- **The child env is merged, not replaced.** `proc.run`'s `env` replaces the environment, so
  `_child_env()` is `{**os.environ, "LAND_PRECHECK_DEPTH": "1", "NO_COLOR": "1"}`; it is passed
  to the scoped linters and the owning-tests pytest. `NO_COLOR` is belt-and-braces beside the strip.
- **ANSI is stripped where every line is read.** `_output(ran)` runs one regex over both streams;
  `_item`, `_says`, the doc-freshness `EXPIRED` picker and the owning-tests `FAILED` picker all
  use it, so no red item can carry an escape.
- **The doc says what the code does**: `--precheck` is a **fourth** mode; the six stage timings
  name owning-tests (skipped at the 25-file cap on land-75, 11.3–13.9 s on a narrow landing); the
  budget-kill and exit-5 semantics are stated.

## 4. Dead ends, with their price

- Appending `"\n# probe: a moved test file\n"` to `test_land_precheck.py` failed the precheck's
  *static* stage: ruff format wants two blank lines before a trailing top-level comment. ~2 min.
- Dropping `_rederive` from the new scratch case: derived-pins red (scripts_inventory lines). ~3 min.
- The first detached precheck run died with my shell timeout at 120 s (foreground tool deadline), not
  a code failure; re-run with `nohup`. ~2 min.
- The new depth scratch case bounded wall time (`took < 90`) and failed inside `make verify-changed`
  under two workers (it passed standalone at 101 s); the bound is now the `owning-tests` stage's own
  seconds printed on the line (`< 60`), which is 4.7 s with the depth guard and 240 s without it.
  ~4 min (one 481 s verify-changed re-run).

## 5. What I could not find

An existing env knob for precheck depth — `DEPTH_ENV` existed only in the test module, never passed
by the precheck itself; the real lander's environment never had it. That was the defect.

## 6. Where I waited

The scratch-tree case (101.8 s: uv sync + one precheck) and the own-diff precheck run (see §9).

## 7. What I would delete, and what I would keep

Delete nothing. Keep `MAX_TEST_FILES = 25` (it is still the other half of the bound) and the
`SKIP` prefix convention: it is what let the budget kill become a skip without touching
`run_precheck`'s red/green logic.

## 8. What I would tell the next lane, in three lines

If you make a bounded stage kill look red, you have made the tree's speed the tree's defect: report
`skipped —` and let `land-suite` own it. A child process that can recursively re-enter this test
file needs `LAND_PRECHECK_DEPTH=1` in its **environment** (not only in a test helper), and pytest's
exit 5 is the shape of a module that skipped itself. `wc -l` the file before quoting its line count.

## 9. Honest numbers

- Red-first: 6 new unit tests failed before the edit and pass after; the new scratch-tree case
  passes against the fix (101.8 s incl. uv sync).
- `land_precheck.py` 328 → 360 lines; `land_check.py` 586 → 616 (ceiling 700, no budget raise);
  `test_land_precheck.py` 433 → 547 lines; `rederive.py` 214 → 214.
- Budget kill: injected `TIMEOUT` (124) at the stage and at `run_precheck` → exit 0,
  `owning-tests · exit 0 · skipped — …`, closing line `green — 6 of 6 … 1 skipped`.
- Depth guard on a real scratch tree: touching `test_land_precheck.py` selected 1 file; the child
  collected 0 tests in 4.7 s and the stage printed `skipped — pytest collected no tests …`
  (review's kill: 259.7 s exit 1 on the 23-file own diff).
- `log-lint`: base 08386e4eb 1 red, tip 1 red (the same `verify-changed-plugin-edges-1.md`);
  own logs green.
- Own-diff precheck (the lane's 14-file landing diff, `--base 08386e4eb`, 23 selected test
  files): static 0.5 + doc-freshness 2.1 + static-delta 13.1 + sizes 0.5 + owning-tests **exit 0,
  `skipped — owning tests exceeded the 240 s precheck budget on 23 test file(s); make land-suite
  owns them` (244.5 s)** + derived-pins refused `tree is dirty` because the untracked pass2
  worklog existed at the time (total 260.7 s). The review's exit 1 red at 259.7 s is now exit 0 at
  the stage; the clean tree's pins mode is re-measured by `rederive.py` below (every pin matches).
- Checks at `499990ae1` (tree clean): `make verify-changed BASE=08386e4eb` **green** — 23 of 903
  test file(s), static 17.9 s + tests 585.2 s = 608.4 s, 295 passed, 1 skipped; `test_land_precheck.py`
  and `test_land_check.py` are both in that selection; `test_explain_targets.py` 14 passed (0.48 s);
  `check_sizes --changed 08386e4eb` 5 changed, 0 over budget, 0 over ceiling;
  `static_delta --base 08386e4eb` PASS; `harness.py check --fail-on-seam` 0; `rederive.py` every
  pin matches, 0 of 4 walls to re-read; `tip_audit --require-tip` 86/87, 0 of 4 walls STALE (the
  one red is the stale `make land-suite` receipt, the lander's); `worklog_lint.py` 1 red, the
  pre-existing `verify-changed-plugin-edges-1.md`.
- The pass2 work log itself is counted by the census as one more consumer doc for `explain` and
  `tip-audit` (119 → 120, 175 → 176), so the census commit moved the sabotage wall's input
  digest: `rederive.py` re-read it **green, 64/64 guards bit, 336.4 s, tree unchanged 0 → 0** at
  `dbc000e4d`, recorded in `scripts/tip_stamps.json`; the next clean `rederive.py` reports
  every pin matches and 0 of 4 walls to re-read.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — `not_used`: the brief and review named every file; read them directly.
- `make explain` — `not_used`: the gates were read from `worklog_lint.py` and `land_precheck.py`.
- `make cost` — `not_run`: no budget was changed and no heavy tool was priced.
- `make verdict` — `not_run`: scoped checks only; no wide gate ran, no inherited red to attribute.
- `make lanes` — `not_used`: single-lane worktree, no shared edits.
- `make land-suite` / `verify-fast` / `verify-full` — `not_run`: the brief forbids them in a lane.
