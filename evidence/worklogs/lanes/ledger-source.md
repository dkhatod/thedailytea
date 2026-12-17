# Lane `ledger-source` — `source: red|review`, and the 28 rows the brief thought were seven

**Where I started.** `scripts/tests/test_reds.py::test_the_committed_ledger_is_itself_well_formed`
red on `reds-raw-reasons-plain-check-true`, `scripts/reds.py` (462 lines) and the ledger (56 rows).
The brief's premise was right about the family and wrong about the count: it said seven rows carry
no `test`, and the ledger carries 28 that no test reports. I counted before building.

**The recon that paid.** `git grep` + a 20-line reader over `evidence/reds.jsonl` split the 56 rows
into 28 test-reported and 28 review-sourced. The 28 are three different shims for one absence:

| shape | rows | example |
|---|---|---|
| `test: ""` | 7 | `reds-raw-reasons-*` |
| invented name | 13 | `test: "review code-2: <id>"`, `suite: "static"` |
| a word in the test slot | 8 | `test: "none"` (3), `test: "make verdict"`, `test: "<file> (static: …)"`, 3 process rule names |

Every one of them passed `row["test"] and row["suite"] and row["cause"]`. That is the whole finding:
a non-empty check cannot tell a statement from a fig leaf, and the brief's count was the fig leaf.

**The recon that did not pay.** I spent ~8 minutes building a "does the named test exist" checker
(`def <name>` over every tracked `.py`) to find more review rows. It reported 36 of 56 as NO-TEST,
including rows whose tests are real but renamed, class methods or aspirational ("this is the test
that would catch it"). That is a second question -- *does the ledger name a live test* — and it needs
pytest's collection, not a grep. Dropped it; `source` is about who reports a row, not whether the
report still exists. Cost: 8 min, no code kept.

**Dead end, price paid.** A first version of the summary put the source column straight after owner
with no space: a 26-char owner glued to it (`ownerreview`), and the test asserting column alignment
caught it (one edit, 4 min). The alignment test itself had to change: an owner wider than its 22-char
column floods, so cells after it cannot be index-compared — assert their order and content instead.

**Where I waited.** Nowhere for a human. The printer refuses a dirty tree, so the `--from` proof ran
after the data commit (the brief's warning was right and cost nothing this time).

**The one deletion I believe in.** `suite: "static"`, `suite: "make"`, `suite: "process"`,
`test: "none"` — five pretend-suites and 13 invented test names. The ledger now names no test for a
row no test reports, and `found_by` names the review and the gate that does. The gate information
that lived in the `test` slot survives in `found_by` ("`make verdict` on a tree with no recorded lake
row"), so nothing was lost by deleting the lie.

**Three lines for the next lane.**
- 28 review rows now exist; a new review finding is `source: review` + `found_by`, never a test name.
- `reds.shape()` is the one rule; add a case there, not in the test.
- `evidence/facts.jsonl` counts `scripts/tests` test functions (+5 here); `make facts ARGS=--check`
  was already stale (row `facts-ledger-is-stale-at-the-integration-head`) and is now stale by 5 more.

**Estimates.** 10 min from the brief to the first red commit (50618c2ac at 13:34:04) and 10 more to
green (3ca832fce at 13:44:12), four commits, from `git log --date=format:%H:%M:%S` (`evidenced`).
The brief budgeted 30 min; the overrun is the 28-row reclassification it sized at 7 (`evidenced` by
the table above, not estimated).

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
{"t": "2026-12-15T13:45:59-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "pytest scripts/tests/test_reds.py::test_the_committed_ledger_is_itself_well_formed", "exit": 1, "why": "red first: 28 review rows carried shims in the test slot"}
```
