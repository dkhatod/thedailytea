# STATE — lane repo-context-layers

Building `docs/agent-context/` (the repo tree as a context layer): eight per-directory `CONTEXT.md`
files at layer boundaries, one index (`path = <layer>/<role>`), the three "Expired." tombstone
deletes, a red-first test, a short study and this work log. Worktree `/tmp/wt-rcl`; branch
`lane/repo-context-layers`; base `origin/land/final5` = `90565a148`.

## Last thing that worked

- Red-first: `uv run pytest scripts/tests/test_agent_context_layers.py -q` -> 3 failed at `3c62a59f7`;
  3 passed after the context files + index (`937acbd13`).
- Deletes + census re-quote (`e6e2963e5`): `check_doc_citations.py` exit 0; `check_doc_headings.py`
  exit 0; `scripts/tests/test_projection_census.py` 10 passed; `rederive.py` census 95.
- `make verify-changed BASE=90565a148`: green, 47 passed / 1 skipped, 83.5 s, peak 498 MB (3
  selected test files, receipt `20261217T090114-7073c15430`).
- `make check-sizes-changed BASE=90565a148`: 1 changed file, 0 over budget/ceiling.
- `make verify-static-delta BASE=90565a148`: 0 introduced (after the pyrefly narrowing fix).
- `uv run harness/bin/harness.py check --fail-on-seam --base 90565a148`: passed, 3 seam checks
  (composition, schema).

## Next command

Commit the work log/STATE, run `uv run python scripts/rederive.py` on the clean tree and re-quote
`docs/projection-layer-design.md` §6 if the work log moves consumer counts; then run
`make tip-audit ARGS=--require-tip` (expect 69/70; the lander's suite receipt is the one red),
`make log-lint` (our log green; base carries 30 pre-existing reds), and the owning tests at the
final commit. No merge, no push, no land-suite/verify-fast/verify-full.

## Open question

None open; the re-derive after the work log commit is mechanical.
