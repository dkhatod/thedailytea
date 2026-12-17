# Lane land-q57 — state

Landed `lane/test-window-receipts` @ `1e8175ecd` (10 commits off `b88af8a04`) rebased onto
`origin/land/final5` = `0aab0be8e` (floor tip). Worktree `/tmp/wt-lq57`; branch `lane/land-q57`;
worklog `evidence/worklogs/lanes/land-q57.md`. Rebase → merge `--no-ff`, push
`HEAD:refs/heads/land/final5`.

Every conflict was a derived file re-derived at the rebased tip: `STATE.md` (this landing's state),
`docs/concepts.md` (regenerated at the replayed tree, 1164 shared of 2603), `evidence/projection/census.json`
(95 in universe), `scripts/reachable_pins.json` (live 299 / manual 9 / one-shot 1 / orphan 2),
`scripts/tip_stamps.json` (all four walls re-read green at the rebased tip: sabotage 43/43 BITE exit 0,
parameter-proofs 17/17, scenarios 49 cases, parity 76 passed).

Merge-only reds fixed forward: (1) the first `make land-suite` red on
`test_check_sizes_write_tree.py` — recorded budgets for `reports_sql/_shared.py` (123 -> 87) and
`core.py` (572 -> 236) re-recorded, `PINNED_WRITTEN_50` re-pinned for the five new >=50 files;
(2) `scripts/tests/test_verify_changed_selection.py` carried a bare `# type: ignore[arg-type]`;
the base's parity rule classifies it. Replaced with a typed keyword fixture (`003e8d7d2`), parity
76 passed. `docs/projection-layer-design.md` §3 line count
(`scripts/verify_changed.py` 335 → 382) and §6 wall-input sizes/matrix (scenarios 125 → 127;
`scripts/lanes.py` now in parameter-proofs + scenarios) followed the census; `test_projection_census.py`
10 passed.

Owning tests at the rebased tip: `verify_changed.py --base 0aab0be8e` selected 27 of 821 test
files, 484 passed / 0 failed / 0 skipped, exit 0.

Checks at the rebased tree: `sizes` — check_sizes --changed 0aab0be8e: 15 changed files, 0 over
budget, 0 over ceiling; `static_delta --base 0aab0be8e`: PASS (0 new, 0 pre-existing); ruff check
and ruff format --check: 0; pyrefly: 0 errors; parity trio: 76 passed; `lint-imports`: 1 pre-existing
break (`app.curated.flow.page_air -> app.curated.styles`, l.72) reported, not fixed; owning tests
484 passed.

Next: `make land-suite` (once, the receipt committed alone), then `make land-check BASE=0aab0be8e`
and `make tip-audit ARGS=--require-tip`, then merge `--no-ff` and push.
