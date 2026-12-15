# STATE — cost-git

**Next command:** write `harness/cost/{__init__,git,render}.py` + `scripts/lane_cost.py`, then
`.venv/bin/python -m pytest harness/tests/test_lane_cost.py -q`.

**Open question (for the manager):** the brief names `make cost` and `scripts/cost.py`; both are
taken by the tracked pytest-pricing tool (`scripts/explain_non_gates.py:128`,
`harness/selftest.toml:263`, `docs/harness/HEAD.md` kit). Built as `make lane-cost` /
`scripts/lane_cost.py` instead; `make cost` untouched. Reversal is a rename of one file + one
target + three registry rows.

**Last thing that worked:** red captured — `pytest harness/tests/test_lane_cost.py` rc=2,
`ModuleNotFoundError: No module named 'harness.cost'`, 823 B log at /tmp/red1.log.

**Facts measured:** 399 `refs/heads/lane/*` + 16 `origin/lane/*` in this clone; `origin/main` and
`main` both 2026-12-12, `origin/land/final5` 2026-12-15. `git log --format --numstat --summary`
combines in ONE call (verified in /tmp probe).
