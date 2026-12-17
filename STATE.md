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
**Checks at the tip (cfb3a133b + worklog commit):**
- `check_sizes.py --changed b2e14d5ce`: 6 changed files, 0 over budget/ceiling (arrange.py 335/338, new
  `paper_shape.py` 61 lines).
- `static_delta.py --base b2e14d5ce`: PASS (ruff/format/pyrefly/sizes 0 introduced).
- `test_curated_walk_axis_repro.py` (3) + `test_curated_walk_reuse.py` (2) + `test_curated_walk_templates.py`
  (1): 6 passed in 0.36 s. Owning neighbours (11 files): 95 passed, 8 skipped, 1 xfailed in 284.94 s.
- `harness.py check --fail-on-seam --base b2e14d5ce`: exit 0 (no seam touches detected).
- `rederive.py`: census 95 / EXPECTED 169 / reachable unchanged; scenarios wall re-read green (49 cases,
  4.8 s) at bf1886219; `scripts/tip_stamps.json` committed at cfb3a133b.
- `make tip-audit ARGS=--require-tip`: 65/66 pass, 1 red = lander's suite receipt
  (`evidence/suite_green.json` read at e058b0691); 0 of 4 walls stale.
- Doc scripts: `check_doc_citations`, `adr_index --check` (234 ADRs), `harness_docs`, `vocab` green.
- `make verdict BASE=b2e14d5ce`: exit 2 UNKNOWN (tree had uncommitted edits; unlanded sha has no lake runs).
- `make verify-changed BASE=b2e14d5ce`: static stage green (6 files, 19 passed 6.01 s, ruff/format/
  pyrefly/sizes ok); tests stage plan 255 files, stopped (SIGTERM 143) at 348 s, 2 % in — wide flow
  closure for the owner (levers-2 measured 254 files at the 600 s timebox / 4000 MB cap); owning
  neighbours ran directly (6 passed; 15 passed; 95 passed, 8 skipped, 1 xfailed in 284.94 s);
  static_delta PASS separately.
**Next command:** finish neighbours result, commit final, run `rederive` on clean tree, `tip-audit
--require-tip`, seam check; no merge/push.
