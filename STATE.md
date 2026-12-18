# STATE — lane lint-imports-gate-redo-1

**Status: complete on branch `lane/lint-imports-gate-redo-1` (no merge, no push).**
Floor: origin/land/final5 @ 08386e4eb.
Worktree: /tmp/wt-ligr1.
Brief: harness-local/agent-workflow/briefs/lint-imports-gate-redo-1.md.

## Closed
- Raw lint-imports red at floor: 43d3dc461 dropped the three
  `app.curated.fanout -> app.config` ignore_imports entries (fanout absent at d07086b32);
  fanout returned via the compose-prefix-cache merge and broke the engine, editor and flow
  curated contracts. Restored the entries + comment (decisions.md already records the
  Provisional exception). `NO_COLOR=1 uv run lint-imports --no-logo` exits 0: 15 kept, 0 broken.
- Gate carried from 7506a4860 and redone fresh: suffix-tolerant verdict parser, target-level
  signature `<contract>|<forbidden module from full chain>` with wrapped `LINE_REF` stripping,
  real floor fixtures, robust wiring test, Makefile CONTRACT_CHECK/verify-contracts above the
  floor line 338 comment, calls in verify-static scoped arm and both verify-static-changed
  arms, quick.py stage_static base handoff + verify-contracts with 0 python files,
  explain_gate_lane verify-contracts Gate entry, provenance row in explain_provenance_perf.py
  (rows module kept at 683), test_quick split under 700, harness/scripts.toml row + dated raise
  and ceiling 197, SURFACE_PINS targets 112 -> 113 (brief said stay 112; required new target).
  Docs updated in HOWTO-tooling, development-setup, testing-visibility with floor contract names
  and measured timings (0.32 s skip / 1.14 s selected green / 7.03 s base measured).

## Checks at the final tree
- Raw lint-imports exit 0 (15 kept, 0 broken); clean verify-static-changed BASE=HEAD green with
  import-contracts skipped.
- Proofs: zz_probe -> verify-contracts exit 1 naming
  `The curated flow pours with the typesetter only|app.curated.critic`, 5 identical runs
  md5 4513b4c7fac5128d55af36a2abede84e; pyproject-only broken contract with 0 changed .py ->
  0-python arm runs and reds 17 introduced signatures.
- Owning tests: 143 passed in 59.80 s (9 files). verify-changed BASE=08386e4eb green:
  static 24.9 s + tests 356.3 s = 388.6 s, 610 passed, 1 skipped, 37 file(s).
- check_sizes --changed 08386e4eb: 11 changed file(s), 0 over budget, 0 over ceiling.
- static_delta --base 08386e4eb: PASS; seam check exit 0.
- rederive.py at final commit: every pin matches, 0 of 4 walls to re-read; walls green
  (sabotage re-read 465.9 s after census moved, parameter-proofs 106.6 s, scenarios 13.8 s,
  parity 18.2 s).
- tip-audit --require-tip: 86/87, 1 red = suite_green.json stale (lander's land-suite receipt);
  0 of 4 wall(s) STALE, all green reads.
- log-lint: own worklog green (## LOG + §10 all five verbs); pre-existing red
  verify-changed-plugin-edges-1.md not touched.

## Next command
- Lander: review `lane/lint-imports-gate-redo-1`, then merge; run land-suite for the receipt
  the suite_green tip-audit red asks for. No conflicts expected (no old branch snapshot reused).
