# STATE — lane lane/product-facts-red

Fixing the CI-blocking `test_product_facts.py` red on `origin/land/final5` @ `8ed86c438`:
`harness/bin/tdt_test_visibility` measured **99** vs pin **96** (core 48, bin top level 2 unchanged).
Worktree `/tmp/wt-pfr`; branch `lane/product-facts-red`;
worklog `evidence/worklogs/lanes/product-facts-red.md`.

## The three facts (found by counting, not guessing)

`selector_closure.py` went 6 -> 9 PRODUCT_FACT occurrences between `480625e49` and `c0ca5ef29`
(lane `lane/blind-selection-edges-pass2`, commits `fad2a7933`/`ab9dbecf1`). The +3:

- `selector_closure.py:147` — `` `evidence/projection/census.json` `` -> reworded to
  `(a projection's \`census.json\`, say)` (removes the `evidence/` path fact).
- `selector_closure.py:148` — `` `scripts/impact.py` `` -> reworded to `the impact graph`.
- `selector_closure.py:164` — `` `scripts/tests/test_blind_inventory.py` `` -> reworded to
  `the blind-inventory pinning test`.

Rewording is the honest form: these are docstring illustrations of the data seam
(`[[visibility.data_edges]]` in `harness/harness.toml`), not runtime paths to read from data, and
no pin moved (96 stays).

## Last thing that worked

`uv run pytest harness/tests/test_product_facts.py -q` -> 2 passed after the reword
(counts 48 / 2 / 96). Mutation proof pending: restore one literal -> red.

## Next command

Mutation proof, then `uv run pytest harness/tests -q` (full file set, ~250 s, alone),
`make verify-changed BASE=8ed86c438`, `check_sizes --changed`, static delta `--base 8ed86c438`,
`make rederive`, `make tip-audit`, commit, worklog.
