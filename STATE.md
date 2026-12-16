# Lane nightly-coverage-red — state

`origin/land/final5` = `7d95332c6`; the nightly `coverage` red (`NIGHTLY_COVERAGE_RC: 1` on
`5cb7626ec`) was 19 backend test failures in five files, all reproduced at the tip and one cause
each: a by-path sibling import in `scripts/check_dead_names.py`, two ghost `ALLOWLIST` rows in
`test_reason_coverage.py`, a stale `PENDING_WIRING` row for `longread-standfirst` in
`test_curated_tokens.py`, a drifted `frontend/src/lib/curated/fixtures/lead.json`, and a stale
More-page oracle in `test_curated_more_title_handles.py`. Fixed in one commit; the five files now
run `48 passed`; docs updated: `docs/adr/0107-one-token-sheet-is-the-house-style.md` and
`docs/composition-engine-gaps.md` GAP-09. Worklog:
`evidence/worklogs/lanes/nightly-coverage-red.md`.

Next command: `make verify-changed BASE=origin/land/final5`, then `make tip-audit ARGS=--require-tip`.
