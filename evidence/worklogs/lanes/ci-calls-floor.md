# lane/ci-calls-floor — verify.yml calls the floor verb instead of re-spelling its check list

**Next command:** `make land-check BASE=9b6d5adb5` on the landed tip; the review-verdict gate is
opt-in (`ARGS='--lane <lane>'`) and the lander brief (manager-owned) has to point at it.

## Where I started

Worktree `/tmp/wt-cicf` from `origin/land/final5` @ `9b6d5adb5` (the landing floor: `make
land-check`, `make land-suite`, the suite-green receipt, tip-audit 66/66 measured green at base).

## What verify.yml ran before, and what it runs now

- Before: the backend job ran `tip_audit.py --require-tip` (the floor's own stage 6), a
  spelled-out "verify-fast, Python half" (`uv run ruff check .`, `uv run pyrefly check . …`,
  `uv run lint-imports`, `uv run python scripts/check_sizes.py`, observed fast pytest), docs-drift,
  pip-audit, the seeded DB + migrations, drills D1/D2/D4, the seam gate, observed slow pytest, the
  visibility lake steps and the gate verdict; 6 jobs (backend, frontend, e2e, security,
  docker-boot, env-matrix). The floor's six stages ran in no workflow.
- Now: the backend job runs `make land-check BASE="$COMPARE_BASE"` after the migrations (its
  owner tests need the seeded DB, and it must run on a clean tree); `COMPARE_BASE` is one workflow
  env expression — the seam gate's own (`pull_request.base.sha` / push `before`), and the seam
  gate now reads `env.COMPARE_BASE`, one owner. The spelled-out static lines and the duplicate
  tip-audit step are deleted. `uv run lint-imports` stays as a CI-only step: the floor does not
  run it, and docs/ARCHITECTURE.md says the layering is enforced in CI, so removing it with the
  block would have left import-linter called by no workflow. The observed fast and slow pytest
  suites stay (CI-only: the floor runs the tests the diff owns, not the whole tree, and the run
  is what the lake and the PR comment read). A new `land-suite` job (`if: push to land/**`,
  `fetch-depth: 0`, timeout 25) runs `make land-suite` — the floor has no `FULL=1`; its full-suite
  path is `--suite`, i.e. `scripts/tests` + the `evidence/suite_green.json` receipt — and uploads
  the receipt. `npm ci` in the backend job installs the frontend tree because
  `verify_changed`'s fallback is `make verify-fast`, whose frontend stage is `npm run check`.
- Floor's tip-audit `suite_green` check means every tree that moves needs a fresh committed
  receipt (it already did before this lane: the old tip-audit step ran the same check).

## Recon that paid

- `scripts/land_check.py` + `scripts/tests/test_land_check.py` + `Makefile` floor recipes: the
  floor's actual stages, exit codes (0/1/2), the clean-tree rule for `pins` and `land-suite`, and
  that `FULL=1` does not exist (`--suite` does).
- `harness/tests/test_ci_names_the_size_gate.py` and `scripts/tests/test_static_argv_parity.py`:
  the two files that pin verify.yml's static list; both had to change with the workflow (rewritten:
  the workflow must call `make land-check` and must not re-spell ruff/pyrefly/check_sizes/tip-audit).
- `scripts/explain*.py` census: every workflow step must classify (`STEP_RULES` → a gate id in the
  catalogue or `SETUP`), every new SETUP step must be in `ALLOWED_BLOCKING`, every `make <target>`
  in a workflow makes that target CI-invoked (PROVENANCE rows for land-check/land-suite moved from
  manual to `ci:verify.yml`), and a target name may not be both a gate id and a declared non-gate.

## Dead ends and their price

- Adding the two floor `StepRule`s to `scripts/explain_shape_steps.py`: 79/79 budget, red on the
  first line (`size: 89 lines, budget 79`). Fix: the CI-only gate block moved to a new
  `scripts/explain_shape_ci.py` and is spliced in before `SETUP_RULES`, order unchanged. ~8 min,
  and it cost a re-derive (census 95, EXPECTED 169→170, reachable live 296→297).
- Naming the new gate ids `land-check`/`land-suite`: census red (`duplicated` — those names are
  declared non-gate targets). Renamed `ci-land-check`/`ci-land-suite` (+ `ci-import-linter`).
- `harness/tests/test_verification_workflow.py` is 782/782: every edit there had to be
  line-neutral (the two step-name constants, one `section.index`, one assertion). New workflow
  tests went into `test_ci_names_the_size_gate.py` instead.
- `scripts/tests/test_static_argv_parity.py` had 3 lines of room under its 700 ceiling: the old
  two workflow tests were replaced in place, net 683 lines.

## What I could not find / verify

- No CI run to measure: the cost numbers are the local warm stages printed by `land-check`, and
  the CI cold cost (uv sync, base venv for `static_delta`) is unevidenced.
- `scripts/explain_shape_steps.py`'s `\bruff check \.` rule now matches no workflow step (ruff is
  the floor's, scoped) — left in place; the census does not require rules to be used.
- The nightly workflow's schedule runs `main` (out of scope, unchanged).

## The one deletion I believe in

The re-spelled static block and the duplicate `tip_audit.py --require-tip` step in
`verify.yml`'s backend job — the floor owns both, and the workflow that spelled them had no caller
for `scripts/tests` and no call to the floor at all.

## Three lines for the next lane

- `make land-suite` on a clean tree is the only way to refresh `evidence/suite_green.json`; commit
  only the receipt and the digest does not move (559 s here, 1843 passed, 4 skipped at base).
- Adding a workflow step is a 4-file change: verify.yml, `STEP_RULES` (or the new
  `explain_shape_ci.py`), a Gate row in `explain_gate_lane.py`, and `ALLOWED_BLOCKING` if it is
  SETUP.
- `make land-check BASE=<sha> ARGS='--lane <lane>'` now refuses a code diff without a landable
  `harness-local/agent-workflow/reviews/<lane>.json`; the file is untracked, so CI never passes
  `--lane`.

## Estimates

- `land-check` locally on this diff: **evidenced** — 256 s total (`owner-tests` 233 s over 37
  selected test files, parity trio 8.6 s, sizes 0.2 s, static delta 5.1 s, tip-audit 5.0 s);
  `verify-changed` alone on a doc-only tree was 11.9 s. CI cost (setup-uv, `uv sync`, the cold
  base venv `static delta` syncs): **unevidenced**.
- The `npm ci` added to the backend job: ~10–30 s with the restored npm cache (**unevidenced**).
- `make land-suite`: 559 s locally (1843 passed, 4 skipped), evidenced at the base tip; CI ran
  `scripts/tests` in ~214 s at 1253 tests (nightly comment), so the runner cost is a guess.
