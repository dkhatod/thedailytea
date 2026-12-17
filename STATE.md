# STATE — lane `harness-router-no-card` (worktree /tmp/wt-hrnc, branch off `origin/land/final5` = `8abaa7ce6`)

**What landed so far:** the generated toolbelt card is deleted (`scripts/toolbelt_card.py`,
`scripts/tests/test_toolbelt_card.py`, `make card`, `CARD_CHECK` in 4 Makefile sites, the
`TOOLBELT-CARD` block in `docs/harness/HEAD.md`, the `question`/`call` fields and `card` row in
`explain_provenance.py`, `card` non-gate in `explain_non_gates.py`, `card` selftest/parameter-proof
rows, the sabotage card-currency entry, `trial_report` tool entry, and every doc claim); `make help`
is a static six-line door; `docs/harness/README.md` routes test value. Census, reachable pins,
scripts EXPECTED, projection doc and its test are re-derived.

**Next command:** commit, then `make verify-changed BASE=8abaa7ce6`, `check_sizes --changed`,
`static_delta --base 8abaa7ce6`, `make harness-docs`, `make tip-audit ARGS=--require-tip`,
`uv run python scripts/rederive.py` at the final commit, write worklog + report.

**Open question:** none for the owner; `make help` uses the four agent verbs from `MAP.md`.

**Last thing that worked:** `uv run pytest scripts/tests/test_projection_census.py -q` → 10 passed.
