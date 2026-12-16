# STATE — lane/knob-rename

**Base:** `origin/land/final5` `97479997c` (fetched at pass 2; lane rebased onto it).
**Branch:** `lane/knob-rename`. **Unpushed, unmerged.**

## Done

- Renamed `knob` -> `parameter` in living code, docs, Makefile, tests, census and stamps;
  historical records (`docs/adr/*`, `docs/archive/*`, `evidence/worklogs/*`, `evidence/reds.jsonl`)
  left as written.
- Lake schema (pass 2): `SCHEMA_VERSION` 3 renames `env_snapshots.knobs` to `parameters`.
  `schema.apply_column_renames` guards a `RENAME COLUMN` on `information_schema` and runs on every
  writable connect, so an existing v2 lake migrates in place; federation maps an old source's
  `knobs` into `parameters`; the ingest INSERT names `parameters`; reads never migrate (delete the
  lake and `make visibility-ingest` to rebuild). v2-lake regression tests: migration + ingest +
  report reader + merge, red-before and green-after.
- Rebased onto `origin/land/final5` `97479997c` (6 commits conflicted; 10 files resolved: the
  rename re-applied, generated census/report/stamps re-derived at the merged tree).
- `scripts/rederive.py` clean; walls re-read at the rebased tip; `report.py --check` green;
  `tip-audit --require-tip` 60/60 clean at `dac9ddbb8`.
- Lake suite 543 passed / 1 skipped; rename spot tests 167 passed; parity trio 76 passed;
  `check_sizes --changed land/final5` 0 over budget; ruff check/format 0; pyrefly 0.

**Next command:** none owed; branch tip is ahead of `origin/land/final5` and ready for review.
