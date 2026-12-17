# STATE — lane repo-context-layers-pass3 (on top of pass2 @ 299dce48c)

Base = `origin/land/final5` @ `9b69d8f89`; merged pass2 at `f70fa0ff2`; worktree `/tmp/wt-rcl3`;
branch `lane/repo-context-layers-pass3`; worklog
`evidence/worklogs/lanes/repo-context-layers-pass3.md`; review spec
`harness-local/agent-workflow/reviews/repo-context-layers-pass2.json` (4 blockers, 7 followups).

## Done

- `docs/adr/0196-a-context-file-states-what-a-gate-pins-or-points-at-the-owner.md` (accepted), indexed
  by `scripts/adr_index.py --write` (233 ADRs), one paragraph in `docs/decisions.md`.
- Eight `CONTEXT.md` + index conform: core blocker 1/2/3, repositories blocker 4, harness governs
  claim, composition/services paraphrase pointers, stamps at `9b69d8f89`, hard-coded counts dropped.
- Gate: `ROOT_OWNED` iterates `[*_context_files(), INDEX]` (mutation M5 red); `_path_tokens` docstring
  documents the classes it skips and a test pins them.
- Derived: census re-derived (explain 87, selftest 87, tip-audit 81, scorecard 44), projection §6
  re-quoted `87+87+81+44 = 299`, sabotage wall re-read 47/47 BITE at `73d68c48d`.
- Checks green: agent-context + projection-census tests (15 passed), verify-changed (49 passed, 1
  skipped), check_sizes --changed, verify-static-delta PASS, seam gate 3 checks, doc gates.

## Next command

- `make tip-audit ARGS=--require-tip` at the derived tip (expect the lander's suite receipt red).
- Commit the final worklog/STATE edit; re-run `rederive.py` (should be a no-op at the final commit).
- Hand the branch to the lander; no merge, no push.

## Open questions

- The lander's suite receipt is stale by design for a lane; tip-audit's exact count is recorded in
  the worklog §9/§6.
