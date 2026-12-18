# STATE — lane lint-imports-gate-redo-1

**Status: in progress on branch `lane/lint-imports-gate-redo-1` (no merge, no push).**
Floor: origin/land/final5 @ 08386e4eb.
Worktree: /tmp/wt-ligr1.
Brief: harness-local/agent-workflow/briefs/lint-imports-gate-redo-1.md.

## Done
- Raw lint-imports red at floor diagnosed: commit 43d3dc461 dropped the three
  `app.curated.fanout -> app.config` ignore_imports entries (fanout absent at d07086b32);
  fanout returned via the compose-prefix-cache merge and broke 3 curated contracts:
  `The curated engine imports no app layer`, `The curated editor imports facts and contracts
  only`, `The curated flow pours with the typesetter only`. Restored the entries + comment;
  `NO_COLOR=1 uv run lint-imports --no-logo` now exits 0 (15 kept, 0 broken).
- Gate code carried from 7506a4860 (script, test, 2 ANSI fixtures), parser rewritten:
  suffix-tolerant VERDICT (`(N ignored import[s])`), target-level signature
  `<contract>|<forbidden module from full chain>`, new real floor fixtures (3 broken
  contracts; + probe) and tests; wiring test anchored on the exact rule line.
- Makefile: CONTRACT_CHECK + verify-contracts rule above floor line 338 comment; called in
  verify-static scoped arm, verify-static-changed 0-python arm (before doc-sweeps echo) and
  python arm (after check_sizes). quick.py stage_static takes base and calls verify-contracts
  when no python file is present; test_quick updated. explain_gate_lane verify-contracts Gate
  entry + provenance row; SURFACE_PINS targets 112 -> 113 (brief said stay 112 — impossible
  with the required new verify-contracts target; floor's own message sanctions the bump).
- Docs updated: HOWTO-tooling quick row + paragraph, development-setup row + verify-contracts
  row, testing-visibility §4b paragraph.

## Next command
- Run probes/proofs (zz_probe red, pyproject-only broken contract red, clean green; 5x
  determinism), rederive at final commit, check_sizes/static_delta/seam/owning tests/log-lint.

## Last thing that worked
- Owning tests (import_contracts, quick, explain_targets, explain_provenance,
  static_argv_parity): 110 passed in 7.69 s.
