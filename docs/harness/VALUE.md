# Every land must name the number it intends to move — and be checked later

**The gap the owner named.** A landing pack proves **function** (it works, it's green, it's parity-checked). Nothing proves
**assistance** (dev-x got better). We have landed ~15 branches tonight and can quote a measured delta for maybe four of them. That
is how a harness becomes bloat with a changelog.

## The per-land receipt — `locals` (append-only, one row per merge)

```json
{"merge":"8eae9a4f1","branch":"lane/no-compat","makes_cheap":"finding a stale path",
 "metric":"stale-path references","before":163,"after":0,"evidence":"commit 7135c8dfc msg",
 "reader":"make harness-docs","review_at":"2027-01-15","claim":null}
```

Fields, all required: **`makes_cheap`** (one sentence, the decision it speeds) · **`metric`** (a named number) · **`before`/`after`**
(or both `null` + `predicted` + the review date) · **`evidence`** (commit, run id, or report line) · **`reader`** (who consumes it) ·
**`review_at`**. A land that cannot fill `metric` gets `metric: null` and **that is the finding** — it is the land most likely to be
bloat.

## `make value` (planned, not built) — the honest scoreboard, three buckets

```
value: 15 lands · 5 with a measured delta · 4 with a predicted delta (review 2027-01-15) · 6 with no metric
  MEASURED  no-compat      stale-path refs 163 → 0        evidence: 7135c8dfc
  MEASURED  harness-audit  make targets 59 → 58 (−913 lines)  evidence: 23 files +278/−749
  MEASURED  gate-refusal   16 of 16 mutants now exit 2     evidence: mutation-table.txt
  MEASURED  tables-port    68 blocks → 1 table (883 px)    evidence: measure run
  MEASURED  friction-fixes 5 before/after pairs            evidence: REPORT.md
  PREDICTED pytest-receipts  lane-attributed receipts 2/87 → N  review 2027-01-15
  NO METRIC selftest-wire, claims-gate, …
```

## The four dev-x numbers a land may move (pick one; no new metric without a stanza)

| metric | definition | today |
|---|---|---|
**gate seconds** | wall time of the scoped gate on a median change | 6 s docs-only · 10 s / 12 s / 32 s by size |
**TFA** | bytes read before the first correct command (the étude's method) | **53 KB median**, routed answer 160–273 B |
**flake rate** | nodes with two exits at one content key ÷ nodes with ≥2 runs | candidate 1 · flaky 0 (content unproven) |
**adoption** | lanes whose first move was a routed answer | **4 of 16** (study) |

## The review rule (this is what stops bloat)

Four weeks after `review_at`, `make value --due` (planned) lists every predicted row and asks one question: **did the metric move?** Three
outcomes, each written back as a new row (append-only): `held` (keep) · `failed` (**revert or retire — the line the kill criteria
already allow**) · `expired` (nobody measured it: that is a red, because an unmeasured prediction is a story).

**A land with no metric and no reader is the first candidate for the deletion queue** — and the queue already prints it
(`make explain`'s `manual` + `readers: 0`).

## What this deliberately does not do

- It does not score *effort* (lanes started, commits, lines) — that is the vanity axis our receipts already over-report.
- It does not pretend a same-week delta is causal: `predicted` rows are quarantined from any total until they resolve, exactly like
  the claims register's `backfilled` rows.
- It does not replace the landing pack: **the pack proves it works, the receipt proves it was worth it.** Two documents, one land.
