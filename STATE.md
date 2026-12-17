# STATE — lane land-q63 (landing `lane/curated-prune-templates`)

Landing `lane/curated-prune-templates` @ `528fb141b` onto `origin/land/final5` = `90565a148`.
Worktree `/tmp/wt-lq63`; branch `lane/land-q63`; worklog `evidence/worklogs/lanes/land-q63.md`.

## Status (step 1 done)

- Rebase `--onto 90565a148 8c4d8e04f`: 4 commits kept (wip STATE, perf code, docs, lane final docs);
  3 derived-only commits (census x2, scenarios stamps) dropped empty after resolving conflicts to
  base: STATE.md (took lane's), evidence/projection/census.json (ours), scripts/tip_stamps.json (ours).
- **Next command:** derive drift at the rebased tip: `uv run pytest scripts/tests/test_check_sizes_write_tree.py`
  (PINNED_WRITTEN_50), `scripts/rederive.py`, `pytest scripts/tests/test_view.py scripts/tests/test_projection_census.py`.

## Open questions

- PINNED_WRITTEN_50 at base d4bef777e9; lane adds `backend/tests/test_curated_walk_templates.py`
  (83 lines) + ADR file — re-pin if the written >=50 set moved.
- `RECORDED_BASELINES["tip-audit checks"]` = 70 at base (census.py:387) — read the tip's value.
