# STATE — lane/landing-floor (pass 2)
**Base:** `b2830ef7c47f438993454a0bbedce635bbea4e65` (`origin/land/final5`, moved past
`680047901` while this lane was open; the rebase is onto the current origin tip).
**HEAD:** see `git log -1`. **Unpushed.**
**Next command:**
    make walls-refresh
    make land-suite
    make tip-audit ARGS=--require-tip
**What changed (pass 2).**
- `scripts/land_check.py::suite_green` now reds unless the tree is clean (`dirty(root) is False`)
  **and** the receipt's own counts are green (`failed == 0 and passed > 0`). Three mechanisms:
  the digest catches a clean tree whose committed content moved; `dirty` catches an unstaged or
  untracked edit the index digest cannot see; the counts catch a hand-edited or empty receipt.
- `scripts/tests/test_land_check.py`: red/green test for the dirty tree, `failed: 1`, `passed: 0`
  and a committed content move; plus a fake-runner test that `run_checks` calls the six verbs in
  order and aggregates the exit (1 red -> exit 1, all green -> exit 0).
- Rebased onto current `origin/land/final5`; generated pins re-derived at the rebased tip
  (census 95 modules / 87 orphans / 64 checks, EXPECTED 173, reachable live 295, report, stamps).
- **Proof line corrected.** Pass 1's "`--base HEAD~1` 6 of 6 green" is false as written:
  `run_checks` refuses `HEAD~1` as a non-sha (exit 2 NOT MEASURED) by design. The green proof
  names a resolved sha: `make land-check BASE=b2830ef7c47f438993454a0bbedce635bbea4e65`
  (this lane's resolved base), never the literal `HEAD~1`.
**Open question:** none; the receipt is re-run at the rebased tip on a clean tree.
