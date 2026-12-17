# STATE — lane repo-scaffolding-1 (on top of origin/land/final5 @ 34d5c55b4 + repo-context-layers-pass3 @ ad1f2b9bd)

Base = `origin/land/final5` @ `34d5c55b4`; merged `lane/repo-context-layers-pass3` @ `ad1f2b9bd`; worktree
`/tmp/wt-rs1`; branch `lane/repo-scaffolding-1`; worklog
`evidence/worklogs/lanes/repo-scaffolding-1.md`.

## Done

- Merge of pass3 (derived conflicts resolved `--ours`, re-derived at the final commit).
- Adopt-now 1–7 red-first: CONTEXT count gate, `test_curated_naming.py` (27 duplicate stems, 3
  private `app.core` names, 4 unrowed stages baseline, contract names), 3 import-linter edits
  (14 kept / 0 broken with 3 named ignores each on engine+flow), curated seam + `curated`
  domain mapping + two missing-dir doc triggers removed, `concepts.py --families-py` via
  `scripts/concept_families.py`, `docs/review-rubric.md` + docs/README row, three stage
  `CONTEXT.md` + index rows.
- Derived at final: census 96 universe, consumers explain 89 / selftest 87 / tip-audit 95 /
  scorecard 44, §6 `89+87+95+44 = 315`, §3 `scripts/concepts.py` 688, EXPECTED 174, reachable 306;
  walls re-read at 4659754cf (sabotage 47/47 BITE 115.9 s, parameter-proofs 17/17, scenarios 49,
  parity 76 passed); `rederive.py` clean no-op at 6a5d6f260.
- Checks: verify-changed BASE=34d5c55b4 178 passed / 1 skipped / 86.6 s; check_sizes --changed 0
  over; static_delta PASS 0/0; seam gate 4 checks; tip-audit 69/70 (only lander's suite receipt);
  make log-lint 36 red of 81 tracked logs, all pre-existing (ours cleared).

## Next command

- Hand off to the lander; no merge, no push. `make tip-audit ARGS=--require-tip` at the final
  commit (69/70, suite receipt = lander's).

## Open questions

- none
