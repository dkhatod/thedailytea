# STATE — lane/knob-rename

**Base:** `origin/land/final5` `fbd312df5` (fetched at lane start; `4faad4ca5` was stale).
**Branch:** `lane/knob-rename`, worktree `/tmp/wt-knob-rename`. **Unpushed, unmerged.**

## Done

- Renamed `knob` -> `parameter` in living code, docs, Makefile, tests, census and stamps:
  188 files edited, 11 `*knob*` files `git mv`'d (`scripts/parameter_proofs.py`,
  `scripts/parameter_inputs.py`, `scripts/parameter_inputs_pages.py`,
  `harness/parameter_proofs.toml`, `harness/tests/test_parameter_guards.py`,
  `scripts/tests/test_parameter_proofs.py`, five backend `*_knob.py` tests).
- Left historical records: `docs/adr/*` (10), `docs/archive/*` (1),
  `evidence/worklogs/lanes/*.md` (8), `evidence/reds.jsonl` (1).
- Re-derived census, report and wall stamps; `make parameter-proofs` green (17 proved);
  `make walls-refresh` all four walls green; `make tip-audit ARGS=--require-tip` 60/60 clean.
- `check_sizes --changed fbd312df5` 0 over budget; ruff check/format 0; pyrefly 0.

**Next command:** none owed; branch tip is ahead of `origin/land/final5` and ready for review.
