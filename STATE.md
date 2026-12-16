# STATE — lane base-reds-2

**Base:** `origin/land/final5` = `8c4d8e04f`. **Worktree:** `/tmp/wt-br2` · **Branch:** `lane/base-reds-2`.

**Next command:** fix red 2 by `uv run python scripts/check_sizes.py --write` (owner tool, never hand
edit), then re-run `make verify-changed BASE=8c4d8e04f`, `check_sizes --changed`, `rederive.py` at the
final commit, `make tip-audit ARGS=--require-tip`, worklog, report.

## What exists

- Red 1 (imports): `curated flow pours with the typesetter only` broken by `app.curated.flow.page_air ->
  app.curated.styles` (the lazy `load_style()` default added by `lane/empty-owner`, `a5d7db4ba`).
  Fixed in code: `law_share(style: Style)` requires the validated contract; `flow` no longer imports the
  style loader (ADR-0088 §8). Test helper `tests/page_air.py` owns the stock-style default like
  `frame_of`. `lint-imports`: 12 kept / 1 broken -> 13 kept / 0 broken.
- Red 2 (stale budgets for prune-2's deleted tests): pending.

## Open questions

- LAW-QUEUE §82 (`law_check` red) is `lane/law-log-reds`'s; leave it.
