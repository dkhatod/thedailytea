# STATE — lane docs-art-direction-recuth-1

**Status: in progress on branch `lane/docs-art-direction-recuth-1` (no merge, no push).**
Floor: origin/land/final5 @ 3b048f13b.
Worktree: /tmp/wt-adr1.
Brief: harness-local/agent-workflow/briefs/docs-art-direction-recuth-1.md.

## What is done
- docs/art-direction.md: ADR-0117 row now says accepted (1 Dec 2026), the check (flow/invariants.py)
  is unbuilt/absent, only edition.folio_mismatch exists (flow/folios.py:101), six other edition.*
  codes proposed; paragraph now names each check's own module (the flow for edition.folio_mismatch);
  `verified:` bumped 2026-12-16 -> 2026-12-18 after re-reading governed paths.
- Obsolete profiles.py comment and data-model clause from base-reds-fix-redo-1-pass2 NOT ported.

## Next command
- Owning tests at the FINAL commit; verify-changed BASE=3b048f13b; check-sizes; static_delta;
  seam check; rederive (wall refresh detached if owed); tip-audit --require-tip; log-lint; finish
  evidence/worklogs/lanes/docs-art-direction-recuth-1.md (LOG rows, §10 rows).

## Last thing that worked
- Doc gates (freshness, citations, headings, harness_docs) exit 0 after the edit.
