# STATE — lane base-reds-2

**Base:** `origin/land/final5` = `8c4d8e04f`. **Worktree:** `/tmp/wt-br2` · **Branch:** `lane/base-reds-2`.

**Next command:** run the lane checks (`verify-changed BASE=8c4d8e04f`, `check_sizes --changed`,
static delta, `rederive.py`, `tip-audit --require-tip`), write the worklog, report.

## What exists

- Red 1 (imports): `curated flow pours with the typesetter only` broken by `app.curated.flow.page_air ->
  app.curated.styles` (the lazy `load_style()` default added by `lane/empty-owner`, `a5d7db4ba`).
  Fixed in code (`62fc08369`): `law_share(style: Style)` requires the validated contract; `flow` no
  longer imports the style loader (ADR-0088 §8). Test helper `tests/page_air.py` owns the stock-style
  default like `frame_of`. `lint-imports`: 12 kept / 1 broken -> 13 kept / 0 broken.
- Red 2 (stale budgets for prune-2's deleted tests): fixed with the owner tool
  `check_sizes.py --write backend/tests/test_layout_look_width.py backend/tests/test_picture_facts_10.py`
  (337->332, 159->131; scoped: whole-tree --write strips 247 stale <50 rows, an unrelated 568-line diff,
  per `evidence/worklogs/lanes/followups-1.md`) and `PINNED_WRITTEN_50` re-derived from the test's own
  written-set hash, 905bd073 -> 81d23bb7. `test_check_sizes_write_tree.py`: 1 failed -> 1 passed.

## Open questions

- LAW-QUEUE §82 (`law_check` red) is `lane/law-log-reds`'s; leave it.
- Base reds not mine: `make quick BASE=8c4d8e04f` -> shape: page-currency (4 stale docs), ledger;
  sizes: "name a base" (quick passes --base? see report).
