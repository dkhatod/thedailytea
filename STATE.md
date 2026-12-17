# STATE — lane repo-scaffolding-1 (on top of origin/land/final5 @ 34d5c55b4 + repo-context-layers-pass3 @ ad1f2b9bd)

Base = `origin/land/final5` @ `34d5c55b4`; merged `lane/repo-context-layers-pass3` @ `ad1f2b9bd`; worktree
`/tmp/wt-rs1`; branch `lane/repo-scaffolding-1`; worklog
`evidence/worklogs/lanes/repo-scaffolding-1.md`.

## Done

- Merge of pass3 (derived conflicts resolved `--ours`, re-derived at the final commit).
- Adopt-now 1–7 red-first: CONTEXT count gate (`test_agent_context_layers.py`), `backend/tests/test_curated_naming.py`
  (27 measured duplicate stems, 3 private `app.core` names in `flow/accent.py`, 4 unrowed stages baseline,
  curated contract names), 3 import-linter edits (14 kept / 0 broken), curated seam + domain mapping +
  two missing-dir doc triggers removed, `concepts.py --families-py` via `scripts/concept_families.py`,
  `docs/review-rubric.md` + docs/README row, three stage `CONTEXT.md` + index rows.
- Green: own tests (10 + 25 + 24 + 10), `check_sizes --changed` 0 over, `static_delta` PASS 0/0,
  seam gate 4 checks, `verify-changed BASE=34d5c55b4` 178 passed / 1 skipped / 86.6 s.
- Reconciled size budgets by splitting `concepts.py` → `concept_families.py` and moving the family
  tests to `test_concept_families.py`; `test_architecture.py` left untouched.

## Next command

- `uv run python scripts/rederive.py` at this clean worklog commit (census records move with the
  worklog; report + wall stamps refresh; wall rows for sabotage/scenarios/parameter-proofs/parity).
- Re-quote §6 if the consumer counts move, commit derived pins, re-run rederive (must be a clean
  no-op), `make tip-audit ARGS=--require-tip`, `make log-lint`, final report; no merge/push.

## Open questions

- The one tip-audit red that stays is the lander's suite receipt (`evidence/suite_green.json`).
