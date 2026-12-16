# STATE — lane/defect-classes

**Base:** `522b01138` (`origin/land/final5`).
**HEAD:** see `git log -1`. **Unpushed.**

**Next command:** nothing owed; run owned checks and `make tip-audit ARGS=--require-tip`.

## What exists

- `scripts/defect_classes.json` — 4 pilot class rows:
  `{class, finding, guard, since, owner}` (cost-signal-lost, env-claim-false,
  missing-provenance, census-stale-after-merge).
- `scripts/tests/test_defect_classes.py` — `class_problems()` + 7 tests: rows have all fields,
  guard nodeid names a real unskipped test, all guards run green, plus falsifiers
  (missing guard / names no test / skipped guard / duplicate class / empty or bad JSON).
- `docs/harness/REVIEW.md` — the rule: a review follow-up that is a class gets a defect row; a
  one-off stays in `FOLLOWUPS.md`; flow table row `on a review follow-up`.

## Open question

- Whether the manager should migrate the older class rows (walk-half-fixed, pin-stale) into the
  file — the pilot is 4 by brief.
