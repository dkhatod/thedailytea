Next: manager decision — land/final5 moved (a 14th row `trial-report` landed there); merging this branch reds it by design
until one `WITNESSES` line names the artefact that would miss it. Pick the needle from that lane's own target, then rebase.
Lane: census-coverage · branch lane/census · base land/final5 @ 349711e62 · 2 commits
Before (probe /tmp/probe_before.py, base census, temp copy minus one row): 7 of 13 deletions GREEN — check-sizes,
spawn-pins, card, selftest-count, doc-citation-census, impact-fan-in, impact-selected-tests; 6 red via selftest.toml `row`.
After: `census` denominator is `WITNESSES` (13 rows: 6 `selftest.toml` row instruments + 7 text witnesses: Makefile target,
module line, or the pin table), each read before believed; plus a second independent denominator (every PROOFS function run by
some registered row), so a deletion reds even when the witness table lags. Both directions: unwitnessed row reds too.
Evidence: 13/13 params red by name (`pytest scripts/tests/test_tip_audit.py -k deleting` → 13 passed); reviewer's exact
deletion in the real tree → 2 red, `census spawn-pins …` + `census proof coverage … a_result_type_is_not_a_spawn`, exit 1,
tree restored byte-identical; shipped tree 43/43 · 0 red; knob-proofs 13/13 proved; selftest exit 0; ruff check/format clean.
