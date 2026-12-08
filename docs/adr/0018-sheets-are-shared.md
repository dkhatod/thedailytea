# ADR-0018: A sheet is a sheet — sections share the page above them

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed
- **Date:** 2026-10-20
- **Deciders:** paper owner (approved sheet sharing as the fix for foot-of-page gaps)
- **Related:** `docs/composer-design.md` §5, §5.1; ADR-0017;
  `docs/paper-page-design.md`

## Context

The solver gives every section its own pages: section A starts at A1, section B
at B1, and each owns its budget. That rule is easy to reason about and it is
what "sections are independent" has meant since slice 3.

It also prints holes. A section usually ends a few rows above the foot of its
last page — a story did not fit, a rail ran out — and the next section then opens
a fresh page whose own band starts at the top. The reader sees the gap twice:
once at the end of the first section's page and once as an empty margin above the
second section's band. On a real edition the front page ends three to six rows
short on most sheets.

The composer already tolerates this ("a page that ends 3–6 rows short is
finished"), but tolerance is not a fix: on a paper with four sections the paper
looks under-filled four times over.

## Decision

For newly composed editions, a section starts on the previous section's last
sheet when that sheet still has room:

1. **Fill downward.** The next section's first block is placed below the last
   block on that sheet, in the page's remaining rows, at the section's own
   column offset.
2. **The sheet keeps its letter.** A page that carries the end of one department
   and the start of the next is still the sheet that the first section opened
   (`A2`, not `B1`). The new section's own *next* page takes its letter and
   starts at `B1`, so a sheet's letter names the section that opened it.
3. **A mid-sheet section names itself.** Two rows are reserved above its first
   block for a department label; without one, two departments would run together
   with no marker between them.
4. **A section's shared start does not spend its page budget.** The page budget
   counts the pages a section opens itself, not the space it borrows.
5. **Sharing never breaks a block.** If the first block does not fit the
   leftover rows, the section opens its own page, exactly as before. Sharing is
   an opportunity, never a constraint on what can print.

The objective must prefer candidates that leave less room behind, so `solve`
already scores by fill first; this decision changes what fill means, not how it
is measured.

## Consequences

### Positive

- The visible gap at the foot of a page is filled by real content whenever the
  next section has something small enough to fit.
- No migration: placements already carry both `section_key` and `page`, so a
  sheet with two departments is expressible in the stored data.
- The reader stays honest: a department label marks every section that starts
  below another one.

### Negative

- Section independence is weaker: the pages a section prints on can depend on
  what came before it. The *selection* is still independent, so a section's
  content does not change — only where it lands.
- Page letters no longer map one-to-one to sections. A reader who thinks "B is
  the wire section" will find the wire's first items on A2.
- Two sections on one sheet need the label rows, so a shared start costs two rows
  before it saves any.

### Neutral

- A section that fits entirely on a borrowed sheet never opens a page of its own,
  so `page_count` counts sheets, not sections.
- Old editions keep their frozen pages; nothing is re-paginated.

## Alternatives considered

- **Keep sections on their own pages and accept the gap:** what shipped first.
  It prints four holes on a four-section paper.
- **A bottom strip that always prints filler (the study's "Also inside"):** fills
  the *look* without moving content, and is still wanted, but it spends rows on
  furniture rather than on stories.
- **Let a block start in the leftover rows even if it must be split mid-block:**
  splitting text mid-block is slice 4 and would print half a paragraph.
- **Re-flow the previous section's last page to absorb the next section:** it is
  the same idea with a wider blast radius, and it would need the previous section
  to be re-solved.
