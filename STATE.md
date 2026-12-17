# STATE — lane `harness-router-no-card` (worktree /tmp/wt-hrnc, branch off `origin/land/final5` = `8abaa7ce6`)

**What this lane did so far:** deleted the generated toolbelt card (`scripts/toolbelt_card.py`,
`scripts/tests/test_toolbelt_card.py`, `make card`, `CARD_CHECK` in 4 Makefile sites, the
`TOOLBELT-CARD` block in `docs/harness/HEAD.md`, the `question`/`call` fields and `card` row in
`explain_provenance.py`, `card` non-gate in `explain_non_gates.py`, `card` selftest/parameter-proof
rows, the sabotage card-currency entry, and every doc claim); kept `make help` as a static six-line
door; added the test-value bullet to `docs/harness/README.md`.

**Next command:** `uv run pytest scripts/tests/test_parameter_proofs.py scripts/tests/test_projection_census.py scripts/tests/test_sabotage.py -q`, then `uv run python scripts/rederive.py`, update
`docs/projection-layer-design.md` counts, commit, re-derive at FINAL commit, write worklog, report.

**Open question:** none for the owner; `make help` uses the four agent verbs from `MAP.md`.

**Last thing that worked:** `uv run pytest scripts/tests/test_tool_inventory.py
scripts/tests/test_explain_targets.py scripts/tests/test_explain_provenance.py
scripts/tests/test_explain.py scripts/tests/test_static_argv_parity.py
scripts/tests/test_reader_floor.py -q` → 92 passed in 4.04s.
