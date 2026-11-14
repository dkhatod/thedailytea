# ADR-0033: A section's pages are a budget it honours

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

| | |
|---|---|
| **Status** | Proposed |
| **Date** | 2026-10-30 |
| **Deciders** | Dhruv Khatod |
| **Related** | TASK-DK0073; ADR-0016, ADR-0018, ADR-0019, ADR-0032; `docs/composer-design.md` §3.3, §6, §9, §17; `docs/composition.md` §5; `docs/data-model.md` §8 |

## Context

Schema 3 lets a layout author give each section a page budget (`pages`), and
only the last section may be dynamic. Nothing read it. The walk opened pages
until the content ran out or the paper hit `EDITION_PAGES_MAX`, so:

- an early section took pages from the ones after it, and the reader's setting
  was decorative;
- the last section absorbed the damage, because it is the only one that grows;
- the only cut the composer could name was the paper's ceiling — the wrong cut
  for a section that simply had more stories than pages.

ADR-0032 left this as a named gap in `docs/composer-design.md` §9
("shrink-by-priority ... is not built"). The measurement rewrite in ADR-0032
makes the fix affordable: a section is re-walked on cached numbers, not re-measured.

Two product decisions came with this task:

- the budget is a **cap** the composer honours, not a target it may exceed;
- a section keeps a **floor** of one page, so a section can never be erased by
  its own lead.

The same review asked how long a cut record lives. The answer was six months,
and longer when the reader saved the article.

## Decision

**We will treat `pages` as a budget, shed the weakest items to honour it, and cut
those items by name.**

1. **What the budget counts.** A section may *start* reading units (a story's
   first part, a brief, a panel tile) on that many pages. Two kinds of page are
   free, because neither is the section's to spend:
   - a page it only shares with the section above (ADR-0018): it borrows;
   - a page a story continues onto (ADR-0019): the story finishes inside the
     paper, and its ink is the story's, not the section's.
   So a long lead keeps its continuation pages and the briefs beside it still
   print. A budget of `null` (the last section) grows with its content, bounded
   only by the paper's ceiling.
2. **What gives way, in what order.** Order is the only priority lever (§3.3).
   The last block sheds before the first; inside a block the last item sheds
   before the first. The item that opens the section is never shed: a section
   always prints the story it leads with, even if that story needs a
   continuation page.
3. **How it is solved.** Lay the section out, count the reading units that
   started past its budget, give up that many items in squeeze order, and walk
   again. The count strictly falls, so it terminates; one walk settles it in
   practice (`12 sections / 8 items`, `pages: 2`: 26 ms → 53 ms).
4. **How the cut is written.** Each shed item is `cut_moved_for_space` with
   `params.block`, `params.section` and `params.reason = "budget"`. It is not
   marked seen, so a later edition may print it; it appears on the edition's Left
   out list like any other cut for space.
5. **Retention of a cut record.** `cut_retention_days` defaults to **180** (six
   months). A cut record for an article the reader **saved** is kept while the
   save exists: the reader's library is their own record, and "why this story was
   not in the paper that day" belongs to it. `docs/composer-design.md` §6 said
   "forever"; that is now the save rule, not the default.

## Consequences

### Positive

- The reader's page budget means what it says; a section cannot starve the ones
  after it.
- The cut is the weakest story, not whatever fell off the end of the walk, and
  every cut names its reason (`budget` / `ceiling` / `front_page`).
- The ceiling returns to being a backstop. On a paper whose budgets sum below 24,
  it is unreachable — which is what "finite" should mean.
- The front page keeps its briefs on a long-lead day, because a lead's
  continuation pages are free.
- The `dropped` term in the objective now compares like with like: every
  candidate sheds for the same reason, so fewer sheds still wins.

### Negative

- **A layout that under-budgets now loses content it used to print.** A section
  authored at one page with nine briefs prints what the page holds and cuts the
  rest. The corpus edition (`pages: 1`, lead + rail) keeps its rail, but a
  rail that needs a second page is now cut rather than grown.
- Cost is not free on a pathological paper: `12 sections × 48 items` (576 items,
  far past the ceiling) goes from 84 ms to 344 ms. Ordinary papers move by
  ~1–2 ms.
- Shedding is page-granular, not row-granular: a section that is over by three
  rows still gives up a whole item. The row-level bottom strip is still slice 6.
- The floor protects one item, so a section whose lead fills the whole budget
  prints a lead and nothing else. That is the intended trade, but it is a trade.
- A reader who lowers `cut_retention_days` below the longest holdover lifetime
  (30 days for evergreen) silently loses holdover candidates. The floor is
  documented, not enforced.

### Neutral

- No schema change: `pages` already existed and `edition_cuts` already had
  `reason` params. `COMPOSER_VERSION` stays at 7 (the change is in review with
  ADR-0032; it was never released).
- The save exception has no code yet: saving into collections is not built, so
  today every cut record ages out at 180 days. The prune job itself is also
  unimplemented (`backend/app/core/retention.py` owns the registry only), so in
  practice nothing is pruned yet.

## Alternatives considered

- **Leave `pages` unenforced** (the status quo): rejected — a setting that does
  nothing is worse than no setting.
- **Treat `pages` as a soft target** and let content grow the paper: rejected by
  the product decision; it lets an early section starve a later one, which is the
  defect the change exists to fix.
- **Count every page a section prints against its budget, continuations
  included**: rejected — it makes a long lead a budget overrun, so a one-page
  front page would shed its whole rail because its lead ran long. That inverts
  the priority: the lead is the reason the section exists.
- **Shed one item per walk, measuring after each**: rejected — correct but
  quadratic in items; the batched count is the same answer in one or two walks.
- **Shed by row rather than by item**: rejected for now — it needs the bottom
  strip and filler (slice 6) to know what a row is worth.
- **Prune cut records at 30 days** (the previous default): rejected by the
  product decision; six months is what a reader expects of a newspaper's own
  record, and it covers every holdover window.

## References

- `docs/composer-design.md` §3.3 (order is priority), §6 (holdover, Left out),
  §8 (continuations), §9 (overflow), §17 (acceptance tests)
- `docs/composition.md` §5 (cut codes), `docs/data-model.md` §8 (retention)
- ADR-0016, ADR-0018, ADR-0019, ADR-0032
- TASK-DK0073 (this decision)
