# STATE — lane s3-qualifications-test

**Branch:** `lane/s3-qualifications-test` (worktree `/tmp/wt-s3q`), off
`lane/legacy-composer-s3-pass2` @ `94c96136d` (the reviewed S3 stack incl. S2).
Worklog: `evidence/worklogs/lanes/s3-qualifications-test.md`.

## Status: restored the qualifications coverage; blind inventory is NOT on this base

- `backend/tests/test_qualification_evidence_db.py` (5 slow DB tests) restores the coverage
  S2 commit `50b71c774` deleted with `test_evaluation_db.py`, retargeted to the curated write
  path (`ComposeService.compose` -> `write_edition` -> `record_qualifications`) and
  `QualificationRepo.as_of`/`history`. Mutation proofs: bypassing `record_qualifications`
  reds all 5; breaking `as_of`'s `decided_at <= :at` reds 4. Runs 5 passed in ~7 s against
  the disposable Postgres `tdt_s3q_test`.
- **Premise correction:** `scripts/tests/test_blind_inventory.py` and `scripts/blind_pins.json`
  do not exist at `94c96136d`; the blind inventory lives on `origin/land/final5`
  (`90565a148`, 18 pinned rows) and is a lander merge-time file. At the merged tree the restored
  test imports `app.repositories.qualifications`, so `qualifications.py` is no longer blind
  (no pin row); only `backend/app/core/edition_limits.py` is a new blind path to pin, and the
  two stale rows are `scripts/check_page_contract.py` + `scripts/gen_font_metrics.py` — 18 - 2
  + 1 = 17 rows, `BLIND_PINNED` lowered 18 -> 17 at the merge.

## Next command

`make verify-changed BASE=94c96136d` (with `TEST_DATABASE_URL` for the slow test), the
`verify_changed --plan` probe on a scratch touch of `qualifications.py`, `check_sizes --changed`,
static delta, seam gate, re-derive at the final commit, `make tip-audit ARGS=--require-tip`, then
write the worklog and report. No merge/push.

## Last thing that worked

`TEST_DATABASE_URL="postgresql://dkat@127.0.0.1:5432/tdt_s3q_test" uv run pytest backend/tests/test_qualification_evidence_db.py -q` -> 5 passed in 6.83 s.
The disposable test DB is created+migrated with:
`dropdb -h 127.0.0.1 -U dkat --if-exists tdt_s3q_test; createdb -h 127.0.0.1 -U dkat tdt_s3q_test; DATABASE_URL=... DATABASE_DIRECT_URL=... uv run python -m alembic upgrade head`.
