# STATE — lane/view-failures

**Next command:** implement `failures` in `scripts/view.py` (escapes page + reds ledger rows), then
`perl -e 'alarm shift; exec @ARGV' 120 .venv/bin/python -m pytest scripts/tests/test_view_failures.py scripts/tests/test_view.py -q`.

**Open question:** none blocking — view-verb was not landed on land/final5, so this branch merges
lane/view-verb (shared commits) on top of land/final5 and adds the `failures` view.

**Last thing that worked:** red test run before the view exists — 6 failed / 25 passed / 1 skipped
(80 s) on `scripts/tests/test_view_failures.py scripts/tests/test_view.py`.
