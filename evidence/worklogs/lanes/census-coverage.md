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

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-15T17:24:04-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "pytest scripts/tests/test_tip_audit.py -k deleting", "exit": 0, "why": "13 passed: all 13 params red by name"}
```
