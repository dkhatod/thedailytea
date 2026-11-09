# Replacing the composer: a migration plan

> **Status:** proposal, January 2027. Companion to
> [ADR-0070](adr/0070-a-paper-is-a-stance-not-a-template.md) and
> [`docs/paper-stance-build.md`](paper-stance-build.md). This is the *how we swap it*
> document: what is reused, what is retired, in what order, with which gates, and how
> to go back.

## What exists today

The legacy composer is not one module; it is a pipeline of 26 modules with a real
separation of concerns. That matters, because a lot of it survives.

| group | modules | fate |
|---|---|---|
| **selection** | `pipeline.py`, `feed.py`, `facets.py`, `items.py`, `kinds.py`, `itemtime.py`, `paywall.py` | **reuse** — what an item is, what a section takes, what may print |
| **measurement** | `measure.py`, `typography.py`, `page_measure.py`, `look_measure.py`, `widths.py` | **reuse, then extend** — the new engine also needs the ten-step scale and the baseline grid |
| **contract & check** | `page_contract.py`, `page_bounds.py`, `page_check.py`, `page_snapshot.py` | **reuse as the legacy contract**; the new page model gets its own conformance check, and the old one stays for old editions |
| **arrangement** | `arrange.py`, `layout.py`, `sheet.py`, `plan.py`, `contents.py`, `walk*.py` | **replace** — this is the packing machine: it fills pages but cannot decide them |
| **solver recovery** | `recovery.py`, `release.py`, `sketch.py`, `split.py` | **retire** — they exist to repair the packer's failures (`shed story`, `duplicate cut`) |
| **looks** | `looks.py`, `look_measure.py` | **superseded** by stances; the look catalogue informs the stance files |
| **output** | `plan.py` (`LayoutPlan`), `versions.py` (`composer_version`), `services/compose.py`, `edition_writer.py` | **keep the seam**, change what flows through it |

Two findings from the scout that change the plan:

1. **`page_check.py` is already a rule-per-bound conformance checker.** The new
   archetypes should not invent a second checker; they should extend this one with
   per-archetype rules (required furniture, gesture budget, banker record).
2. **`contents.py` already reserves rows for an index and names entries.** That is the
   *placard index* and the *roll* from the catalogue — reuse it as a device rather than
   writing a second one.

## The strategy: a strangled seam, not a rewrite

The new engine is built *beside* the old one and switched at the seam
`services/compose.py`. Nothing is deleted until the new path passes the parity gates on
real material.

```
profile + settings ──► composer choice ──► [legacy pipeline]  ──► LayoutPlan ──► edition
                                      └──► [stance engine]  ──► PagePlan  ──► edition
```

- The choice is a setting: `COMPOSER=legacy|stance` (default `legacy` until parity).
- Both paths write the same frozen artifact: `editions.composer_version` bumps, and the
  page plan is stored with the edition so an archive re-renders its own pages.
- **Old editions never change.** They keep their `composer_version` and their stored
  plan. No backfill.

### Shadow mode (weeks 1–4 of the new path)

For every real edition, compose both ways, publish the legacy one, store the new one
with `shadow: true`. Compare:

| gate | rule |
|---|---|
| coverage | every source block printed once, in order — must match exactly |
| reading order | the item sequence matches |
| paywall | nothing paid prints on the new path that the legacy path refused |
| item count | the same items, or the new one explains each difference with a reason |
| render | the new plan draws without clipping at A4 and phone |

Pixels are allowed to differ — that is the point. Anything that differs *structurally*
fails the gate and blocks the rollout.

## Phases and gates

