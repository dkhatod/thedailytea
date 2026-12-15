NEXT: baseline measured; 3 over budget. Now shrink per file.

# size-truth — worklog

lane: lane/size-truth from land/final5 (778b131cc)
BASE MEASURED: make check-sizes -> 1901 files, 1643 budgets, 3 over budget, 31 over ceiling (exit 1)
  backend/app/curated/flow/pieces.py 701/694
  harness/bin/tdt_test_visibility/cli.py 555/550
  harness/tests/test_selftest.py 715/700 (NO budget row: fails as growth, not debt)
  scripts/tests/test_tool_inventory.py 205/205 (100%)
--changed on this clean tree: green (vacuous: nothing changed) exit 0
