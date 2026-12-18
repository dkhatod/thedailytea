# STATE — lane base-reds-fix-redo-1

**Status: complete on branch `lane/base-reds-fix-redo-1` (no merge, no push).**
Floor: origin/land/final5 @ 08386e4eb.
Worktree: /tmp/wt-brfr1.
Brief: harness-local/agent-workflow/briefs/base-reds-fix-redo-1.md.

## What changed
- docs/data-model.md §3: composer is curated by default since migration 0042 (legacy rows flipped;
  downgrade restores default only); ProfileRepository.create writes 'curated'; constraint still
  permits legacy and intent. verified 2026-12-18.
- docs/extension-seams.md: Summarizer is a name only (no symbol/summarize( call in backend/app; no
  blurb/teaser module on this tree). verified 2026-12-18.
- docs/art-direction.md: only edition.folio_mismatch exists; six other edition.* codes and
  rhythm.density_alternates proposed, not built; word cut fit.word_wider_than_measure. verified
  2026-12-18.
- docs/projection-layer-design.md + evidence/projection/census.json (2b47e9c1e): rederived count
  for the new worklog (tip-audit records 121 -> 122, total 174 -> 175).
- scripts/tip_stamps.json (b078470cc, 436f1f3a1): sabotage wall re-read at 63ade3bcb and
  2b47e9c1e (64/64 guards bit) because docs/extension-seams.md and evidence/projection/census.json
  are wall inputs.
- Blocker-1 root fix (docs-truth-pass3 @ 9436a19a0) NOT on floor; noted, not duplicated (land-76).

## Checks at the final tree (436f1f3a1)
- Blocker-2 falsifier: RED on floor 08386e4eb (exit 1), GREEN after (exit 0).
- Owning doc tests: 66 passed in 38.83 s (freshness, citations, projection_census, concepts).
- verify-changed BASE=08386e4eb: exit 0, selected test_projection_census + test_view (45 tests),
  125.0 s.
- static_delta --base 08386e4eb: PASS; seam check: exit 0 (no seam touches); check_sizes
  --changed: vacuous green; whole tree 2270 files / 0 over budget / 30 over ceiling debt.
- rederive at 436f1f3a1: exit 0, 0 of 4 walls stale, "every pin matches this tree".
- tip-audit --require-tip at 436f1f3a1: 86/87, only red = lander's stale suite_green receipt
  (279863bc7d35); 0 of 4 walls STALE; tree clean.
- log-lint: own worklog green; one corpus red is pre-existing at floor
  (verify-changed-plugin-edges-1.md has no §10).

## Next command
- Review `base-reds-fix-redo-1`; lander merges and refreshes the suite receipt for tip-audit.
- The final commit after 436f1f3a1 is worklog/STATE only; no derived pin moves.

## Last thing that worked
- rederive clean at 436f1f3a1 (0 of 4 walls to re-read, every pin matches); owning tests 66 passed.
