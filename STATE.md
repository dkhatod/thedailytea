# STATE — lane refresh-decisions-1

Base: origin/land/final5 @ 4be8047f5 + merge lane/refresh-10x-1 @ f777722fd (63335e4ce).
Worktree: /tmp/wt-rfd1. Brief: harness-local/agent-workflow/briefs/refresh-decisions-1.md.

## Next command
`uv run python scripts/rederive.py` at the merged tree, then read the study/ADRs.

## Open questions
- exact empty-pool guard rule for ADR-0009 amendment
- per-host budget structure in services/refresh.py / refresh_wait.py
