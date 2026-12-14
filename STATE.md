# lane/lifecycle — STATE

**Next command:** `uv run pytest harness/tests/test_life.py -q` (tests are not written yet)
**Open question:** none blocking. `make life` renders; `events.jsonl` lives at
`<shared checkout>/.cache/tdt-visibility/events.jsonl` (beside the lake, never inside the pruned
run dirs).
**Last thing that worked:** `uv run python scripts/life.py` at 2026-12-14 15:10 local appended 43
events and printed the page in 0.64 s — cut `sha256 11a9a37a…` · 15678 B.
The honest answers tonight: lead time `NOT MEASURED (n 0 · no claim 16)` (the ledger pruned the 5
landed lanes' claims), change-failure `NOT MEASURED (0 of 5 attributed landings covered)`,
wip 190 unlanded branches (oldest 53.6 d), 32 of 32 lane lifecycles partial.
**Still to do:** tests, `make life` target, `explain_targets` NonGate entry, docs page, worklog.
