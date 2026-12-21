# ADR-0088 amendment 40: the walk declines axis trials that would print the incumbent

**TL;DR:** an amendment to the curated walk: axis trials that would print the incumbent edition
are declined before composing, still recorded in `tried` and the budget as `prints_alike`; the
context, decision, consequences and alternatives carry the re-measurement behind it.

- **Status:** tracked draft, proposed to the owner; **not merged**. Gated tier
  (`harness/harness.toml` doc trigger `backend/app/curated/`): the owner merges it with the code.
- **Date:** 2026-12-17
- **Amends:** ADR-0088 (`docs/adr/0088-the-curated-engine.md`), amendment 16 §1 and §12 (the
  one-judge walk and its counted-composition budget), amendment 38 (the template offer's
  denominator), and amendment 39 (the crown reuse and declined arrangement options).
- **Related:** `harness-local/agent-workflow/records/studies/curated-prune-2026-12-16.md` and
  `.../data/curated-prune-2026-12-16/axes_trials.json` + `axes_trials.md` (the re-measurement, the
  per-trial `best_at` evidence and the paired before/after run); `docs/decisions.md` (14 December
  2026: "a budget is an input, never a percentage of work performed"); `backend/app/curated/flow/settle/arrange.py`,
  `flow/axes.py`, `flow/paper_shape.py`, `flow/settle/arrangement_offer.py`, `flow/book.py`,
  `flow/choices.py`, `flow/section_types.py`, `flow/furniture/covers.py`.

## Context

Amendment 39 left `axes_trials` untouched as the style's declared axes. Re-measured on the
levers-2 tree (`b2e14d5ce`), five warm 16-source issues on a fresh scratch DB with the study's
probe (pool 184 items; compose p50 4.84 s, 10 candidate trials per issue after the crown and
tie-arrangement prunes):

- **0 wins in 50 trials.** Per axis: cover 10 trials, score 36, lead 4.
- **46 of 50 trials print the incumbent paper byte-for-byte** (paper hash excluding
  findings/score, as the study probe hashes it): cover **10/10**, score **36/36**; all 46 also
  tie the incumbent rank tuple exactly (`rank == incumbent` on every frame). The 4 lead trials
  print different papers and lose.
- **The cause is structural, not a one-day fluke.** The cover axis offers
  `covers_for(...)[:1]`, and the composer resolves an absent cover (`None`) to that same first
  admissible choice (`book._cover_claim`, `backend/app/curated/flow/furniture/cover.py::cover_page`); the score axis
  changes the arrangement map (reaches `Built.arrangements`, no reader since amendment 39) and
  `treatments["score"]`, which no flow module reads (`book._compose_at` reads only `recipe` and
  `immersive_plate`).
- **A trial that prints the incumbent paper can never win.** `search.accepts` requires the
  trial's own slot to improve strictly (`_at(trial, slot) > _at(incumbent, slot)`); the same
  paper yields the same judge numbers and the same cost, hence an equal rank.
- **The lever's bound** in the paired run was `axes_trials` rank ms/issue **914.9** (before),
  10 composes and 10 ranks per issue.

## Decision

1. **The walk declines a trial whose printed shape equals the incumbent's before composing it.**
   `arrange.walked` asks `flow/paper_shape.py::prints_alike(candidate, trial, style, facts)`
   before `search.rank`; a matching trial composes nothing and keeps the incumbent paper and
   rank. Every trial that differs (the measured lead trials) is composed as before, so a winning
   axis trial is still taken.
2. **`flow/paper_shape.py` owns what the composer reads.** `printed_shape` compares the plan,
   desk templates, crowns, the resolved cover layout, the treatment domains `book._compose_at`
   reads (`recipe`, `immersive_plate`) and the candidate's reasons. The arrangement map, other
   treatment domains and the score record are named `IGNORED_FIELDS` with the code fact behind
   each; `test_curated_walk_axis_repro.py` pins the field classification against `Candidate`'s
   dataclass fields, so a new candidate field fails the test until it is placed in the shape or
   ignored. `book._compose_at` starting to read an ignored field is the falsifier: add it to the
   shape in the same commit.
3. **A declined trial still counts in the allowance and in `tried`.** `axes.trials` still
   budgets every declared source candidate; `arrange.walked` appends `trial.name()` to `tried`
   before the decline check and skips only the compose/rank. `layout.candidate_budget`'s
   `bound`/`tried`/`omitted` and `layout.arrangement.chosen`'s `tried` are identical to composing
   the trial and rejecting it; the budget stays an input, never a percentage of work performed.
