# 0195 — An instrument prints its denominator, and below the floor it prints UNKNOWN

**Status:** Proposed · **Date:** 2026-12-15 · **Supersedes:** nothing · **Amends:** 0194 (which said
vacuity is not a block), `LAW-QUEUE §81` (a cap prints its number), `§79` (a one-directional check)

## Context

Seven instruments in this tree print a rate over a *subset* of the population they name, and none of the seven
prints the subset. Each was found by a different lane, on a different day, and each was described as its own bug.

| instrument | what it prints | the population it speaks for | what it actually holds |
|---|---|---|---|
| `claims.jsonl` | nothing | the claims this repo has made | 10 rows, **7 falsifiable, 0 resolved** |
| `evidence/reviews.jsonl` | capture–recapture, coverage, expiry | the reviews of this tree | **5 rows** of ~8 |
| receipts (`.cache/tdt-visibility/runs/`) | capacity weights, `cpu_s` | commands whose cost we know | 92 rows, **7 with `cpu_s`** |
| `docs/harness/LAW-QUEUE.md` | "44 rules" | rules a lane must obey | 23 are `PROSE`, 2 `UNMERGED` — **52 % unenforceable** |
| `evidence/trial/SCORE.md` | arm vs control routing | lanes after the arm landed | strict rung **N = 0**; prose rung 7 of 12 needed |
| `make quick` (lane `lake-feed`) | `(2 covered)` — no `covered N/M` is printed at all | harness + scripts files the fast gate can speak for | **2 fed / 2 of 273 recordable / 0 of 273 in CI** |
| the lake (`coverage_collect.py:259`) | `ok = true` | a complete coverage run | a run **killed at 2 794 of 6 286** tests, published as complete |

The last one is the sharpest: `ok` is defined as `parsed >= 1 and failed == 0` — *some worker files existed* — and
the nightly selector consumes the latest `ok` run, so every downstream number about "what CI measured" inherits a
partial run as if it were whole. It is pre-existing at `land/final5` and it was found only when a lane's own
deliberate SIGTERM turned up in the lake as a finished run.

`AGENTS.md` sets the rule this ADR answers: *"A defect seen twice signals a missing foundation. Record an ADR
before a third fix."* This is the seventh sighting. Five of the seven fixes were correct and none of them
prevented the sixth.

## Decision

**An instrument that prints a rate prints its denominator on the same line, and below a coverage floor it prints
`UNKNOWN` — never `0 %`, never a bare fraction.**

Concretely, four obligations, all mechanical:

1. **Denominator.** Any printed rate or fraction carries `measured/eligible` in the same line as the rate. A
   number whose eligible set is unknown is printed as `? / ?` with the reason, not as a round denominator chosen
   for how it reads.
2. **Floor.** One module owns the comparison — `harness/core/denominator.py`, `denominator(measured, eligible,
   floor=0.80) -> str` — returning `"12/15 (80.0 %)"` above the floor and `"12/15 — UNKNOWN (below 0.80)"`
   below it. One home for the string, so no page can invent its own confidence.
3. **Absence is a measurement, zero is not.** An instrument that could not measure prints `NOT MEASURED` with
   the reason and its budget (0194, §81). A `0` in a cell means *zero was observed*, never *nothing was tried*.
4. **The ratchet.** `make denominator` counts the printed lines that carry a rate without a denominator and
   prints `N lines print a rate without a denominator` with the top offenders. It fails when `N` rises. It does
   not have to start at zero; it starts at today's number, which is a measurement and is therefore a target.

**The relevant set is named, not counted.** Where an instrument knows *which* items it did not measure, it prints
their names and the reason (three files, not `2/7`), because a name is actionable and a fraction is not. The
fraction stays alongside for arithmetic; the names are what a reader acts on.

## Amendment — the floor is opt-in (blind review of `lane/denominator`, finding 4)

Obligation 2 above names `floor=0.80` and the review measured what one floor does to seven
instruments of three kinds: `0 DENOMINATED · 7 UNKNOWN` on every tree, so the verdict column carried
no information. An append-only store cannot reach 0.80 over its whole history at all — `receipts`
first denominates at 340/425 — so the floor there said nothing about the instrument and hid the one
number that moved. Amended as ruled:

- `denominator(measured, eligible, floor=None, reason=None)`. **No floor by default**, and the third
  verdict `PARTIAL`: `329/414 (79.5 %) — PARTIAL`. The fraction *is* the measurement.
- A floor is declared per row, and only where the measured set can actually change: `law` and
  `trial` declare `FLOOR`, while `claims` and `receipts` (append-only) and `reviews` and `lake`
  (undecidable) declare none.
- Obligation 4's counter is built: `make denominator` walks this tree's python, and every f-string
  conversion that formats a percentage without a count beside it in the same statement is counted,
  baselined (7 at this writing) and exit 1 above the baseline. It reads *text*: a rate whose count
  is formatted in another statement is invisible to it, and the line says so.

## Consequences

- Five pages change their authoritative line: `lane-cost` (3 cells), `make quick`'s affected row, `make claims
  --due`, `make reviews`, and the lake's `ok`. Each gains one test for its absence case — the case that prints
  `UNKNOWN` rather than a confident zero.
- The lake's ingest gains the *only* genuine behavioural change here: `ok` requires the run to have reached its
  end, so a killed run becomes `NOT MEASURED` and the nightly selector must say which run it chose and why.
- `§82` joins the law with the same sentence, and `§79`'s asymmetry (a one-directional check cannot be wrong in
  the direction that matters) is the same defect seen from the inside: `landed` checks ancestry but not presence
  at the sha; `unmerged` checks a branch but not absence at HEAD; `struck` asserts absence and never tests it.
- A page may still publish an honest partial — `2 of 273 recordable files, 0 in CI` is a *better* sentence than
  `2/7`, and it is the sentence that gets fixed.
- **Cost:** one module (~30 lines), one law rule, one counting test, five page lines. No new dashboard, no new
  vocabulary, no new page to read.

## Rejected alternatives

- **A dashboard** — it would *quote* these numbers rather than *produce* them, and the seven defects are all in
  production, not in presentation.
- **More rules without the check** — 23 of 44 existing rules are already prose with no enforcement; a 45th would
  join them.
- **A prose-review habit ("always ask for the denominator")** — exactly what the last seven reviews did, one at a
  time, successfully, and the eighth instance still appeared.

## Falsifier

This ADR is wrong if, after the five lines and the ratchet land, an instrument is found printing a rate over a
subset it does not print — i.e. if the class recurs an eighth time. In that case the missing foundation was not
the denominator but something upstream of it (the eligible set itself is undecidable), and this ADR is amended by
one that says which sets cannot be counted and forbids printing them entirely.
