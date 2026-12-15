# rev-data-2 — do the numbers measure what they say?

**Status: WIP scaffold, committed at minute ~9 so a death costs a relaunch.** Every number below is
from a command run on `6d503521b`; the sections fill in as they are measured.

## The brief is stale in five places (measured, not asserted)

| brief says | this tree says | command |
|---|---|---|
| `evidence/reviews.jsonl` 39 rows | `make reviews` → **20 row(s) · 16 counted · 4 quarantined** | `make reviews` |
| `evidence/reds.jsonl` 20 rows | **43 lines** in the ledger | `wc -l evidence/reds.jsonl` |
| lead time `excluded 36` | **excluded: 49** (no claim 34 · no green 15) | `make life` |
| change-failure `1/15 = 7 % … unknown 3` | **1/40 = 2 %** (gate 6 · lake 34 · unknown 0) | `make life` |
| `56 unattributed merges` | **57 unattributed of 124 merges** | `make life` |
| subject `make value` / `evidence/value.jsonl` | **neither exists on this base** | `make value` → exit 2 |

`timeout` is not installed on this machine (`timeout: command not found`); bounds are the tool's own.

## Pending

- `make life`: exclusions, the append side-effect outside the worktree, the `--json` cut.
- `claims.jsonl`: Brier over n=11, quarantine.
- `make reviews`: `SELF-DISCHARGE`.
- receipts `workers`/`njobs`/`children_peak`.
- `evidence/trial/control.jsonl`.
- One deliberate lie per instrument.
