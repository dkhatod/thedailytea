# STATE — lane docs-art-direction-recuth-1

**Status: ready for review on branch `lane/docs-art-direction-recuth-1` (no merge, no push).**
Floor: origin/land/final5 @ 3b048f13b.
Worktree: /tmp/wt-adr1.
Brief: harness-local/agent-workflow/briefs/docs-art-direction-recuth-1.md.

## What changed (only the surviving art-direction truth edit)
- docs/art-direction.md §12:
  - ADR-0117 row: accepted (1 Dec 2026), the check is unbuilt (`flow/invariants.py` is absent); only
    `edition.folio_mismatch` exists (`backend/app/curated/flow/folios.py:101`); six other `edition.*`
    codes proposed; the typesetter's word cut is `fit.word_wider_than_measure` (`typeset/lines.py`).
  - Following paragraph: every built check is one rule in the module its row names (the flow for
    `edition.folio_mismatch`), not every check in `critic/art/`.
  - `verified:` 2026-12-16 -> 2026-12-18 after re-reading the three governed paths
    (`backend/app/curated/critic/art/`, `contracts/art.py`, `contracts/type_ground.py`).
- NOT ported from base-reds-fix-redo-1-pass2: profiles.py comment and docs/data-model.md §3 clause
  (obsolete on the migration-0043 floor).
- scripts/tip_stamps.json: parameter-proofs refreshed by rederive at 82dd217e2 (green 214.5 s).

## Proofs (floor had vs edit)
- Floor line 337 claimed all seven edition checks built and the paragraph said every check is in critic/art.
- `git grep edition.(... ) -- '*.py' | grep -v tests` -> only backend/app/curated/flow/folios.py:101.
- `git ls-tree -r --name-only HEAD | grep invariants` -> no flow/invariants.py.
- docs/adr/0117 line 3: "accepted by the manager on the owner's grant (1 Dec 2026; DECISIONS-LOG D124)".

## Checks (at 82dd217e2 unless named; owning doc tests re-run at the final tip in the report)
- Doc gates exit 0: check_doc_freshness, check_doc_citations, check_doc_headings, harness_docs.
- Owning doc tests: 66 passed in 49.43 s (test_check_doc_freshness, test_check_doc_citations,
  test_projection_census, test_concepts).
- static_delta --base 3b048f13b: PASS (0 introduced, 16 pre-existing). Seam check exit 0: no seam touches.
- rederive: every pin matches; 0 of 4 walls to re-read after the stamp commit.
- check_sizes: docs-only diff, --changed vacuous (no budget-scoped code file); whole-tree 0 over.
- tip-audit --require-tip: sole red = lander's evidence/suite_green.json receipt (stale by design).
- log-lint: own worklog green (§10 rows + LOG); floor's other reds pre-existing.

## Next command
- Reviewer: `docs-art-direction-recuth-1` review; lander merges (no land-suite/verify-fast run here).

## Last thing that worked
- Owning doc tests 66 passed and rederive clean at the final tree.