4. **The declined arrangement-offer count reads both lists.** `arrange.walked` credits
   `len(arrangement_offers) - len(arrangement_offer.candidates)` instead of a hardcoded `- 1`
   (the levers-2 review followup): no behaviour change at the tip (`candidates` is `[:1]`), no
   drift if a desk ever composes a second option.
5. **No contract, schema or style-data change.** No reason code, field, style row or
   `schema_version` moves; the declared axes stay declared.

## Consequences

### Positive

- **Measured paired, same DB state, back-to-back** (issues 11..15 on two clones of one scratch
  DB, base `b2e14d5ce` vs this change): compose **p50 5.00 -> 4.33 s (-0.67 s, -13.5 %)**,
  mean 4.99 -> 4.13 s (-0.86 s), composes **30 -> 20 per issue (-10)** and ranks **22 -> 12 per
  issue (-10)**; `axes_trials` rank ms/issue 914.9 -> 0. The p50 delta is 74 % of the measured
  bound; the mean delta (857 ms) is 94 % of it.
- **The paper is unchanged.** On all five paired editions: `edition_items` identical (51 rows
  each, same order); page-plan JSON identical apart from 27 `edition_id`-derived leaves per
  edition (cut keys, `cut_id`, `binding`); **0 other diffs**. `findings` equal modulo candidate
  `binding` hashes on every frame, including `layout.candidate_budget` (identical bound/tried on
  all 10 frames) and `layout.arrangement.chosen` (`tried` keeps its **6** names per frame: 1
  arrangement + 5 budgeted trials).
- **A winning trial is still taken.** The red-first test that a trial with a different printed
  shape and a strictly better own slot composes once and wins passes; only shape-equal trials
  are declined.

### Negative

- **An axis whose data does not reach the composer is declined without composing.** Today that
  is the cover axis (offers only the default cover) and the score axis (arrangement map and
  `score` treatment unread). When a composer starts reading `Built.arrangements`, the `score`
  treatment or another candidate field, update `paper_shape.READ_*` in the same commit; the
  field-classification test guards new `Candidate` fields, and the falsifier is any trial whose
  printed shape matches the incumbent's but whose paper or rank differs.
- **Cross-day and cross-profile behaviour is unmeasured.** The decline is shape-based, not
  axis-name-based, so a day where the cover axis or a score turn changes the printed paper
  composes it as before; only the five-issue, one-profile sample was probed.

### Neutral

- `axes.trials` and `layout.candidate_budget` are untouched; the declined trial is still a
  budgeted trial for reporting.
- No cache and no memoisation oracle: the check compares candidate inputs, never a composed
  paper key.

## Alternatives considered

- **Drop the cover and score axes from the style or `axes.DEFAULTS`.** Rejected: they are
  declared choices and `_source` can change with style data; declining by printed shape keeps
  the axis registry and `tried` intact and still composes a trial that changes the paper.
- **Decline only the cover axis by checking `cover in (None, choices[0].name)`.** Rejected:
  covers one symptom; the score axis measured the same 36/36 duplicates and the same structural
  cause, and a per-axis branch grows a table where one shape test serves every source.
- **Compose the trial, hash the paper and reject on equality.** Rejected: saves no time; the
  compose is the cost (the study's duplicate-paper bound is paid at compose time).
- **Decline without counting in `tried` or the allowance.** Rejected: shrinks the allowance
  denominator and changes `layout.candidate_budget` / `arrangement.chosen.tried` on every frame,
  the budget shrink the 14 December ruling forbids.

## References

- Study re-measurement and per-trial evidence:
  `records/studies/data/curated-prune-2026-12-16/axes_trials.json` and `axes_trials.md`
  (baseline issues 1..5, paired issues 11..15, per-axis wins / incumbent-paper counts / ranks).
- Probe: `records/studies/data/curated-prune-2026-12-16/probe_prune.py` (monkeypatch in the probe
  process only, copied with `sys.path` -> `/tmp/wt-cpa/backend` and `PRUNE_OUT`); scratch DB
  `dailytea_cpa_1217` migrated to `000000000042`, seeded from dev `dailytea` read-only, clones
  `dailytea_cpa_before` / `dailytea_cpa_after` dropped after the run.
- Tests: `backend/tests/test_curated_walk_axis_repro.py` (winning trial still taken; incumbent-
  reproducing trial declined and counted in `tried` and `candidate_budget`; printed-shape field
  classification).
