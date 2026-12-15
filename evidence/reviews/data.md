# rev-data-2 — do the numbers measure what they say?

Every number is from a command on `6d503521b`. The brief is **stale in six places and names two
subjects that do not exist here**.
| brief says | this base says | command |
|---|---|---|
| `reviews.jsonl` 39 rows | **20 rows**, 16 counted, 4 quarantined | `make reviews` |
| `reds.jsonl` 20 rows | **39 rows** | `grep -c '^{' evidence/reds.jsonl` |
| lead time `excluded 36` | **excluded 49** (no claim 34 · no green 15) | `make life` |
| change-failure `1/15 = 7 % … unknown 3` | **1/40 = 2 %** (gate 6 · lake 34 · unknown 0) | `make life` |
| `56 unattributed merges` | **57 of 124 merges** | `make life` |
| `make value` / `evidence/value.jsonl` | **neither exists** | `make value` → exit 2, no rule |
| receipts' `children_peak` / `kids p95` | **0 code hits** | `grep -rn children_peak --include=*.py` |

`scripts/value.py` lives on `lane/value-ledger` (`2d00ff461`, *"wip(lane)"*); `git branch -r
--contains 2d00ff461` is **empty**. `children_peak` is law-queue §62, and §63 already records §62's
modules are absent at `771f3ffac`. Two of six subjects measure nothing here.

## `make life` — the cut does not reproduce the page

Two runs one minute apart, same clone:

```
make life                    cut sha256 6dbecdc5… 44799 B · 107 events
  Lead time n 1 p50 1.18 h  excluded: 49 (no claim 34 · no green 15)
  Change-failure 1/40 covered = 2%  (gate 6 · lake 34 · unknown 0 · 47 landings in 30 d)
make life ARGS=--no-append   cut sha256 6dbecdc5… 44799 B · 117 events
  Lead time n 1 p50 1.18 h  excluded: 53 (no claim 36 · no green 17)
  Change-failure 1/47  unknown 7
```

**Identical cut, two denominators.** Deliberate, not a bug: `"Derive every time, append only when
allowed"` (`life.py:409`) — the page is computed from a *fresh derivation* of claims + `git log
--merges` + the lake, while `cut(path)` hashes the **appended cache file**, which the page never read.
The one artefact the standard leans on can be reproduced without reproducing the number; the page
also prints a count taken before its own append (`107`) beside a cut taken after it (117 rows).

Bound 30 d, 1 clone, `→ 2026-12-15T02:20:09Z`. Refusal **good**: absent log → exit 2 `NOT MEASURED
(no events at …)`; a **0-byte** log → same; every `lane.green` deleted → `Lead time …: NOT MEASURED
(n 0 …)`, never `0.0 h`. Second reader: **none** — no test re-derives the p50 from the cut. Invoker
`make life`; **the page is a side effect**: it appended 10 rows to
`<clone>/.cache/tdt-visibility/events.jsonl`, outside the worktree, shared by every lane
(`life_sources.py:378` — intended), and `append()` has no lock. Revert test: `--no-append` is the
revert and it changes the numbers.

## `make reviews` — the only instrument green on an empty source

`SELF-DISCHARGE` works: `addressed` on a row **not** quarantined is a problem, so an independent
review cannot discharge its own finding — it must become a reds row (`reviews.py:290`). The hatch is
that `backfilled`/`author` rows *may* self-discharge, and 4 of 20 are quarantined, so a row that wants
to discharge itself first makes itself uncounted. Second reader: `moved()` — `--due` names a verdict
whose subject has commits after its sha (`STALE`). Absent ledger → exit 2.

## `claims` — refuses a bad row, guesses on an empty file

`--score`: 8 predictions, 3 judged, 5 open, **n 3 · hit 100 % · Brier 0.0117**, 1 backfilled row
printed `QUARANTINED — predicted after the fact`. Minimum-n is inconsistent: `capacity_report` and
`life` refuse p95 below `P95_MIN_N = 5`, while **`claims` scores a Brier at n=3** and then prints that
its own confidence "should not be trusted in a brief". Second reader: `_retro_fit` compares a claim's
`implements` paths to their last commit and **says when it is off** — `NOT MEASURED: the retro-fit
guard is inactive … not inside a git checkout`. Best refusal in the set. Blind: 5 open rows score at
expiry (2026-12-21), and `confidence` is self-reported, so a lane writing 0.5 bounds its worst case at
0.25 undetected at n=3.

