# STATE — lane floor-land-check-sizes-base-pass2 (closes the 2 unpaired size-gate callers)

Base = `origin/land/final5` @ `34d5c55b4`; branch `lane/floor-land-check-sizes-base-pass2`;
worktree `/tmp/wt-fcsb2`; stacked on `lane/floor-land-check-sizes-base` @ `3f7571191` (merge
commit `d6d6ae04f`, conflicts resolved to base for derived pins/STATE/report doc).
Worklog `evidence/worklogs/lanes/floor-land-check-sizes-base-pass2.md`.

## Done

- One owner: `verdict_sources.sizes_argv(base, script=...)` returns
  `(script, "--changed", base, "--base", base)` and `SIZES_COMMAND` derives from it. All callers
  switched: land_check, land_gate, quick, ops_queue, verdict, verdict_sources, static_delta,
  sabotage_catalogue, verify_commit, land_train (Makefile's two spellings stay pinned by test).
- `verify_commit._check_sizes` and `land_train.default_per_branch` pass the pair; `executed` moved
  to `verdict_answer` (re-exported) to keep budgets; `default_suite` wrapper dropped.
- Red-first tests: `scripts/tests/test_land_check_sizes.py` (helper argv, land_train argv, real
  HEAD==BASE verify_commit proof row, AST+Makefile caller sweep, synthetic unpaired); the
  `test_verify_commit.py` vacuous test pins the Fake's `check_sizes.py` argv.
- Derived at the merged tip: census 96/88, reachable live 306 / manual 8 (land_gate healed), §3/§6
  and wall matrix re-quoted, report page, `PINNED_WRITTEN_50` c3ef569e..., lowered budgets recorded
  (land_train 681, verdict 517, verdict_sources 534), four walls signed green, then sabotage and
  parameter-proofs re-read at `5d5052557` after the worklog moved the census; stamps at
  `84b038679`/`5d5052557`, all four fresh at the tip.

## Verified

`rederive.py` clean at the tip; `make verify-changed BASE=34d5c55b4` green after the pyrefly
`ast.expr` fix; `static_delta --base 34d5c55b4` PASS; `check_sizes --changed 34d5c55b4 --base
34d5c55b4` 0 over; seam gate 0 touches; `tip-audit --require-tip` 69/70 (suite receipt red is the
lander's, 0 of 4 walls STALE); `log-lint` own log passes (36 historical red on base).

## Next command

Lander: run `make land-suite` on the clean tree, commit `evidence/suite_green.json` alone, then
`make land-check BASE=34d5c55b4 LANE=...`, merge, push.

## Open question

None. `check_sizes.py`'s refusal with no `--base`, no claim and no diff is kept by contract.
