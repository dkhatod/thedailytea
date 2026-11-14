# ADR-0082: the composer flag, and the plan stored beside the layout

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** **accepted by the owner** (2026-11-11). The code is `00d497fe` · `2b46c8fa` · `a0fc14cc` ·
  `0226feac`; the flag is a profile setting, the plan is stored beside the layout, and a refusal falls back with a
  reason.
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

## 3. What this does not do

- **One grid per edition.** The stored `geometry` carries a single page grid, so
  a plan's per-page column counts (a front, a turn and a close read wide; a
  reading page takes the stance's columns) flatten to that one measure when the
  edition is drawn. The reading order and the page count survive; the plan's
  typography does not.
- **A page with no rows cannot be drawn.** The reader draws a page from its
  placements, so the plan's closing page (counts, archive, held briefs, no
  regions) has nothing to draw. The edition prints the pages it has rows for and
  records `pages-without-rows {plan, drawn}` on the edition, so the difference is
  visible in the data rather than papered over.
- Both are rung 3's work — a per-page `geometry`, and a page kind that prints
  without an item — and belong on the ladder, not in a fallback.

## 4. Consequences

- The flag is a settings decision, so it obeys the configurability rule: one
  sentence, a good default, and the paper reads well with it ignored.
- Rung 4 (an archive that dual-types on `composer`) is untouched: the legacy composer still prints and
  re-renders every stored edition.
- A fallback is provable: deleting it turns `backend/tests/test_compose_intent.py`
  red (recorded in the task), and the reason survives in the row for days of
  judgement.
