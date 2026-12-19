# Are the agents using what we build? A reflexivity audit, and the law behind it

**TL;DR:** mostly no — an instrument is unused for three structural reasons: **presence** (it is not on the lane's base),
**naming** (no command prints the verb at the moment of need) and **first-move cost**. Engineering quality buys only the
first. **No receipt can witness the four unguarded verbs** (`find` · `explain` · `cost` · `verdict`), so today's adoption
number is a lane's self-report, and `make lanes` prints `match: log only — not corroborated` for it. The law is `adoption = presence in the
base × naming at the moment of need × the lane's first-move cost`; the protocol, the four cells and the ship metric follow.

**The question, asked plainly:** every instrument we built was built *by* an agent, and the agents that come next are supposed to
use it. Are they? The honest answer tonight is **mostly no — and for three boring, structural reasons** that are the same law every
product meets.

## What the record says (work log §10, 107 rows in 22 of 41 logs)

| verb | `not_known` | `not_needed` | `blocked` | `wrong_shape` | reading |
|---|---|---|---|---|---|
`make find` (retired 18 Dec) | 4 | 9 | – | 2 | mostly **not needed**; the 4 `not_known` are **briefing** defects |
`make explain` | 3 | 7 | – | 1 | same shape |
`make cost` | 4 | 13 | – | – | the CPU question's tool, the most-skipped verb |
`make verdict` | 1 | 11 | – | **5** | a **specialist used wrong** (`wrong_shape` 5 = interface) |
`make lanes` | – | – | **3** | 2 | the one verb with real **blockers** — and still the most used |

**And the newest instruments have *zero* uses**, not because they are bad: `facts`, `deadends`, `upkeep`, `life`, `value`, `reviews`
are all **unlanded or hours old**, so a lane starting from a base does not have them.

## What a receipt can prove today — and it is not this table

`scripts/memguard.sh` records one row per **guarded** run, and the Makefile's `KIT_GUARD` guards
eight verbs: `law-check · quick · selftest · lanes · lane-start · log-lint · harness-docs ·
verify-fast`. The eighth is the **gate**, not a kit verb, and it was the biggest hole in this page's
denominator: `make verify-fast` wrote run dirs into the lake and **no row**, so a census over
`receipts.jsonl` read the gate as "nothing ran" (measured 15 Dec: 6 run dirs whose stage is
`verify-fast`, 0 rows naming it). The table
above is a different set — `find · explain · cost · verdict · lanes` — so the overlap is **one verb**.
The four this page argues about most answer in milliseconds and run under no guard, which means **no
receipt can ever witness them**: `MEMGUARD_KIT=find … sh scripts/memguard.sh … true` writes a row whose
`kit` says `find` and whose `cmd` is `true` — a label over nothing — and the counter reads only a row
whose `cmd` **invokes** the verb it claims, as a word an interpreter would run rather than text an
`echo` mentions. A receipt ranges over one thing only: the command the guard started.

**Every fraction this page can support is printed, with the population it divides by.** One lake
yields at least five defensible adoption rates -- of invocations, of sessions, of sessions with a
corroborated `kit`, of lanes that used the guard at all, and of any of those inside a stated window
-- and they differ by an order of magnitude (measured 16 Dec: **2 % of invocations**, **8 % of
sessions all-time**, **13 % of sessions in one 17-hour span** (15 Dec, 07:35Z–23:59Z), **21 % of
sessions with a receipt**, **38 % of sessions that used the guard**). Any one quoted alone is a claim about a
*self-selected* population: a session exists only where somebody already ran under the guard, so
none of these is a fleet rate. `make adoption` therefore names the population in its top line
("among the 34 sessions that used the guard at all, 7 of 34 (21%) — a self-selected population, not
a fleet") and prints the ladder under it.

**The lake is now auditable, and this page's denominator is stated with it.** `make adoption` prints
the fraction with its denominator for a stated window — sessions,
sessions with a corroborated guarded run, sessions that used a scoped command, and the **unparsed**
line count. The same fraction is computed a second time from `visibility.duckdb` as the
`receipt-adoption` report, from the verdict the ingest stored, so the raw record and its index are
compared rather than assumed equal. What that does **not** buy is the thing this page argues about:
the four unguarded verbs (`find`, `explain`, `cost`, `verdict`) still leave no row at all, so the
routed-first number stays a self-report. A better denominator over one verb is not adoption of five.

**Run it from a fresh clone: the lake is gitignored, so ship the sample.** `.cache/` is per-checkout
and ignored, so a fresh clone has no `receipts.jsonl`: `make adoption` exits **2** (`NOT MEASURED —
no readable receipts.jsonl at <clone>/.cache/tdt-visibility/runs/receipts.jsonl`) until something
ran under `scripts/memguard.sh`, and absence is never `0 of 0`. The window flags are
`ADOPTION_ARGS="--since 2026-12-15T00:00:00Z --until 2026-12-16T23:59:59Z"` (ISO-8601 UTC, both
bounds; a bad or reversed bound is exit 2), the lever is `VISIBILITY_HOME` — the runs root, whose
`receipts.jsonl` is the lake, deliberately not `TDT_VISIBILITY_HOME` — and
`evidence/adoption-sample/receipts.jsonl` is a committed **synthetic** lake (invented lanes,
placeholder hashes) for reproducing the page without a real one:

```sh
VISIBILITY_HOME=evidence/adoption-sample make adoption ADOPTION_ARGS="--since 2026-12-15T00:00:00Z --until 2026-12-16T23:59:59Z"
```

That prints `adoption: 1 of 3 sessions used a scoped command (33%)`, all four fractions with their
denominators, exit 0. The sample is a fixture, not a fleet number; the real lake is the one the
guard wrote.

**The trial's measure is therefore not yet instrumented.** `make lanes` prints `match: log+receipt`
(the lane's `## LOG` names it **and** the guard's row carries a `cmd` that invokes it — the same lane
typed both, so this is agreement, not independence), `match: log only` (the log claims it, no
corroborated receipt arrived — one inserted `derived` row used to buy a `yes` here) and
`match: log only — not corroborated` (no guard, so the second row cannot exist). A lane routed to
`find` or `verdict` — most of them — can only ever score the last.

**The denominator is the point.** On 15 Dec, `git show cdeefdeb0:Makefile | grep -c KIT_GUARD` → **0**:
no lane on any base could emit a kit row before the guard landed. 100 of the lake's 115 rows predate
the field, and 13 of the 14 kit rows are one lane — the one that built the recorder. A count over that
lake measures an author, not a fleet, so `harness/scorecard/facts.py` prints `adoption: NOT
MEASURABLE until 3 lanes run a guarded verb` and every number it does print carries the split.

> **What it still cannot measure, in one sentence:** a receipt proves that a verb *ran*, never that it
> was *needed* — and four of the five verbs this page scores have no guard, so today the routed-first
> number is a lane's self-report, not a measurement.

## The three mechanisms (in order of how much they explain)

1. **Presence** — a tool that is not on a lane's base **cannot** be used by that base. With **193 unlanded branches** and five
   landing passes still behind, this is the dominant term. *Unlanded work has zero adoption by construction* — the rule we wrote for
   branches applies equally to tools.
2. **Naming** — `not_known` is 4+3+4 across `find`/`explain`/`cost`: lanes did not know the verb existed. The **claim kit** is the one
   command **4 of 4** lanes run, and it still does not print the verbs.
3. **Inertia** — even knowing, a lane greps because grep is the habit. `not_needed` is often *correct* (a specialist does not fit
   every job), so we must not read it as failure: **`not_needed` is the healthy value; `not_known` and `wrong_shape` are the defects.**

## The abstract law

**A harness instrument is a product, and its users are agents — so it obeys product adoption law, not engineering law:**

> adoption = presence in the base × naming at the moment of need × the lane's first-move cost

We have been building as if engineering quality were sufficient (and it *is* sufficient for **presence** — a landed tool is used:
`explain`, `sizes`, `static_delta`, `lanes` are used every hour). The gap is **naming at the moment of need** and **the first move**.

## The reflexivity test we have never run

**Do the builders use a prior instrument to verify their own work?** Three times tonight the answer was *no, and they paid it*:
- the `facts` lane wrote a brief citing **five paths that did not exist** — the exact `path_absent` class it was fixing;
- the `deadends` lane discovered its own **stale rows** only because its tool had a `STALE` refusal;
- `selftest-wire`'s enforcement test was **green on its own comment** until it ran the falsifier.

**That is the reflexivity deficit, stated precisely:** the builder validates with the tool it is building, not with the tool that
already exists. The fix is a rule, not a culture: **before reporting, run one prior instrument against your own output** — `make fact`
on every path you cite, `make search` on the problem you solved, `make reviews --check` on the review you wrote.

## The protocol (cheap, measurable, three parts)

1. **Dogfood gate** — a new instrument is landed with a **named outside lane** that will use it on real work within 24 h. Not the
   builder. The builder's use proves it runs; an outsider's use proves it is *usable*.
2. **Name it at the moment of need** — the **claim kit** prints the verbs for the lane's class (it is the one command every lane
   runs). One line, three verbs, chosen by what the lane claimed.
3. **Ship metric = `adoption within 3 lanes`** — of the next three lanes after a landing, how many used the new instrument at least
   once? `0 of 3` is not a failure of the instrument; it is a failure of naming or presence, and the record says which.

**And the honest target:** we are not trying to raise `make search` from 4 to 40. We are trying to make sure that when a lane needs
*the answer the concept ledger holds*, it does not pay 53 KB to re-derive it. **Adoption of the right verb at the right moment** — that is the
number, and it is measurable per lane class.

## The four cells, not two (owner's refinement): unused is a defect only in one of them

|  | **needed** | **not needed** |
|---|---|---|
**used** | **efficient** — the target state | **vagueness** — the agent did not know what the product is for; it used a verb to look busy or because a checklist said so |
**not used** | **defect** — `not_known` (naming) or `blocked` (interface) | **fine** — `not_needed`, the healthy majority (54 of 107 rows) |

**So the ordering of the metrics is: efficiency first, quantity second.** Quantity (how many lanes use a verb) is the *workflow*
number; efficiency (the verb was used **when** it was needed, and not otherwise) is the *product* number. A harness can win on
quantity while losing on efficiency — 40 uses of `make cost` on trivial commands is worse than 4 correct ones.

**How `vagueness` becomes measurable without asking anyone:**
1. **Unreferenced use** — a verb ran and its output is never cited again in the lane's report, work log or next command. Cheap to
   compute from the `LOG` block + the report: `invoked: 3 · referenced: 1` → 2 vagueness candidates.
2. **Empty-result use** — the query returned nothing (`0 concepts`, `no fact with that id`) and the lane re-derived the answer by hand
   anyway. That is a **naming** failure wearing an efficiency costume.
3. **Checklist use** — the verb appears in `§10` as `not_needed` **and** in the `LOG` as run. The lane said it did not need it and ran
   it. That contradiction is the cleanest single signal, and it is already in the record.

**Ship metric, restated:** not “N lanes used it”, but **`efficient uses ÷ (efficient + vagueness)`** per verb. A verb whose uses are
mostly unreferenced is a worse product than one nobody runs, because it spends attention without changing a decision.
