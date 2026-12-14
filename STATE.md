# STATE — lane/rg-fallback

**Next command:** integrate `harness/core/search.py` into `harness/core/selftest.py` (`_grep`, `render`,
`Report.exit_code`), then the three-way proof under a stripped PATH.

**Last thing that worked:** `uv run pytest harness/tests/test_search.py -q` → 15 passed. Resolver lands
three branches (rg → git grep --untracked → bounded python walk) and refuses with `Unreadable`.

**Open question:** whether `make selftest` needs a whole-page NOT MEASURED pre-flight, or the per-row
`Unreadable` → `Report.unmeasured` → exit 2 path is enough (it is, when the walk can answer).

**Not committed yet:** selftest integration.
