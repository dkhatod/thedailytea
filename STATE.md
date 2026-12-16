# STATE — lane land-q54

**Landed:** `lane/view-claims` @ `6793893f7` (live rebase of 6 commits; 2 empty dropped) onto
**`origin/land/final5` = `b88af8a04`** (brief named `3fa1113ef`; moved by land queues 51/52/53).
**Worktree:** `/tmp/wt-lq54` · **Branch:** `lane/land-q54` (tracks `origin/land/final5`).

**Next command:** `git merge --no-ff`, push `HEAD:refs/heads/land/final5`, then
`git ls-remote origin land/final5` must equal the merge sha, and re-run
`make tip-audit ARGS=--require-tip` + the owning tests at that sha.

## What exists

- `lane/view-claims` rebased onto `b88af8a04` (4 lane commits + 2 landing re-derive commits):
  the `claims` view in `scripts/view.py` (`--full` == `harness/bin/claims.py`, 504 B, exit parity
  0/2 in brief/full/json/map), `test_view_claims.py`, `test_view.py`, Makefile `view` target,
  census/doc §3/§4/§6 + stamps.
- Conflicts resolved by re-deriving: census `tip-audit` consumers 55/24/3/10/18, sum 263,
  `orphan_lines 38587` (landing worklog adds one record → re-derived 56/24/3/10/19, sum 264);
  §3 `evidence.py` IR `receipts`; §2/§6/§7 tip-audit 65 checks.
- Walls re-read at `3ef2a243b` (all four stale: Makefile moved): sabotage 43/43 exit 0,
  parameter-proofs 17/17, scenarios 49, parity 76 — no red reading signed.
- Brief premise not reproduced: doc §4 `claims` row stays **Folded 2** because
  `evidence/projection/census.py::VIEW_GROUPS` sets `folded = len(modules)` and the census test pins it; the Reads
  cell, test docstring and census IR are the fixed over-claims. Not redesigned in a landing.

## Verified at the pre-merge tip (`79ba5f024`)

- owning tests 62 passed · cmp identical 504 B · temp-root corrupt probe 2/2/2/2/2
- parity trio 76 · `check_sizes --changed b88af8a04` 0 over budget · ruff 0 · format 0 (2 371) ·
  pyrefly 0 · reachable `--check` pinned · `report.py --check` green · `rederive.py` all pins match
- walls: `make sabotage` 43/43 exit 0 · `make tip-audit ARGS=--require-tip` 65/65 ·
  0 red · 0 of 4 STALE · exit 0
