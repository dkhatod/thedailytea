# STATE — lane/quick-verdict (off `lane/quick-fixes` @ `3c04229cf`)

**Branch:** `lane/quick-verdict`, worktree `/tmp/wt-qv`.
**The prior state page** (lane/quick-honest, 166 lines) is `git show 3c04229cf:STATE.md`; it is not
restated here because the changes it describes are in the tree it left.

## What changed

`ops_types.status_of` classifies by the **page's verdict line** (LAW-QUEUE 57), not by the exit code
and not by a 300-character cut of `tail(4)`: every failed recipe makes `make` exit 2, and the real
`quick` page's footer is 263 of those 300 bytes. The words after the dash now decide — `red`,
`unmeasurable` / `could not be measured`, `broken` — with `N red(s)` as corroboration and detail.

A crash inside `quick` used to print a traceback and no verdict: through `make` it read NOT MEASURED,
directly it read `red` on its own traceback. `quick.run_main` now prints
`quick: exit 2 — broken: <exception>` on stdout (traceback stays on stderr), and `ops` **halts** on
`broken` whatever the step's `hard` flag says.

## Measured here (this box, 2026-12-15)

- real `make quick BASE=cdeefdeb0`: 24 lines, footer 263 B, `quick: exit 1 — red, 2 red(s)`; the old
  reader read `red` with **8 characters of slack** and flipped to NOT MEASURED at footer +9.
- same captured page, footer +40: old `NOT MEASURED` → new `red`.
- deliberate `RuntimeError` through `make`: old `NOT MEASURED` → new `broken`; `make quick` rc 2 both.
- `pytest harness/tests/test_ops.py scripts/tests/test_{quick,quick_row,concepts}.py -q` → 126
  passed, plus 1 pre-existing failure (`test_law_check`: `LAW-QUEUE.md` is gitignored and absent in a
  worktree — reproduced at `3c04229cf` in a clean worktree).
- `static_delta --base 3c04229cf` PASS · `check_sizes --changed --base 3c04229cf`: 0 over budget.

## Next command / open question

- **Next:** nothing required. If `scripts/quick.py` must grow (692/700, 8 lines left), split
  `stage_shape` into `scripts/quick_shape.py` — the seam `quick_affected.py` already proves.
- **Open:** the `base … · exit N — …` pattern in `ops_types.VERDICT_LINES` has no printer on this
  tree; it is kept because a sibling lane owns the Makefile legend and may add that shape. Delete it
  if nothing has by the next look.
