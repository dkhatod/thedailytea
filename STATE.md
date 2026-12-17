# STATE — lane land-q63 (landing `lane/curated-prune-templates`)

**Lane:** landing `lane/curated-prune-templates` @ `528fb141b` onto `origin/land/final5` = `90565a148`.
**Worktree:** `/tmp/wt-lq63` · **Branch:** `lane/land-q63` · **Worklog:** `evidence/worklogs/lanes/land-q63.md`.

**Where this stands.** Rebased `--onto 90565a148 8c4d8e04f`: 4 commits kept, 3 derived-only commits
(census x2, scenarios stamps) resolved to base and dropped empty. Derived drift fixed at the tip:
`scripts/size_budgets.json` row for `backend/app/curated/flow/arrange.py` 338 -> 335 (filtered
write), `PINNED_WRITTEN_50` re-pinned in `scripts/tests/test_check_sizes_write_tree.py` for the new
`backend/tests/test_curated_walk_templates.py` (the comment block was compacted to keep that file
under the 50-line threshold so it does not index itself), `evidence/projection/census.json`
re-derived (tip-audit consumers 77|26|4|12|35), `docs/projection-layer-design.md` section 6 row and
sum re-quoted, `docs/concepts.md` re-derived, walls re-read: sabotage 47/47 BITE exit 0, 157.7 s at
`3fd081488`; parameter-proofs 17/17, scenarios 49, parity 76. The one baseline red
(`doc-citation-symbol` on this lane's earlier STATE, a basename-only citation) was fixed forward.

**Next command:** merge `--no-ff` into `land/final5`, push `HEAD:refs/heads/land/final5`, verify
`git ls-remote`, re-run `make tip-audit ARGS=--require-tip` and the owning tests at the pushed sha,
then `make verify-docs BASE=origin/main`.

**Open question.** `make land-check` owner-tests selects 262 test files (2 521 tests) because the
change is core curated flow; that selection exceeds the step's 900 s cap on this shared box — read
the worklog section "Owner-tests gate cost" for the measured numbers and the env knobs tried.
