# ADR-0082: the composer flag, and the plan stored beside the layout

- **Status:** proposed (drafted with TASK-DK0323; a human merges it with the code).
- **Date:** 11 November 2026.
- **Related:** ADR-0072 (build alongside, option C), ADR-0013 §11 (a placement names its own text), ADR-0047.

## 1. The question

Rung 2 of the cutover: one paper composes through the intent engine while every
other paper and every archived edition stays legacy. How is the choice made, what
does an intent edition store, and what happens when the new engine refuses?

## 2. Decision

1. **The choice is the paper's own setting.** `profiles.composer` is `legacy` or
   `intent`, defaulted to `legacy` and checked by the database. One profile flips
   without a deploy; a profile that never sets it composes exactly as before.
2. **The edition keeps the shape the reader already draws.** The intent engine's
   plan is adapted into `frozen_layout` and `edition_items` placements; the plan
   itself is stored beside them in `editions.composer_plan`. No reader change and
   no second production route, so a flag flip cannot produce a paper nobody can read.
3. **`composer_version` is bound to the artifact.** The intent engine writes
   `intent/<plan schema>`, derived from the plan it stores. `write_edition` refuses
   a row whose version and plan disagree (`services/composer_record.py`).
4. **A refusal is recorded, not hidden.** When the plan build raises or the plan
   fails `check_contract`/`reconciled`, the legacy engine prints the paper and the
   edition records `{kind: composer, code: fell-back, params: {engine, reason, …}}`
   in `editions.composer_reasons`.
5. **What the adapter cannot carry is stated in the record.** The stored geometry
   is one grid for the paper, so a page's own column count is not drawn; a plan
   page with no regions (the closing page) has no rows to draw. The edition's
   `page_count` is the pages it draws, and a `pages-without-rows` reason names the
   difference.

## 3. Consequences

- The flag is a settings decision, so it obeys the configurability rule: one
  sentence, a good default, and the paper reads well with it ignored.
- Rung 3 (the plan's own typography: per-page grids, regions with their own spans)
  needs a reader change — `geometry` must become per page. Rung 4 (an archive that
  dual-types on `composer`) is untouched: the legacy composer still prints and
  re-renders every stored edition.
- A fallback is provable: deleting it turns `backend/tests/test_compose_intent.py`
  red (recorded in the task), and the reason survives in the row for days of
  judgement.
