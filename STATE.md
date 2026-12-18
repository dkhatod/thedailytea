# STATE — lane base-reds-fix-redo-1

**Status: in progress on branch `lane/base-reds-fix-redo-1` (no merge, no push).**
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
- Blocker-1 root fix (docs-truth-pass3) NOT on floor (9436a19a0 not ancestor of 08386e4eb); noted,
  not duplicated.

## Next command
- rederive on the clean tree, commit derived pins; run final checks and update this file/worklog.

## Last thing that worked
- Blocker-2 falsifier GREEN after edits; owning doc tests 66 passed; verify-changed exit 0 (docs-only).
