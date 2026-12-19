# `harness/scenarios/` — a labelled corpus, so an instrument's judgement is a number

`scripts/sabotage.py` proves a **guard** can fail. This proves an **instrument** is *right*: of N
cases whose answer is known independently of the code under test, how many did it get, and how many
did it flag that do not matter.

    make scenarios                                  # the table; exit 1 below a floor
    make scenarios ARGS="--instrument impact"       # one instrument
    make scenarios ARGS="--keep /tmp/corpus"        # leave the trees and the labels for a reader

```
instrument     cases  recall  precision  fallback  floor                  verdict
doc-gates      18     1.00    1.00       —         c10 r1.00 p0.90        OK
impact         17     1.00    1.00       1.00      c10 r1.00 p0.90 f1.00  OK
spawn-counter  14     1.00    —          —         c10 r1.00              OK
scenarios: 49 cases · 2.4 s · every instrument at or above its floor
```

## Where it runs

`make selftest` (the nightly guards job) runs it as a registered instrument, and `make scenarios` is
the same command a person types. It is 2.4 s warm for those 49 cases -- fast enough to be a PR gate,
and not one yet: the reversal is a Gate entry in `scripts/explain_gates.py`, whose recorded budget is
948 lines against 861 today, plus one line in `verify-static`. The number is printed rather than
pretended.

## Why it exists, in three numbers from 15 December

- `impact` attributed **0 of 15** real commits, and nobody knew the rate.
- A spawn counter counted `subprocess.CompletedProcess` — what a spawn *returns* — as a spawn.
- A doc sweep silently never opened the repository root's pages.

Each was tested against inputs a lane happened to think of. A labelled corpus makes the miss a number.

## The shape

- **One generator** (`run.generate`) builds each case as a mutation of a known-good temp tree: a git
  repo for `impact` (the changed set is a question about a base revision), a page tree for the doc
  sweeps (`scrub` reads the index), a file for the counter. The mutation returns its own label, so
  the expected answer is derived from what was written rather than typed beside it.
- **A labels file per instrument** (`labels/<instrument>.jsonl` under the run's directory): one JSON
  row per case — the mutation, the view of the instrument, the expected answer. Written before the
  judgement and readable on its own; the runner reads it back from disk. `impact`'s rows may carry
  a second view, `caller`: what `verify-changed` *decides* about the selection the instrument printed
  (the shipped `select`, with a green stub runner), so an empty selection is labelled where it
  matters — the sentence a lane reads *and* the suite the gate runs.
- **One runner** (`run.py`): generates, judges, prints the table, exits non-zero below the floor.

Cases live in three modules, one per instrument: `cases_impact.py` (17), `cases_docs.py` (18, four
sweeps and two vocab *views* so "read the page and decided it is report-only" cannot hide as "never
opened it"), `cases_spawn.py` (14). `observe.py` is the adapter — it calls the shipped entry points
and reports what they said; it holds no verdict.

## The floors, and why these numbers

| instrument | cases | recall | precision | fallback | why |
|---|---|---|---|---|---|
| `impact` | ≥ 10 | 1.00 | 0.90 | 1.00 | a missed test hides a regression; scoping over a conftest, a deletion, a load site or an unimported file is worse than the slow suite. An extra selected test costs a run, not coverage. |
| `doc-gates` | ≥ 10 | 1.00 | 0.90 | — | a doc gate below 1.0 is *silent* — the corpus is the only place the miss can be seen. One false red in ten is a nuisance, never a lie. |
| `spawn-counter` | ≥ 10 | 1.00 | — | — | an integer answer has no ratio: off by one *is* the defect. No precision axis to invent. |

The `cases` floor is a ratchet: deleting adversarially inconvenient cases is a red, the same way the
counter's own allowlist may only shrink.

## Does the corpus bite?

Yes, and it was measured. Reintroduce the 15 Dec defect in
`harness/tests/test_primitive_duplication.py` — delete the `CompletedProcess` exclusion from
`raw_spawns` — and the runner goes red, naming the cases:

```
spawn-counter  14     0.86    —          —         r1.00              BELOW FLOOR
  RED spawn-counter/completedprocess-is-not-a-spawn: count 1 != 0
  RED spawn-counter/completedprocess-beside-a-real-spawn: count 2 != 1
scenarios: 47 cases · 2.2 s · 1 instrument(s) below floor: spawn-counter      (exit 1)
```

The same mutation on this tree's counter also caught the **other spelling** of that defect —
`from subprocess import CompletedProcess` — which the attribute-only exclusion did not cover; that
fix is committed with its red-first unit test.

## What this cannot see

A mutation not listed is not measured: the last line prints the case count so the gap is a number
rather than an impression. The corpus judges an instrument's answer on inputs this file can build;
it cannot prove an instrument right about a tree it was never shown, and it is a **floor** — recall
at the declared cases — never a ceiling.