## receipts `workers` / `njobs` / `children_peak`

92 lake rows in `.cache/tdt-visibility/runs/`: **`workers` 0/92, `children_peak` 0/92, `njobs`
7/92.** `make capacity-report` prints `—` (not `0`) for a class with no rows (`verify-full 0 —— —`)
and `ram (no cpu_s in these rows)` where a class cannot be priced — but there is **no `kids` column**.
The law's claim is false at this sha; the table still cannot price fleet width.

## `evidence/trial/control.jsonl` — a reproduced denominator, and no program reads it

16 rows, `first_move` reconciled three ways (`aggregate.json` → `{'routed': 4, 're-derived': 12,
'unknown': 0}`, `UTILIZATION.md`, `BETA.md:14`): control arm **4/16 = 25 %**, primary **1/16**.
Bound: 16 lanes of one pre-arm session, of ~77 lanes `make life` sees — **21 %**. Blind:
`aggregate.json` reproduces the **total** only; nothing re-derives a per-row `routed` cell, so one
mistyped cell turns 4/16 into 5/16 (31 %) and every check stays green. No `.py`, `.md` or `.toml`
reads it — only prose does. Invoker: `evidence/trial/DESIGN.md`, and there is no command.

## One deliberate lie per instrument — refused vs guessed

| instrument | lie | result | verdict |
|---|---|---|---|
| `make life` | **absent** log | `NOT MEASURED (no events at …)`, exit 2 | **refused** |
| `make life` | **0-byte** log | `NOT MEASURED`, exit 2 — but **0 bytes of stdout**: the refusal is on *stderr only*, so `wc -c` cannot tell it from a command that never ran | **refused, invisible on stdout** |
| `make life` | delete every `lane.green` | `Lead time …: NOT MEASURED (n 0 …)`; `0` never printed | **refused** |
| `make life` | every claim `ts` → `null` | `NOT MEASURED (n 0 · no claim 54)` — the bucket says **`no claim`** for a lane that *did* claim and has no time | **refused as a number, wrong as a cause** |
| `make life` | **torn final line** (writer killed mid-append) | 117 events reported for 118 lines, `grep -ic malformed\|skipped\|corrupt` → **0**, exit 0, cut still matches | **silently swallowed** — `read_events` skips a bad line and, contra its docstring, the page never counts it |
| `make reviews` | **present but empty** ledger | `0 row(s) · 0 problem(s)`, exit 0 | **guessed green** |
| `make reviews` | **absent** ledger | `exit 2 — the ledger could not be read` | **refused** |
| `claims` | **present but empty** register | `OVERALL 0 0 % 0.0000 (Brier: 0 = perfect …)`, exit 0, prose underneath saying "nothing resolved yet" | **guessed perfect** |
| `claims` | `confidence: null` | `✗ no-confidence (a prediction without a number cannot be scored)`, exit 1, plus `NOT MEASURED: the retro-fit guard is inactive` | **refused, twice** |
| receipts | a class with 0 rows | `—` in every column, `unknown`/`ram` in the source column | **refused** |
| `control.jsonl` | drop a row | nothing runs, so nothing changes: 15 rows read exactly like 16 | **invisible** |

## A green that means nothing ran

**`make` erases the exit code the refusal lives in** (`make value` → 2, 49 B of stderr; every failed
recipe answers 2, which is why `scripts/instruments.py` runs the *module* — `make-masked`) and **a
refusal and a no-op both print 0 bytes on stdout**, so `wc -c` the log **and** check `$?`. No claim
here rests on a 0-byte log.

## The three findings

1. **A cut proves the bytes, not the number.** `make life` prints a fresh derivation beside the hash
   of a file it did not read; one sha256 yields `1/40 · unknown 0` and `1/47 · unknown 7`.
2. **Emptiness is unguarded where existence is guarded.** `life` and `capacity-report` refuse an
   absent *and* an empty source; `reviews` and `claims` refuse only the absent one and return a green
   **0** for the empty one. One rule, applied twice in four.
3. **Three instruments, two minimum-n policies.** `P95_MIN_N = 5` in `life` and `capacity_report`;
   `claims` reports a Brier at n=3 and disowns it in prose.

Owners, expiries and refs are the `data2-*` rows in `evidence/reds.jsonl`. Of `subject_sha
6d503521b`; expires 2026-12-29.
