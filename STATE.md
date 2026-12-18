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
- scripts/tip_stamps.json: sabotage wall re-read at 63ade3bcb (64/64 guards bit, 289.2 s) because
  docs/extension-seams.md is a wall input.
- Blocker-1 root fix (docs-truth-pass3 @ 9436a19a0) NOT on floor; noted, not duplicated (land-76).

## Checks at the final tree
- Blocker-2 falsifier: RED on floor 08386e4eb (exit 1), GREEN after (exit 0).
- Owning doc tests: 66 passed in 44.44 s (freshness, citations, projection_census, concepts).
- verify-changed BASE=08386e4eb: exit 0 (doc sweeps green, 0 python selected).
- static_delta --base 08386e4eb: PASS; seam check: exit 0 (no seam touches); check_sizes
  --changed: vacuous green; whole tree 2270 files / 0 over budget / 30 over ceiling debt.
- rederive at 63ade3bcb: exit 0, "every pin matches this tree".
- tip-audit --require-tip at b078470cc: 86/87, only red = lander's stale suite_green receipt;
  0 of 4 walls STALE; tree clean.
- log-lint: own worklog green; one corpus red is pre-existing at floor.

## Next command
- Review `base-reds-fix-redo-1`; lander merges and refreshes the suite receipt for tip-audit.

## Last thing that worked
- rederive recorded the re-read sabotage wall; owning tests and tip-audit stable at b078470cc.
