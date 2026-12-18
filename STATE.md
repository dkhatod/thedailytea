# STATE — lane lint-imports-gate-redo-1

**Status: in progress on branch `lane/lint-imports-gate-redo-1` (no merge, no push).**
Floor: origin/land/final5 @ 08386e4eb.
Worktree: /tmp/wt-ligr1.
Brief: harness-local/agent-workflow/briefs/lint-imports-gate-redo-1.md.

## Done
- Raw lint-imports red at floor diagnosed: commit 43d3dc461 dropped the
  `app.curated.fanout -> app.config` ignore_imports entries (fanout absent at d07086b32);
  fanout came back via the compose-prefix-cache merge and broke 3 curated contracts.
  Restored the 3 ignore entries + comment; decisions.md already records this Provisional
  exception. `NO_COLOR=1 uv run lint-imports --no-logo` exits 0 (15 kept, 0 broken).
- Carried scripts/import_contracts.py, scripts/tests/test_import_contracts.py and two fixtures
  from 7506a4860.

## Next command
- Make signatures() suffix-tolerant (ignored imports) + target-level stable; capture new real
  floor fixtures (3 broken contracts; 0 broken with ignore rows); wire Makefile CONTRACT_CHECK
  above line 338, quick.py stage_static, explain_gates + provenance row, rewrite docs.

## Last thing that worked
- `NO_COLOR=1 uv run lint-imports --no-logo` exit 0 at /tmp/wt-ligr1.
