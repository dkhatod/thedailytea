# STATE — lane/defect-classes

**Base:** `42680a27b` (`origin/land/final5`; rebased in pass 2).
**HEAD:** see `git log -1`. **Unpushed.**

**Next command:** nothing owed; `make tip-audit ARGS=--require-tip` after the stamp refresh commit.

## What exists

- `scripts/defect_classes.json` — 4 pilot class rows:
  `{class, finding, guard, since, owner}` (cost-signal-lost, env-claim-false,
  missing-provenance, census-stale-after-merge), plus `measured: {at, base}`.
- `scripts/tests/test_defect_classes.py` — `class_problems()` + 9 tests: rows have all fields,
  ISO `since`, `measured` present, guard nodeid names a real unskipped test, all guards run
  green, plus falsifiers (missing guard / names no test / skipped guard / duplicate class /
  missing or malformed measured / bad since / empty or bad JSON).
- `scripts/review_verdict.py` — class-marker rule: each follow-up carries exactly one of
  `class: <name>` (must have a row in `scripts/defect_classes.json`, else `--check` exits 1
  `CLASS WITHOUT A ROW`) or `one-off: <why>`; `docs/harness/REVIEW.md` owns the convention and
  restored its "The lander runs …" paragraph.
- `evidence/projection/census.json` + `docs/projection-layer-design.md` §6 re-derived at the
  rebased tip (tip-audit 48/24/3/10/11; consumer sum 255).

## Open question

- Whether the manager should migrate the older class rows (walk-half-fixed, pin-stale) into the
  file — the pilot is 4 by brief.
