# STATE — lane ci-green-workflow (verify.yml: runner env, floor order, PR checkout, make banner)

Base = `origin/land/final5` @ `90565a148`. Worktree `/tmp/wt-cgw`; branch
`lane/ci-green-workflow`; worklog `evidence/worklogs/lanes/ci-green-workflow.md`.

## Done (code commit)

- GNU Make 4.3 directory banner: workflow-level `MAKEFLAGS: --no-print-directory` in `verify.yml`
  env (one owner, covers `make land-check`, `make land-suite` and every child they start), plus
  `scripts/verify_stages.py::stage_env` sets the same flag after its jobserver scrub so the
  floor's `make verify-fast` fallback keeps it. Makefile untouched (its edit staled 4 wall
  certificates: sabotage, parameter-proofs, scenarios, parity — measured in tip-audit). Reproduced
  red on GNU 4.3 (built at `/tmp/make-4.3/make`): `MAKELEVEL=1` + no MAKEFLAGS → 5 failed / 35
  passed (`test_first_minute`, 4 `test_ops_verdicts`); with `MAKEFLAGS=--no-print-directory` →
  40 passed.
- ripgrep: `Install ripgrep` step in `backend` (above the floor) and `land-suite` (above
  `make land-suite`) — the two jobs that run `scripts/tests`; one apt line each.
- `npm ci` step moved above the `Landing floor` step in `backend`.
- PR checkout: `backend` checkout `ref: ${{ github.event.pull_request.head.sha || github.sha }}`
  (choice (i): head, receipt stays valid; `land-suite` re-earns the receipt on the merge candidate).
- New `harness/tests/test_verify_jobs.py` (4 tests) + 2 rewritten `stage_env` tests in
  `scripts/tests/test_verify_stages.py`, red before the code and green after.
- `docs/testing-and-deployment.md` updated in the same commit (`verified: 2026-12-17`).
- `scripts/rederive.py` after the worklog commit updated `evidence/projection/census.json` and its
  quoted rows in `docs/projection-layer-design.md` (§3 verify_stages 142→147, §6 explain
  85/41/12/20/12, selftest 86/31/7/23/25, tip-audit 77/26/4/13/34, sum 292);
  `scripts/tests/test_projection_census.py` 10 passed.

## Checks run

- Owning tests: `harness/tests/test_verification_workflow.py test_ci_names_the_size_gate.py
  test_nightly_jobs.py test_verify_jobs.py test_primitive_duplication.py`,
  `scripts/tests/test_verify_stages.py test_static_argv_parity.py test_tool_inventory.py` and
  `harness/tests/test_ops_verdicts.py` → all green (120 passed in the combined run; duplication
  6 passed; spawn counter back to 112 via `harness.core.proc.run`).
- Inventory/explain/kit tests: `test_brief_check.py`, `test_explain.py`, `test_explain_targets.py`,
  `test_toolbelt_card.py`, `test_verdict_base.py` → green.
- `static_delta --base 90565a148`: PASS (0 introduced, 0 pre-existing).
- `check_sizes --changed 90565a148`: 3 changed files, 0 over budget, 0 over ceiling.
- seam gate `--fail-on-seam --base 90565a148`: no seam touches detected.
- `make reds` timed out at 120 s — not measured, no red attributed.

## Final state (checks at this commit)

- `make verify-changed BASE=90565a148`: green (final run below).
- `static_delta --base 90565a148`: PASS (0 introduced, 0 pre-existing).
- `check_sizes --changed 90565a148`: 3 changed python file(s), 0 over budget, 0 over ceiling.
- seam gate `harness.py check --fail-on-seam --base 90565a148`: no seam touches.
- `make tip-audit ARGS=--require-tip`: **69/70, 1 red** — only `suite green at this tree` stale
  (the lander's: this branch does not run `make land-suite`); 0 of 4 walls stale
  (`sabotage` re-read at `8801c86ff`, 47/47 BITE, 154.8 s).
- `uvx zizmor@1.30.1 .github/workflows`: no findings (offline mode; 1 ignored, 31 suppressed).
- GNU Make 4.3 red→green: 5 failed/35 passed → 40 passed (see worklog §2).

## Next command

None: lane ready to land. No merge, no push (per brief).
