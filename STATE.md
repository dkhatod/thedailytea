# STATE — lane land-q63 (landing `lane/curated-prune-templates`)

**Lane:** landing `lane/curated-prune-templates` @ `528fb141b` onto `origin/land/final5` = `90565a148`.
**Worktree:** `/tmp/wt-lq63` · **Branch:** `lane/land-q63` · **Worklog:** `evidence/worklogs/lanes/land-q63.md`.

**Where this stands:** rebased (4 commits kept, 3 derived-only dropped empty); derived drift fixed
(`scripts/size_budgets.json` row for `backend/app/curated/flow/arrange.py` 338 -> 335,
`PINNED_WRITTEN_50` re-pinned in `scripts/tests/test_check_sizes_write_tree.py` for the new
`backend/tests/test_curated_walk_templates.py`, `evidence/projection/census.json` re-derived at the
rebased tip, `docs/projection-layer-design.md` section 6 tip-audit consumer row re-quoted).

**Next command:** `uv run python scripts/rederive.py` after committing the worklog (census moves
with the worklog), then `make concepts ARGS=--write` if the staleness test names it, then
`make walls-refresh`, then `make land-suite` once (receipt alone), `make land-check
BASE=90565a148 LANE=curated-prune-templates`, `make tip-audit ARGS=--require-tip`, merge `--no-ff`
into `origin/land/final5`, push, re-run tip-audit + owning tests at the pushed sha.

**Last thing that worked:** `scripts/rederive.py` refreshed the stale walls at `49a7aaec3`; the one
baseline red was `doc-citation-symbol` on the lane's earlier `STATE.md` (a basename-only code
citation with a line number), fixed by rewriting this file to name full paths or symbols.
