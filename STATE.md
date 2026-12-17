# STATE — lane obligations-spike

Lane `lane/obligations-spike` @ base `origin/land/final5` = `90565a148`; worktree `/tmp/wt-obl`.
Worklog: `evidence/worklogs/lanes/obligations-spike.md`; study (untracked):
`harness-local/agent-workflow/records/studies/obligations-spike-2026-12-17.md`.

## What exists

- `harness/obligations.toml` v1: 8 obligations (blind-inventory-pinned, size-budgets-never-raised,
  lint-imports-clean, parameter-guards-hold, doc-citations-resolve, card-current,
  impact-depth-bounded, vocab-no-phantom-target), each with an existing owned checker, an owner and
  a real sabotage-row witness; `[frozen]` version + sha256.
- `scripts/obligations_check.py` (`make obligations`): digest refusal, three states, `applies_to`
  scoping (`--base`), `--verify-witnesses`, `--freeze --version <N>`; exits 0/1/2.
- Tests `scripts/tests/test_obligations_check.py` (19): states, digest/freeze, witness refusals,
  scoping, and three mutants (drop digest check / missing-as-pass / skip witness check) each
  changing its verdict.
- Registries: non-gate row in `scripts/explain_non_gates_lane.py`, provenance split
  (`scripts/explain_provenance_lane.py` owns `Provenance` + lane rows) and `obligations` row,
  `[[registered]]` row in `harness/selftest.toml`, `docs/harness/OBLIGATIONS.md` (+ README link).
- Re-derived (dirty tree): census 95, EXPECTED 173, reachable live 305; doc projection numbers and
  `scripts/view.py` map budget 19 875 B updated; card re-rendered (order moved with the splice).

## Last thing that worked

`uv run pytest scripts/tests/test_obligations_check.py -q` → 19 passed in 0.67 s.
`uv run python scripts/obligations_check.py` on this tree → accept 8/8, 30.38 s
(blind-inventory-pinned 22.38 s dominates). `make obligations ARGS=--verify-witnesses` → 8/8 ok.
Registry/owning tests: 110 passed (explain targets/provenance/toolbelt card/script imports/tool
inventory/selftest registry/explain/harness docs/doc citations/check_sizes).

## Next command

Commit 1 (code, docs, pins, STATE), then `git coworktree add --detach /tmp/wt-obl-proof
lane/obligations-spike`, run the accept → plant violation → reject → restore → accept proof there
and record wall times in the study + worklog; run `make verify-changed BASE=90565a148`,
`check_sizes --changed`, static delta, seam gate; re-derive at the final clean commit (stamps:
parity + sabotage walls moved by Makefile/selftest.toml); run `make tip-audit ARGS=--require-tip`
(expect the one suite-receipt red the lander owns).

## Open question

Whether the 4 suggested blockers without a sabotage row/fixture (census, receipt, docs numbers,
product-fact count) should get catalogue rows after review, and whether `severity = advisory`
should split the exit tier when this joins verify-static.