| phase | work | gate to leave the phase |
|---|---|---|
| **0 · foundations** | `typography.py` (ten-step scale, baseline grid), `stances.py` (load/validate/freeze), stance files for Broadside and Spread | a stance file round-trips; an edition freezes its stance; a page's every size is in the scale |
| **1 · page model** | `pages.py` (archetypes, furniture, refusals) on top of `page_check.py`; `blocks.py` (pinned blocks, leftovers, conflicts) | archetype conformance runs on hand-built plans; a block conflict refuses the later block and names both |
| **2 · the banker** | `banker.py` with the catalogue and the legality rules; `fit.py` measure→rebalance | every non-final page ends within 2 rows of capacity **or** records `short-for-material`; the close never prints unheadlined text |
| **3 · sequence** | `sequence.py` bounded beam search over roles; critic terms `widow`, `even-columns`, `float-drift` | deterministic; respects gesture budget and section page limits; the critic finds no fault on 3 goldens |
| **4 · shadow run** | wire behind `COMPOSER=stance`, publish legacy, store shadow plans | 10 consecutive real editions pass every gate in the table above |
| **5 · stance publish** | publish the stance edition for the owner's profile only, flag-gated | the owner reads 7 consecutive editions without reverting; the loop's goldens hold |
| **6 · default on** | `COMPOSER=stance` for new editions on opted-in profiles | 2 weeks without a structural failure; rollback has been rehearsed once |
| **7 · retire** | delete `walk*.py`, `recovery.py`, `release.py`, `sketch.py`, `split.py`, `arrange.py`, `layout.py`, `sheet.py`; keep `measure`, `page_check`, `paywall`, selection | `make verify-full` green after deletion; no dead imports; import-linter boundaries intact |

Deletion is deliberately last and is its own task with its own review. A retired module
that is still referenced by an old edition's renderer stays until the archive renderer is
proven version-aware.

## What the reader sees, and when

The reader keeps its views (newspaper, magazine, paged). What changes is the payload:
a `PagePlan` with archetypes, devices, banker records and exact type sizes instead of a
grid of placements.

- Phase 1–3: nothing user-visible. All work behind the flag.
- Phase 4: nothing visible either — the shadow plan renders only in the review bench.
- Phase 5: visible for the owner's profile only. The reader gets a `pages` payload with
  `composer_version = stance-1`; the old payload still renders old editions.
- Phase 6: default for new editions; the setting `stance` becomes readable and
  re-rollable before print.

The renderer work is one new component tree per stance device (band, placard, pull
quote, statistic, margin note, figure band) plus the page shell. It is additive: the old
placement renderer stays for archived editions.

## Data and API changes

| change | where | note |
|---|---|---|
| `editions.stance` (nullable text) | migration | frozen with the edition; null means legacy |
| `editions.composer_version` | existing column | new value `stance-1`; old editions untouched |
| page plan storage | `editions.plan` (existing JSON) | now holds archetypes + banker records; versions distinguish |
| settings: `stance`, `blocks` (pinned) | settings API | `stance` re-rollable before print; pins are `pinned-by-owner` |
| reader payload | edition detail API | `pages: [{number, archetype, devices[], regions[]}]` |
| OpenAPI | regenerate | drift gate already exists |

## Risks, and the answer to each

| risk | mitigation |
|---|---|
| the new paper looks designed and reads worse | legibility invariants are gated in code (measure bounds, minimum sizes) and the critic terms `widow`/`even-columns` fail the build |
| the banker becomes filler by another name | the banker may only choose from the catalogue, must be earned by the material, and its rejection list is recorded |
| a stance file change silently alters old editions | stance frozen on the edition at publish time; stances are versioned |
| rollout takes months and nothing ships | phases 4–5 ship owner-visible value after ~4 weeks; the flag makes a partial engine useful |
| two engines drift and confuse everyone | the seam is one function; shadow mode compares structure; deletion is a scheduled task, not a hope |
| the archive stops re-rendering | plans are stored with the edition; the renderer is version-aware; old plans keep the old renderer |

## Task breakdown

1. **T1 typography + stances** (foundations) — 2 days.
2. **T2 page model + blocks** (archetypes, pins, conflicts) — 3 days.
3. **T3 banker + fit** (the "always looks good" core) — 3 days.
4. **T4 sequence search + critic terms** — 3 days.
5. **T5 shadow wiring + comparison gates** — 2 days.
6. **T6 renderer for the stance devices** (band, placard, quote, statistic, margin, figure) — 4 days.
7. **T7 owner-only publish + review loop** — 1 day, ongoing.
8. **T8 default on, then retire the legacy modules** — 2 days plus a review.

T1–T4 are the engine; T5 makes it safe; T6 makes it visible; T7 proves it with a reader;
T8 removes what we no longer need.

## Definition of done

- `COMPOSER=stance` produces an edition from real material with no clipping, no
  unexplained air, and a complete ledger.
- The critic returns no faults on three consecutive real editions.
- The owner prefers the stance edition to the legacy one in a blind read.
- The legacy packing modules are deleted, and `make verify-full` passes without them.
- An edition published in May re-renders in December exactly as it printed, in its own
  stance.
