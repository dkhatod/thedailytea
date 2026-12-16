# STATE — lane/test-taxonomy-subset

**Base:** `b88af8a04` (`origin/land/final5`) · **Branch:** `lane/test-taxonomy-subset` in `/tmp/wt-tts`.
**Change:** kill-set subset/twin is no longer a `redundant` warrant; only a body-identical twin is.
The 146 kill-set-shadow rows are `unproven` with a candidate lead in `unseen`; queue re-derived
**414 = 0 redundant + 414 unproven**, pin **414 → 414**.

**Next command:** `git log --oneline -1 && make test-taxonomy ARGS=--check`.

## What exists

- `scripts/test_redundancy.py` (new): `body_signatures` (canonical AST body + identical helper
  digests) and `redundancy` (body-identical twin warrant; kill-set shadow as candidate lead only).
- `scripts/test_value.py` imports both; `body_signatures` wired through `build_rows`/`_classify`.
- Queue re-derived at `harness/report/test-taxonomy-queue.json`: 414 rows = 0 redundant +
  414 unproven; weak_evidence 200; cuts 414/214/83/19; 233 priced; collection 9 224 nodeids.
- Docs: `docs/test-value.md`, `docs/test-taxonomy.md`, projection §3 rows; PINNED reason in
  `scripts/test_taxonomy.py`; `docs/projection-layer-design.md` line counts; re-derived
  `evidence/projection/census.json`, `scripts/reachable_pins.json`, EXPECTED 169.
- Worklog: `evidence/worklogs/lanes/test-taxonomy-subset.md`.

## Verified at the pre-commit tree

- Owning tests: 69 passed (`test_taxonomy`, `test_test_value`, `test_value_report`,
  `test_script_cli_imports`) + projection census 6.
- `make verify-changed BASE=b88af8a04` 81 passed.
- `static_delta --base b88af8a04` PASS; `check_sizes --changed b88af8a04` 0 over.
- Ruff/format/pyrefly clean.

## Open

- Run `rederive.py`, `tip-audit --require-tip` after the commit, then amend/follow-up only if a
  wall stamp moved (walls-refresh only if a wall input moved).
