# STATE — lane land-q64 (landing lane/ci-green-workflow onto land/final5)

Base = `origin/land/final5` @ `772f1ea12`; lane reviewed at `5cebf31aa`; worktree `/tmp/wt-lq64`;
branch `lane/land-q64`; worklog `evidence/worklogs/lanes/land-q64.md`; review verdict
`harness-local/agent-workflow/reviews/ci-green-workflow.json` (0 blockers, 4 one-off followups).

## Rebase

- `git rebase --onto 772f1ea12 90565a148 5cebf31aa`: 5 lane commits -> 3 kept (`6741ee1d7` code +
  tests + docs; `a6d8e13cc` worklog/STATE; `590458f9f` STATE), 2 derived-only dropped empty after
  resolving `docs/projection-layer-design.md`, `evidence/projection/census.json` and
  `scripts/tip_stamps.json` to base (`STATE.md` took the lane's version).
- Derived drift fixed at the rebased tip (`b6e14f230`):
  - `scripts/size_budgets.json` filtered `--write` on the 3 changed python paths (247 sub-50 rows
    kept): `harness/tests/test_verify_jobs.py` 151, `scripts/tests/test_verify_stages.py` 175,
    `scripts/verify_stages.py` 147.
  - `scripts/tests/test_check_sizes_write_tree.py` pins (file kept at 49 lines):
    `PINNED_ROWS_50` `f5a7ab004a94` -> `31595f8dcaa3`, `PINNED_WRITTEN_50` `4931a9e83809` ->
    `56908b70c16f`.
  - `evidence/projection/census.json` + `docs/projection-layer-design.md` §3 (`verify_stages.py`
    142 -> 147) and §6 (see the final rows in the doc); `docs/concepts.md` checked, no drift.
  - `scripts/tip_stamps.json`: sabotage re-read at `b6e14f230` then at `57eda5849` (47/47 BITE,
    109.2 s); parameter-proofs re-read at `b6e14f230` (17/17, 73.1 s); scenarios and parity kept.

## Fixed forward (`57eda5849`)

- `scripts/explain_setup_prerequisites.py::ALLOWED_BLOCKING`: added
  `("verify", "backend", "Install ripgrep")` and `("verify", "land-suite", "Install ripgrep")` —
  both are blocking SETUP steps (`scripts/tests/test_explain_setup_steps.py`).
- `.github/workflows/verify.yml`: reworded the new workflow-level `MAKEFLAGS` comment so it no
  longer contains a `make` + target sequence (`make_calls_in` in
  `scripts/tests/test_explain_provenance.py` reads YAML comments; `make help` made the manual
  target `help` look CI-invoked; `sub-make` also matches `\bmake\b`).

## Checks at the final tree

- Owning tests at the rebased tip: 166 passed, 1 skipped (`test_view` clean-baseline skip while the
  suite receipt was stale); after the fix: `test_explain_provenance.py`,
  `test_explain_setup_steps.py`, `test_verify_jobs.py`, `test_verification_workflow.py`,
  `test_ci_names_the_size_gate.py`, `test_nightly_jobs.py`, `test_tool_inventory.py` — 60 passed.
- `make land-suite` (green run, receipt committed alone): 1868 passed, 4 skipped, 0 failed, 337.0 s,
  auto workers; receipt digest `1575bf641cbd` (full sha in `evidence/suite_green.json`).
- `make land-check BASE=772f1ea12 LANE=ci-green-workflow`: 6 of 6 green — review OK; owner-tests
  7 of 825 files, 90.7 s; parity trio 76 passed; sizes 5 changed, 0 over budget / 0 over ceiling;
  static delta PASS (0 introduced); pins match; tip-audit 70/70.
- `make tip-audit ARGS=--require-tip`: 70/70, 0 red, 0 of 4 wall(s) STALE, tree clean.
- `uv run lint-imports`: Contracts: 13 kept, 0 broken.
- `uvx zizmor@1.30.1 .github/workflows`: No findings (1 ignored, 31 suppressed).
- seam gate `--fail-on-seam --base 772f1ea12`: no seam touches.
- `static_delta --base 772f1ea12`: PASS (0 introduced, 0 pre-existing); `check_sizes --changed
  772f1ea12`: 5 changed files, 0 over budget, 0 over ceiling.
- Review verdict file: `scripts/review_verdict.py --check` was refused (`followup 0 needs exactly
  one of class or one-off`); added one `one-off` marker per followup from the review's own record
  (no finding, owner, reversal or verdict changed) -> exit 0.

## Next command

Merge `--no-ff` into `land/final5`, push `HEAD:refs/heads/land/final5`, confirm `git ls-remote`
equals the merge sha, re-run `--require-tip` + owning tests at the post-merge sha, then remove
`/tmp/wt-lq64` and the `lane/land-q64` branch.
