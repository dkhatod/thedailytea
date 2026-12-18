# STATE — lane lint-imports-gate-redo-1

**Status: implementation and derived pins done; waiting on clean-tree wall refresh before final checks (no merge, no push).**
Floor: origin/land/final5 @ 08386e4eb.
Worktree: /tmp/wt-ligr1.
Brief: harness-local/agent-workflow/briefs/lint-imports-gate-redo-1.md.

## Done
- Raw lint-imports red diagnosed (43d3dc461 dropped three `app.curated.fanout -> app.config`
  ignore_imports entries; fanout returned via compose-prefix-cache merge) and fixed;
  `NO_COLOR=1 uv run lint-imports --no-logo` exits 0 (15 kept, 0 broken).
- Gate carried from 7506a4860 and rewritten: suffix-tolerant VERDICT, target-level signature
  `<contract>|<forbidden module from full chain>` with wrapped `LINE_REF` stripping, real
  floor fixtures (3 broken with ignored suffix + zz_probe), robust wiring test.
- Makefile CONTRACT_CHECK/verify-contracts above floor line 338 comment; calls in
  verify-static scoped arm, verify-static-changed 0-python arm and python arm; quick.py
  stage_static takes base and calls verify-contracts with no python files; test_quick split
  under 700; explain_gate_lane Gate entry + provenance row in explain_provenance_perf.py
  (rows module at 683 budget); SURFACE_PINS targets 112 -> 113 (brief vs gap conflict).
- Docs updated in HOWTO-tooling, development-setup, testing-visibility with floor contract
  names and measured timings (0.32 s skip / 1.14 s selected green / 7.03 s base measured).
- Proofs: zz_probe -> verify-contracts red naming flow|app.curated.critic (5 identical runs,
  md5 4513b4c7...), verify-static-changed red naming; pyproject-only broken contract with
  0 changed .py -> 0-python arm runs and reds 17 introduced; clean tree verify-static-changed
  green with import-contracts skipped; owning tests 110 passed and log-lint own log green.
- rederive updated census, concepts, scripts inventory, reachable pins (EXPECTED 196),
  projection quotes and report page.

## Next command
- Clean-tree `make walls-refresh` detached (4 walls stale because Makefile changed;
  first attempt refused record on dirty tree when the worklog was created mid-run), commit
  scripts/tip_stamps.json, then rederive --check at final commit and run:
  verify-changed BASE=08386e4eb, owning tests, check_sizes --changed, static_delta, seam,
  tip_audit --require-tip, log-lint.

## Last thing that worked
- rederive green after derived commits; all doc gates green; log-lint own worklog green.
