# STATE — lane curated-prune-levers-2

**Lane:** `lane/curated-prune-levers-2` · **Worktree:** `/tmp/wt-cpl2` · **Branch:** `lane/curated-prune-levers-2`.
**Stack:** `origin/land/final5` `c7178e1f5` + `lane/curated-prune-templates` `528fb141b` merged `--no-ff`
(not in `final5`; three derived conflicts resolved to HEAD). **Check base:** `3b2992c3e` (the merge).

**Done (committed):**
- `perf(curated)`: `search.crowns` reuses `composed.scale_step` (no `best_at` recompose); the walk
  composes each printed desk's default `score.desk_options` map only and `flow/arrangement_offer.py`
  keeps the declared offers; both declined offers and the crown walk still count in the allowance
  denominator (budget 5/frame, trials 10/issue unchanged).
- ADR-0088 amendment 39 (tracked draft), `docs/decisions.md` Provisional entry, `docs/composition-engine.md`
  numbers, `adr_index --write`.
- Tests: `backend/tests/test_curated_walk_reuse.py` (2), `test_curated_walk_templates.py` allowance
  formula updated for the declined term.
- Study data: `harness-local/.../data/curated-prune-2026-12-16/levers2.json` + `levers2.md`.
- Worklog: `evidence/worklogs/lanes/curated-prune-levers-2.md`.

**Checks at the tip:** `verify-static-changed BASE=3b2992c3e` green (5 files); `static_delta --base
3b2992c3e` PASS; `check_sizes --changed` 0 over (arrange.py 337/338, search.py 359/369, new
arrangement_offer.py 38); `rederive` ran (census 95, report unchanged, scenarios re-read green);
`tip-audit --require-tip` **65/66**: the one red is the lander's `suite green at this tree` receipt
(read at e058b0691 = `origin/land/final5`; reproduced at base 3b2992c3e: 65/67). `make verify-changed`:
static green, its `make tests` stage (254 files) was killed at the 600 s timebox (exit 124) and, re-run
with `TIMEOUT=2300`, killed again at the **4000 MB guessed memory cap** (exit 137, 0 failing, 17 % in
at 1168 s, peak 4102 MB) — a wide gate for the owner. Neighbour tests run directly: 58 passed,
8 skipped (12 s) for `compose_plans/book/compose_db/cache_isolation/compose_page`, plus 37 passed +
1 xfailed and 4 passed for the other six files named in the worklog.
**Next command:** land after `lane/curated-prune-templates`; the lander runs `make land-suite`.

**Open question:** the `+0.5`/`+1.0` scale steps (1 010 ms/issue) wait on the budget-as-input design;
pruning the ladder drops `composed_calls` 55 -> 33/frame (bound 5 -> 3, trials 10 -> 6).

**Last thing that worked:** paired probe before -> after (cloned DB, back-to-back): compose p50
12.61 -> 10.49 s (-2.12 s, -16.8 %), composes 72 -> 57/issue; page identity: `edition_items` identical
5/5 (56 rows), 29 `edition_id`-derived plan leaves/edition, the only non-derived diff is
`layout.arrangement.chosen` `params.tried` (7 -> 6 entries), `candidate_budget` identical.
