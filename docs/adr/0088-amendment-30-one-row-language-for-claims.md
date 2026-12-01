# ADR-0088 amendment 30: one row language for claims, and what a row may read

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed (drafted with the code; a human merges it)
- **Date:** 2026-11-30
- **Amends:** ADR-0088 (`docs/adr/0088-the-curated-engine.md`), and by reference amendment 23
  (one form route seam)
- **Related:** ADR-0100 amendment 01, `docs/style-authoring.md` §"What you may not do",
  `docs/curated-edition-design.md` §13

## Context

Amendment 23 made a form route a row of typed predicates over typed facts
(`contracts/form_route.py`: `FormPredicate`, `FACT_PATHS`, `passes_predicate`,
`resolve_fact`). Three other rows had grown their own matching:

- a section claimed by `source_name` and `shape` through a bespoke `EligibilityRule.matches`;
- a cover family matched in Python (`flow/furniture/covers.py` held six tables, `_matches`,
  `MATCH_CODES`, `LEAD_FAMILIES`);
- the editor's eligibility refused an AniList card with `source_name` plus
  `requires_episode`, compared in Python.

Three matching rules for one idea means an art director learns three vocabularies, and the
engine keeps three places to disagree.

## Decision

1. **`FormPredicate` is the only predicate type.** `CheckPredicate` subclasses it.
   `passes_predicate` (`contracts/form_route.py`) is the only evaluator. Every other module
   that decides from rows calls it: `editor/desks.py` (claim and subject claim),
   `editor/route.py`, `editor/form_direction.py`, `contracts/eligibility.py`,
   `flow/furniture/covers.py`, `flow/form_compose.py`, `critic/checks.py`.
   The combinator is the caller's: a section claim and a cover family admit on any predicate;
   an eligibility row must hold every predicate. One evaluator, one type.
2. **A row may read a typed field or a measured capability, and the vocabulary is stated
   once.** `FACT_PATHS` still derives from the typed models (`facts.*`, `entry.*`, `shape`,
   `entries`, `body.*`). `MEASURED_PATHS` states the six measures a consumer computes before
   it judges (`plan.lead_present`, `plan.printed_count`, `plan.brief_count`,
   `plan.desk_count`, `plan.lead_kind`, `plan.lead_picture`). `ROW_PATHS` is their union, and
   section, cover and eligibility rows are validated against it, so a typo fails at load and
   a new measure is one row, not one more branch.
3. **The editor's eligibility is rows.** `rules.json` states
   `{predicates: [facts.source_name eq AniList, facts.episode absent], code:
   eligibility.not_aired, eligible: false, picture_ok: false}`. The two verdicts stay: may the
   story be a feature, may its art fill a hero. `source_name` and `requires_episode` leave the
   contract.
4. **A route earns its row.** A route row states a form, a grammar and rungs, and the book
   stamps that grammar on the edition's pages. A route that changes nothing on the editorial
   pages does not stay: the `news.video` row was deleted after the News page proved
   prim-for-prim identical with and without it, and after it was found to re-role the cover's
   date line and the contents head (`flow/form_marks.apply_form_marks` stamps every page).

## Consequences

- The probe (`evidence/sections-records/probe/sections-records-probe.py`) exercises the one
  language: a subsection by outlet fact, a new section by kind, a seventh cover family by
  threshold, and a bid term by weight. Red at base, green with style rows only, `FRICTION 0`.
- `contracts/cover_families.COVER_PATHS` is deleted; the six measures moved to
  `MEASURED_PATHS` beside `FACT_PATHS`.
- `apply_form_marks` stamping furniture pages is a named defect of this seam. It is routed to
  the lane that turns furniture into shapes; it is not fixed here.
- The main article's opener rows use the same `FormPredicate` language
  (`contracts/main_opener.py`). A future predicate operation is added once, in
  `form_route.py`, and every row type gains it.

## Not decided here

- A topic classifier for claims stays out of scope (ADR-0100 §2).
- Whether `MEASURED_PATHS` should become a full derived-path table with one entry per measure
  family is left to the lane that adds the next measure.
