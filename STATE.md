# STATE — lane/review-verdict

**Base:** `fbd312df5` (`origin/land/final5`; rebased from `cb5ccbd8b` onto the moved base).
**HEAD:** see `git log -1`. **Unpushed.**

**Next command:** nothing owed; pins re-derived, walls refreshed and tip-audit run on the rebased tip.

    make tip-audit ARGS=--require-tip

**Pass 3 (16 Dec), rebase onto moved `land/final5` `fbd312df5`.**

- Rebased cleanly onto `fbd312df5` (the census commit dropped as already upstream);
  `test_script_cli_imports.py` EXPECTED = **169** measured at the merged tree (`scripts/*.py` minus
  `__init__.py`: 168 landed + `review_verdict.py`).
- `uv run python scripts/rederive.py` at the merged tree: reachable live 290→**291**;
  census tip-audit 44→**45**, records 7→**8**; report re-derived at the clean tip.

**Pass 2 (16 Dec), two blind-review gaps closed.**

- `docs/harness/REVIEW.md` flow table: the `before a land` cell now requires
  `scripts/review_verdict.py --check <verdict.json>` exiting 0 (landable verdict, `blockers: []`,
  and a recorded gap for `trustworthy with the stated gap`), and says exit ≠ 0 refuses the landing.
  The verdict-file shape names the optional `gap` string key (separate from `could_not_check`:
  a named limitation need not be a check that could not run).
- `scripts/review_verdict.py`: `trustworthy with the stated gap` refuses with
  `UNSTATED GAP: verdict trustworthy with the stated gap needs could_not_check or gap non-empty`
  (exit 1) unless `could_not_check` is non-empty or `gap` is a non-empty string; plain
  `trustworthy` needs no gap. `gap` must be a string if present.
- `scripts/tests/test_review_verdict.py`: three new cases — gapful with no gap / whitespace `gap`
  refused (parametrized, red-before: 2 failed / 18 passed), plain `trustworthy` with empty
  `could_not_check` accepted, gapful with a `gap` string accepted. Green: 20 passed.
- Rebase onto `cb5ccbd8b` resolved `test_script_cli_imports.py` (EXPECTED 168→169 for
  `scripts/review_verdict.py`); rederive moved reachable live 289→290; walls refreshed at the tip.

**Open question:** none.
