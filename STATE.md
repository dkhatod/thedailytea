# Lane land-q56 — state

Landed `lane/nightly-coverage-red` @ `4822fa348` (19 nightly backend reds fixed, 5 files) rebased
onto `origin/land/final5` = `9b6d5adb5` (floor tip). Rebase → merge `--no-ff`, push
`HEAD:refs/heads/land/final5`. Worktree `/tmp/wt-lq56b`; branch `land-q56b-work`; report
`evidence/worklogs/lanes/land-q56.md`.

Every conflict was a derived file re-derived at the rebased tip: `STATE.md` (this landing's state
replaces the lane's), `scripts/tip_stamps.json` (scenarios re-read green at the rebased tip; the
other three walls' inputs did not move), `evidence/projection/census.json` + `docs/projection-layer-design.md`
(census re-derived: `check_dead_names.py` 528 L, `tip-audit` consumers 60·25·3·11·21, sum 268,
`orphan_lines` 38935).

Next command: `make tip-audit ARGS=--require-tip` (expect green with the suite receipt at this
tree), or `make land-check BASE=9b6d5adb5`.
