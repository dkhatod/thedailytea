# STATE — lane floor-land-check-sizes-base (q67: sizes stage `--base` floor at HEAD == BASE)

Base = `origin/land/final5` @ `4be8047f5`; branch `lane/floor-land-check-sizes-base`; worktree
`/tmp/wt-fcsb`; worklog `evidence/worklogs/lanes/floor-land-check-sizes-base.md`.
Final code commit: `9eee92a23`; tip after this file: see `git log -1`.

## Done

- `scripts/land_check.py`: sizes stage argv is
  `(python, "scripts/check_sizes.py", "--changed", base, "--base", base)` — same pair as
  `verdict_sources.SIZES_COMMAND`. Docstring updated.
- Same missing `--base` fixed in the other callers: `scripts/land_gate.py` (`GATES`),
  `scripts/quick.py` (`stage_sizes`), `scripts/ops_queue.py` (`branch_gates`), `Makefile`
  (`check-sizes-changed` via `$(if $(BASE),--base $(BASE))` keeping the no-BASE refusal;
  `verify-static-changed` `--changed "$$base" --base "$$base"`).
- Red-first tests in new `scripts/tests/test_land_check_sizes.py` (5 tests): exact argv against
  `verdict_sources.SIZES_COMMAND`, real HEAD==BASE vacuous green through `run_checks`, non-empty
  diff breach red, other callers' argv, Makefile pairing. `test_land_check.py` stays 550 lines.
- Pins re-derived on clean trees: census land_check 589, reachable live 305 / manual 8 (land_gate
  manual row deleted), blind pins 17 (`BLIND_PINNED` 17, sabotage anchor follows), §3/§6 re-quoted
  (tip-audit consumers 85/26/4/13/42, sum 298), walls refreshed (sabotage 47/47 green at
  `b30fe3b9b`; parameter-proofs 17/17, scenarios 49, parity 76 passed).
- Doc: `docs/testing-visibility.md` sizes paragraph names the floor's `--changed … --base …` pair.

## Verified at final commit

- `make verify-changed BASE=4be8047f5` -> green, 346 passed / 0 failed / 1 skipped, 148.1 s.
- `check_sizes --changed 4be8047f5 --base 4be8047f5` -> exit 0 (6 files checked, 0 over).
- `static_delta --base 4be8047f5` -> PASS, 0 introduced / 0 pre-existing.
- seam gate `harness.py check --fail-on-seam --base 4be8047f5` -> 0 seam touches.
- `rederive.py` -> every pin matches this tree, 0 of 4 walls stale.
- `make tip-audit ARGS=--require-tip` -> 69/70 pass, 1 red: suite receipt stale (lander runs
  `make land-suite`, forbidden in a lane).
- `make log-lint` -> my log passes; 34 tracked historical logs red on base (pre-existing).

## Next command

Lander: run `make land-suite` on the clean tree, commit `evidence/suite_green.json` alone, then
`make land-check BASE=4be8047f5 LANE=...`, merge `--no-ff`, push.

## Open question

None. `check_sizes.py`'s own refusal with no `--base`, no claim and no diff is kept: its docstring
item 6 and `lane_base` say the floor and base are one ref, so the caller names the base.
