# STATE — lane/quick-verdict

**Next command:** `make quick` real run → classify with `ops_types.status_of` (expect red, 2 reds).

**Open question:** whether the worklog's 3-red figures should be dropped or dated (dated, in progress).

**Last thing that worked:** `pytest harness/tests/test_ops.py scripts/tests/test_quick.py scripts/tests/test_quick_row.py -q`
→ 84 passed. `status_of` now reads the page's verdict line (LAW §57); a crash prints `broken`.
