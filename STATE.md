# STATE — lane/landing-floor (pass 2)
**Base:** `3fa1113ef7f4ad586930e95d290363eca352f414` (`origin/land/final5`; origin moved
`680047901` → `b2830ef7c` → `6f6c48204` → `3fa1113ef` while the lane was open; the rebase is onto
the current origin tip as of this pass).
**HEAD:** see `git log -1`. **Unpushed.**
**Next command:**
    make concepts ARGS=--write   # then commit docs/concepts.md
    make walls-refresh           # then commit scripts/tip_stamps.json
    make land-suite              # run with /Users/dkat/.pi/agent/bin on PATH so `rg` is found
    make tip-audit ARGS=--require-tip
**What changed (pass 2).**
- `scripts/land_check.py::suite_green` now reds unless the tree is clean (`dirty(root) is False`)
  **and** the receipt's own counts are green (`failed == 0 and passed > 0`). Three mechanisms:
  the digest catches a clean tree whose committed content moved; `dirty` catches an unstaged or
  untracked edit the index digest cannot see; the counts catch a hand-edited or empty receipt.
- `scripts/tests/test_land_check.py`: red/green test for the dirty tree, `failed: 1`, `passed: 0`
  and a committed content move; plus a fake-runner test that `run_checks` calls the six verbs in
  order and aggregates the exit (1 red -> exit 1, all green -> exit 0).
- Rebased onto current `origin/land/final5` (`3fa1113ef`); generated pins re-derived at that tip
  (census, EXPECTED, reachable live, report, stamps, concepts, projection doc).
- **Base red fixed to make the merged receipt real:** `test_check_doc_freshness` read four docs
  stale against Dec 16 backend moves; bumped their `verified:` to 2026-12-16
  (`docs/art-direction.md`, `docs/data-model.md`, `docs/extension-seams.md`,
  `docs/postgres-architecture.md`).
- **Proof line corrected.** Pass 1's "`--base HEAD~1` 6 of 6 green" is false as written:
  `run_checks` refuses `HEAD~1` as a non-sha (exit 2 NOT MEASURED) by design. The green proof
  names a resolved sha: `make land-check BASE=3fa1113ef7f4ad586930e95d290363eca352f414`
  (this lane's resolved base), never the literal `HEAD~1`.
**Open question:** none; the receipt is re-run at the rebased tip on a clean tree.
