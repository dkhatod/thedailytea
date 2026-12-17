# ADR-0088 amendment 39: the walk reuses the crown's composed step and declines tie arrangements

- **Status:** tracked draft, proposed to the owner; **not merged**. Gated tier
  (`harness/harness.toml` doc trigger `backend/app/curated/`): the owner merges it with the code.
- **Date:** 2026-12-16
- **Amends:** ADR-0088 (`docs/adr/0088-the-curated-engine.md`), amendment 16 §1 and §12 (the
  one-judge walk and its counted-composition budget), and amendment 38 (the template offer's
  denominator).
- **Related:** `harness-local/agent-workflow/records/studies/curated-prune-2026-12-16.md` and
  `.../data/curated-prune-2026-12-16/levers2.json` (the post-templates re-measurement, the paired
  before/after run and the findings diff); `docs/decisions.md` (14 December 2026: "a budget is an
  input, never a percentage of work performed"); `backend/app/curated/flow/arrange.py`,
  `flow/arrangement_offer.py`, `flow/search.py`, `flow/section_types.py`.

## Context

Amendment 38 removed the template family; the study's ranking in
`records/studies/curated-prune-2026-12-16.md` is **pre-templates**, so this lane re-measured the
walk on the templates-pruned tree (five warm 16-source issues, fresh scratch DB, the study's own
probe):

- **Compose p50 9.72 s** (issues 1..5, light load), 152 -> 72 composes per issue. Per family:
  `settle_pinned` 3 291 ms/iss (30 composes), `arrangements` 2 412 (4 candidates, 20 composes,
  4 wins), `axes_trials` 1 222 (10 candidates, 10 composes, **0 wins**), `crowns_step` 439.
- **`search.crowns` recomposes the incumbent.** `crowns` calls `best_at` on the winning candidate
  to learn the step it won at: 4 of 5 warm issues, five composes each, 20/20 exact
  `(frame, candidate, step)` duplicates of the arrangement walk's own compose. The paper it wants
  is already in hand and states its step (`PagePlan.scale_step`, `flow/book.py:567`).
- **A desk's second arrangement option never wins.** `news:brief_columns` took **0 of 10** warm
  frame-candidates (0 of 12 with the pool-filling issue), tied `default`'s whole rank tuple in
  10/10, and its 50 composes (5 steps x 5 issues x 2 frames) printed the default's paper, hash equal. The
  cause is structural: `section_types.Built.arrangements` has **no reader** in the tree, so the
  arrangement map names a choice the composer never draws.
- **The scale steps are not pruned here.** Post-templates, 24/24 warm unpinned `best_at` calls
  chose `0.0`, but the cold pool-filling issue chose `-1.0` 3 of 30 and the study's own base chose
  `-0.5` 54 of 109: only `+0.5` and `+1.0` are never chosen, and pruning them drops the ladder
  from five steps to three, which drops `composed_calls` and with it `layout.candidate_budget`'s
  bound (5 -> 3) and the editorial trials (10 -> 6 per issue). The 14 December ruling forbids that
  side effect; the prune waits on the budget-as-input design.

## Decision

1. **Crowns reuse the incumbent paper's step.** `search.crowns` reads
   `composed.scale_step` instead of calling `best_at`; the incumbent paper came from
   `arrangements`'s own `best_at` on the same candidate with the same ladder and cost, so the step
   is the same one. No cache, no key, no memoisation oracle.
2. **The walk composes the default arrangement map only.** `search.arrangements` walks
   `search.candidates`, which now returns each printed desk's first declared
   `score.desk_options` name; `arrangement_offer.arrangement_offers`
   (`flow/arrangement_offer.py`) keeps the full declared list. A
   department still names its arrangement in `layout.arrangement.chosen` (`name`) and in
   `Candidate.identity()`.
3. **Every declined offer still counts in the allowance denominator.** `arrange.walked` adds
   `(offers - composed) * len(steps)` for the declined arrangement options, keeps the template
   offer's count (amendment 38), and credits `len(steps)` back when `crowns` reuses the incumbent
   step (`reused` callback). `layout.candidate_budget`'s bound and the editorial axis trials are
   unchanged: 5 per frame, 10 per issue, on every measured issue.
4. **No contract, schema or style-data change.** No reason code, field, style row or
   `schema_version` moves. `score.desk_options` keeps every option it declared.

## Consequences

### Positive

- **Measured paired, same DB state, back-to-back** (issues 11..15 on two clones of one scratch DB,
  base `3b2992c3e` = the templates stack vs this change): compose **p50 12.61 -> 10.49 s
  (-2.12 s, -16.8%)**, mean 12.79 -> 10.53 s, composes **72 -> 57 per issue (-15)**. The two
  levers cost 1 862 ms/issue in the before run (`arrangements` 2 533 -> 1 227 ms/issue,
  `crowns_step` 556 -> 0 ms/issue); the rest of the delta is load drift inside `settle_pinned`
  (-157 ms/issue). `axes_trials` stayed at 10 candidates and 1 338 -> 1 336 ms/issue.
- **The paper is unchanged.** On all five paired editions: `edition_items` identical (56 rows
  each, same order); page-plan JSON identical apart from 29 `edition_id`-derived leaves per
  edition (cut keys, `cut_id`, `binding`). `layout.candidate_budget` identical in every frame.
  The **only** non-derived diff is `layout.arrangement.chosen`'s `params.tried`: the declined
  candidate name (`news:brief_columns+watching:grid_rows+more:digest_band+...`) is no longer
  listed - 2 findings per edition (one per frame), `tried` 7 -> 6 entries; every other param
  (name, score, entries, clarity, cast, holes, zigzags, counter, variant) is equal.

### Negative

- **A desk's non-default arrangement option is never composed.** A designer who adds a third
  `score.desk_options` name gets an offer that funds the budget and never a candidate. Re-open it
  when a desk draws its arrangement (a reader of `Built.arrangements`) or when a measured walk
  shows an option winning. Falsifier: a day or profile where any arrangement option prints a
  different paper or wins a rank; then the decline moves behind that reader.
- **The scale-step prune is left on the table.** Measured 1 010 ms/issue (`+0.5` and `+1.0` at
  ~505 ms each, 9.8% of the before p50) and blocked on the allowance denominator, not on the
  paper.

### Neutral

- No memoisation cache: the crown's reuse is a value read from the call's own incumbent, not a
  key. The study's 28.4 s/issue duplicate-paper bound and the "exact composition key" ruling of
  14 December remain a separate design.

## Alternatives considered

- **Prune `news:brief_columns` from `score.desk_options` (style data).** Rejected here: the
  offer's composes are part of the denominator, so removing it on one frame dropped the allowance
  5 -> 4 and the editorial trials 10 -> 9 per issue (`layout.candidate_budget` changed too) -
  exactly the budget shrink the 14 December ruling rules out. Waiting on the budget-as-input
  design.
- **Decline the arrangement options without counting them.** Rejected: same allowance shrink.
- **Cache compositions by an exact key.** Rejected for this lane (the brief excludes a per-shape
  memoisation oracle, and the study measured the naive `(frame, candidate, step)` key saving only
  the crowns duplicates this amendment removes outright).

## References

- Study re-measurement: `records/studies/data/curated-prune-2026-12-16/levers2.json` (post-
  templates table, paired before/after, findings diff).
- Probe: `records/studies/data/curated-prune-2026-12-16/probe_prune.py` (monkeypatch in the probe
  process only); scratch DB `dailytea_cpl2_1216` (seeded from dev `dailytea` read-only, migrated
  to `000000000042`), clones `_c_before` / `_c_after`.
- Tests: `backend/tests/test_curated_walk_reuse.py` (the walk composes no `(frame, candidate,
  step)` twice and keeps its allowance; the tie offer is declined and the budget holds).
