# STATE — lane curated-prune-axes-trials

**Lane:** `lane/curated-prune-axes-trials` · **Worktree:** `/tmp/wt-cpa` · **Base:** `lane/curated-prune-levers-2` @ `b2e14d5ce`.
**Done (committed):**
- `flow/paper_shape.py` (new): `printed_shape` / `prints_alike` — fields `book._compose_at` reads.
- `arrange.walked`: declines an axis trial that would print the incumbent paper before `search.rank`;
  still appends name to `tried` and leaves `axes.trials`/`candidate_budget` untouched. Also uses
  `len(arrangement_offers) - len(arrangement_offer.candidates)` for the declined-offer credit.
- Tests: `backend/tests/test_curated_walk_axis_repro.py` (3, incl. red-first decline 8->5 composes);
  `test_curated_walk_reuse.py` / `test_curated_walk_templates.py` docstrings corrected.
- Docs: ADR-0088 amendment 40, am.39 path fix, `docs/decisions.md` Provisional entry,
  `docs/composition-engine.md`, `docs/adr/README.md` (234 ADRs).
- Study data: `harness-local/.../curated-prune-2026-12-16/axes_trials.{json,md}`; worklog in
  `evidence/worklogs/lanes/curated-prune-axes-trials.md`.
**Measured:** paired p50 5.00 -> 4.33 s (-0.67 s, -13.5 %); composes 30 -> 20/iss; `edition_items`
identical 5/5 (51 rows), 27 derived diffs/edition, 0 other, findings equal modulo binding;
candidate_budget identical, tried 6 names/frame. Baseline axes 0/50 wins, 46/50 incumbent paper.
**Checks so far:** check_sizes --changed green (arrange 336/338); static_delta PASS; new+reuse+templates
6 passed. Neighbour selection running background.
**Next command:** finish neighbours result, commit final, run `rederive` on clean tree, `tip-audit
--require-tip`, seam check; no merge/push.
