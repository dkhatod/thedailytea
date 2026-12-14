# STATE — lane/upkeep

**Status: done, awaiting the lander.** `make upkeep` (+ `--json`) shipped on `lane/upkeep`.

**Last command that worked:** `make upkeep ARGS="--top 10"` (page, formula line 2, decomposition);
`uv run pytest scripts/tests/test_upkeep.py -q` 16 passed; `static_delta --base 1084f1eaa` PASS;
`check_sizes --changed 1084f1eaa` 0 over; `make explain` 0 unclassified.

**What a successor must know**
- The live lake has 0 `run_blobs` rows and 2 vitest coverage runs, so `contact` is `unknown` for
  every module; the page prints `AUDIT FIRST` candidates with last-touch dates instead of orphans.
  The day a pytest run records blobs the same page answers `3 tests` / `none` with no edit.
- Fill divides by the **ceiling** (700/1900), not `size_budgets.json`: 1 387 of 1 526 modules are
  recorded at budget == lines (the ratchet). A `*` marks a file pinned at today's size.
- `scripts/explain_targets.py` is at 92 % of its budget (497/537): the next classification splits it.
- Report: `harness-local/agent-workflow/evidence/upkeep/REPORT.md`; work log beside it.

**Open question for the lander:** whether `make upkeep` belongs in `verify-commit`'s row list. It
costs ~4 s and is a reader, not a gate, so I left it out.
