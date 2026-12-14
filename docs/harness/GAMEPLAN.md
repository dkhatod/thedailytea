# The gameplan — five goals, one ordering, and what is deliberately not next

**Living document.** The todo list is the work items; this is the *order and the reason*. It changes when a measurement changes
it, and every change is dated. `HANDOFF-CURRENT.md` is the state; `MANAGER.md` is the rules; `DEVX-PLAN.md` is the metric tree.

## The five overarching goals (each has a number that says whether it is winning)

| # | goal | the number | today |
|---|---|---|---|
**G1 trustworthy green** | a green means the thing was measured, and a gate that cannot see says so | reds **0 open**; refusal tests on every parser; `NOT MEASURED` where blind | reds ledger landed · **16/16 mutants refuse** · `make selftest` 4 instruments · suite gates still lack a broken-parser test in CI |
**G2 incremental speed** | test what the change can break, in seconds | scoped gate **6–32 s** vs a suite **284 s**; impact closure p50 **0.9 %** of test files | `make gate`/`impact` measured (lane gate, not merge gate: recall unproven) · content-keyed cache designed (`INCREMENTAL.md`), not built |
**G3 data → decisions** | every claim carries its command; the bottleneck class becomes the next lane | blockers ranked `cost × lanes`; study `k of N`; value receipt per land | blockers 23 rows · **30-lane study** (Q1–Q5) · facts index 42 rows · value ledger **building** · lead time `NOT MEASURED` until claims survive |
**G4 autonomy with front-loaded alignment** | the night runs without the owner, and asking early is free | stalls while inactive **0**; interventions ≤ 1/lane; front-load ratio ≥ 60 % | one owner wait in 30 lanes (900 s) · ⅔ of questions were tool/procedure, not owner |
**G5 portable framework** | the next dev-x project needs an adapter, not a night | bootstrap **≤ 30 min** measured | kit being built (`kit/`, `devx init`) · 7 artefacts specified · placement rule (repo · harness · host) written |

## The ordering rule (why the queue is in this order)

```
1. LAND      → 2. UNBLOCK  → 3. MEASURE  → 4. RETIRE  → 5. PORT
```
**Land** because unlanded work has zero adoption by construction (71 commits once sat on 10 branches while lanes reported
instruments missing). **Unblock** because one arithmetic fact can hold three branches (a 12-line census margin did). **Measure**
because a land without a receipt is a changelog entry, not a dev-x gain. **Retire** because a harness that only grows is bloat with
good commit messages (the census ceiling only shrinks). **Port** last, because a kit extracted from an unproven system exports its
defects.

## Where the board is, right now

**Landing passes:** three passes landed **9 merges** (`land/queue3`, `queue4`), pass five running. Unlanded: `tables-shape-b` 27 ·
`impact-gate` 12 · `claims-gate` 7 · five branches at ~5 · `harness-audit` waiting on `census-split`'s revert recipe.
**Landing cadence is the weakest link:** 193 unlanded branches, oldest **53.6 days**. The rule exists; nothing enforces it (#43).

**Running (9):** landing-5 · coverage-durable · selftest-env · reviews · tier-audit · cap-derive · beacon-rule · devx-kit ·
value-ledger.

## The next eight, in order, with the reason

1. **`landing-6`** — land `census-split` + restore the audit (revert + handover patch, both measured green) + `explain-split` +
   `selftest-wire`'s enforcement unit. *Unblocks the four branches the census margin held.*
2. **`ops`** — the unattended loop (`selftest` → land what is green → regenerate pages → refresh ledgers → `evidence/ops/<date>.md`).
   *This is G4's first real step: a night that runs without the owner.*
3. **`verified.jsonl`** (`INCREMENTAL.md`) — content keys → **false-skip rate** and the **flake detector** as one mechanism.
   *G2's next multiple; ship criterion is false skips ≤ 0.5 %, not “tests skipped”.*
4. **`mutation corpus`** — the impact gate's missing oracle: inject mutants at ~1 % of the closure, score recall. *Without it the
   impact gate can never become a merge gate, and `mutation` is also the flake oracle.*
5. **`age sweep`** (#43) — by age, not subject: 193 branches, oldest 53.6 d; land, rebase, or drop with proof. *The cadence rule
   needs teeth, and this is the one number that says the harness is drowning in its own work.*
6. **`status layer`** (#19) — reds + blockers + scorecard + value as one queryable surface with trends. *G3's page; the beta report
   reads it.*
7. **`PR stack`** (#10) — three PRs, each body pasting `selftest` + its paired numbers + its value receipt. *The integration proof
   the repo has never had.*
8. **`product pass`** — cover hierarchy, foot slack, the beacon decision's consequences. *Deliberately after the harness: a 1.34 s
   cover read is what makes the next art ruling affordable.*

## What is deliberately not next, and why

- **More instruments.** We have 65 targets and a deletion queue of 23; the next audit shrinks the census, it does not grow it.
- **A merge-level impact gate** until the mutation corpus proves recall ≥ 90 % at ≤ 25 % of the suite.
- **A second rendering stack, a daemon, a scheduler.** Kernel locks, one renderer, one page per question.
- **Migrating `recon/` and `briefs/` into the repo** — they are working evidence and per-lane commissions (PLACEMENT test 2).
- **Raising a ceiling** to land a branch: split the file, or name the debt with an expiry.

## The three things that would change this plan

1. **`make life` shows lead time still `NOT MEASURED` after claims survive a week** → the claim hook is wrong, not the data.
2. **The value ledger's `NO METRIC` bucket exceeds half the lands** → we are building what we can measure, not what helps; the next
   move is retirement, not a new lane.
3. **Bootstrap exceeds 30 min in the kit's acceptance test** → the kit is a document, not a framework; port last becomes port never.
