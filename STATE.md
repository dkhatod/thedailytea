# STATE — lane land-q61 (landing `lane/ci-calls-floor-pass2`)

Landing `lane/ci-calls-floor-pass2` @ `102cb490fa` onto `origin/land/final5` = `c0ca5ef29`.
Worktree `/tmp/wt-lq61`; branch `lane/land-q61`; worklog `evidence/worklogs/lanes/land-q61.md`.

## Replay (done)

Rebased 21 non-merge lane commits from merge-base `0aab0be8e` onto `c0ca5ef29`; 9 applied, 12
derived-only commits (4 suite receipts, 4 wall reads, 2 census pins, 1 report page, 1 projection /
size pin) dropped empty because their conflicts were resolved to the base and re-derived once at
the rebased tip. Conflicts resolved by re-derivation: `evidence/projection/census.json`,
`scripts/reachable_pins.json`, `scripts/tip_stamps.json`, `evidence/suite_green.json`,
`harness/report/report.{md,html}`, `docs/projection-layer-design.md`, and the code/doc overlaps
merged by hand (`Makefile` comment, `scripts/land_check.py` docstring, `docs/harness/HOWTO-tooling.md`
floor paragraph, `scripts/tests/test_check_sizes_write_tree.py` comment).

Derived at the tip (`8137bb15e`): census 95 universe, explain catalogue 48 gates / map 19 849 B,
EXPECTED 170 -> 171 (new `scripts/explain_shape_ci.py`), reachable live 302 -> 303, projection doc
§2/§3/§6/§7 re-quoted (land_check 507 lines, consumers 84/82/73/44 = 283 mentions, 12 tip-audit test
files 227 lines), `PINNED_WRITTEN_50` -> `d4bef777e9…` (harness/tests/test_ci_names_the_size_gate.py
now >= 50 written), report page re-derived, walls re-read at `b9e3d651f` (sabotage 47/47 BITE exit 0,
parameter-proofs 17/17, scenarios 49, parity 76). `RECORDED_BASELINES["tip-audit checks"]` stays 70
(measured 70/70 with all four walls fresh; base already carried 70) and `tip-audit` stays 413 B.

## Last thing that worked

`uv run python scripts/rederive.py` at `8137bb15e`: every pin matches this tree; walls 0 of 4 to
re-read; tip-audit 69/70 with the only red the stale suite receipt (expected before `make land-suite`).
Owning tests (19 files, xdist 2 workers): 328 passed, 1 skipped in 85 s. `make land-check BASE=c0ca5ef29
LANE=ci-calls-floor-pass2`: review + owner-tests (40 files selected, 249.4 s) + parity trio 76 (9.7 s)
+ sizes (17 changed, 0 over budget) + static delta (0 introduced) green; pins was red only because the
report page had not yet been committed, fixed forward in `8137bb15e`.

## Next command

`make land-suite` on the clean tree, commit `evidence/suite_green.json` alone, `make land-check
BASE=c0ca5ef29 LANE=ci-calls-floor-pass2` (6/6), `make tip-audit ARGS=--require-tip` (70/70), merge
`--no-ff` into `land/final5`, push `HEAD:refs/heads/land/final5`, `git ls-remote` == merge sha, re-run
`--require-tip` + owning tests at the post-merge sha.
