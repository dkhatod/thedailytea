# lane/ci-calls-floor-pass2 — close the two blockers on `lane/ci-calls-floor`

**Next command:** re-review `harness-local/agent-workflow/reviews/ci-calls-floor.json` at this
tip, then `make land-check BASE=0aab0be8e LANE=ci-calls-floor` (or `ARGS='--lane ci-calls-floor'`).

## Where I started

Worktree `/tmp/wt-cicf2` from `lane/ci-calls-floor` @ `222f6eaf8` (review JSON: 2 blockers,
6 followups), rebased onto `origin/land/final5` @ `0aab0be8e`.

## What changed

- **Blocker 1 (ARGS leakage):** `scripts/tests/test_verdict_base.py::make_dry` scrubs every
  make-exported override from the child env, not only `MAKEFLAGS` (GNU Make 3.81 exports
  command-line variables into the recipe env as well as `MAKEFLAGS`; a probe measured
  `MAKEFLAGS=[LANE=cover ARGS=--lane\ ci-calls-floor BASE=9b6d5adb5]` and all three in `env`).
  `BASE`/`ARGS`/`LANE` are scrubbed by name and any other name is read from `MAKEFLAGS` tokens.
  `Makefile`'s `land-check` also takes `LANE=<lane>` as the non-colliding channel while
  `ARGS='--lane <lane>'` still works.
- **Blocker 2 (fresh-checkout red):** `scripts/tests/test_tip_inputs.py::test_a_certificate_never_names_a_path_the_commit_does_not_carry`
  builds its own fixture (tracked Makefile/script/budget + an untracked `local/corpus/` created
  after the commit) instead of asserting the untracked `harness-local/corpus/` exists; the
  real-checkout loop still proves every wall certificate names only paths `HEAD` carries.
  `test_tip_inputs.py` was at its 218-line budget, so the end-to-end hand-table test moved to
  `scripts/tests/test_tip_audit.py` and the recorded budget shrank 218→196.
- **Worst-case CI wall:** `backend` job `timeout-minutes` 20→40 (fallback `make verify-fast` is
  1 364 s measured alone vs 1 200 s old budget; worst case ~1 400 s floor + ~25 s other floor
  stages + CI-only steps ≈ 1 600–2 000 s).
- **Followups:** `.github/workflows/*.ya?ml` classified as code in `scripts/land_check.py`
  (`CODE_PATTERNS`, keeping `pyproject.toml`/`harness.toml`/`openapi.json` config), tests in
  `test_land_check.py`; REVIEW.md notes the workflow rule and the `base..HEAD`-only limit;
  `docs/testing-and-deployment.md` notes the unreachable force-push `before` sha and timeout 40.
- **Rebase** onto `0aab0be8e` with the 4 pin/receipt conflicts resolved by `--theirs` then
  re-derived at the final tree + a fresh `make land-suite` receipt.

## Recon that paid

- `reviews/ci-calls-floor.json` read whole first (blocker commands exact).
- A 2-line GNU Make 3.81 probe showed both export channels (`MAKEFLAGS` and recipe env).
- `scripts/check_sizes.py --changed 0aab0be8e` named `scripts/tests/test_tip_inputs.py: 249
  lines, budget 218` — forced the split rather than a budget raise (`--write` refuses raises).

## Dead ends and their price

- Leaving the rewritten test in `test_tip_inputs.py` (249 lines): static gate red (~12 s);
  moved the end-to-end wall test to `test_tip_audit.py`; shrink recorded 218→196.
- Naming `openapi.json` in a `land_check.py` comment made census's IR regex classify land_check
  as `collected`; reworded the comment to "the API schema", census back to `ir: []`.
- Host had no `rg` on PATH: 6 `scripts/tests/test_check_search_truth.py` tests failed on the
  first `land-suite` run (exit 127 / refused). Fetched the Homebrew ripgrep 16.0.0 bottle into
  `/tmp/rg-bin` (no host install) and re-ran; the repo itself was not changed for it.

## What I could not find / did not measure

- No live GitHub Actions run: CI timings are local (`verify-fast` 1 364 s from HEAD.md);
  cold-runner `uv sync` and base-venv sync remain unmeasured.

## Where I waited

- `rederive` walls refresh: 230 s (sabotage 131 s, parameter-proofs 67 s, scenarios 8 s,
  parity 12 s). `land-suite`: 13 min on the first (rg-less) run; final receipt carries its own.

## Three lines for the next lane

1. `make land-check BASE=<sha> LANE=<lane>` is the non-colliding spelling; `ARGS='--lane <lane>'`
   still works because `make_dry` scrubs make-exported overrides.
2. Never assert an untracked working directory exists in a test; build the fixture in `tmp_path`.
3. `scripts/tests/test_tip_inputs.py` is at its 196-line budget — split before growing it again.

## Estimates

- `evidenced` — probe, test reds/greens, land-check stages, rederive, walls-refresh and
  land-suite timings on this machine. `unevidenced` — CI runner cold sync and cache-miss cost.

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
{"t": "2026-12-16T19:22:59-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "scripts/check_sizes.py --changed 0aab0be8e", "why": "named scripts/tests/test_tip_inputs.py: 249 lines, budget 218 — forced the split rather than a budget raise"}
```
