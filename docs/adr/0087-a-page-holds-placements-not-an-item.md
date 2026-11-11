# ADR-0087: a page holds placements, not an item

- **Status:** **accepted by the owner** (2026-11-11) — the owner's ruling *"two layers, one edition… the showcase pages carry a
  lead, something else, and a reason to turn"* is the decision this record implements.
- **Date:** 11 November 2026.
- **Related:** ADR-0060 (a short page whose material is spent is legal), ADR-0071 amendment 01 §3 (the banker serves the
  reading), `TASK-DK0341`, `TASK-DK0330`, `TASK-DK0340`.

## Context

The edition could not put two things on one page, and that single invariant is why a paper of fifteen pages and three stories read
as *"a copy-paste of articles with better filters."* Measured on `long-read` A4 before this decision:

- **13 of 15 pages** were two columns of one story, and **zero** pages held more than one item;
- page 6 had **437.0 column-px** of unconsumable space and the next story's opening was priced at **135.0** — the page did not
  take it, because `Page` carried one `item` and `check_contract` refuses a range against another item's body;
- `review.monotone` reported **thirteen consecutive two-column pages**.

The cause was structural: `contract.Page` was one item's page, `pagination.Fitted` was per item, and `paginate` was called once
per item.

## Decision

**A page is a sequence of placements and a break.** `Placement` carries what `Page` used to carry about one piece — its item, role,
blocks, ranges, passages, pictures, picture boxes, deferred blocks, repeats, used space, segment, head, identity, refusal and
proposal. `Page` keeps its `number`, the `reason` that ended it, its `placements`, and **derives** `used_px` (Σ), `overflow_px` and
`fits`.

Five rules follow, each with the falsifier that caught it:

1. **One placement is byte-identical to today's page.** The model change is proved a *move* by six published digests, unchanged
   with and without it.
2. **`owner` is keyed `(item, block)`, not by block index.** The key was safe only because it never spanned two bodies; it goes
   live the moment a page holds a second placement. `owner_rows` narrows it once for the three readers that keep their old
   signatures.
3. **The share rule prices the *part* that prints, never the whole block** — and it names its basis, because the first version of
   this record got the example wrong. A continued *tail* charged as a whole is the defect (third appearance tonight, after the
   boundary pass and the probe that produced a phantom 138%). **Page 13 was not one of those:** its last block is a **plate drawn
   at its declared 352.4px**, so `296.6 − 135.0 = 161.6 < 352.4` and the refusal is correct. The rule now returns
   `own_last_basis: picture-drawn | paragraph-tail | whole` and records both prices (`own_last_px`, `own_last_whole_px`), so a
   refusal says which of the three it priced. **The clause stands:** a page may not take an opening by pushing its own last block
   off — that moves air rather than removing it, which is the lesson of §"the falsifier that replaced mine".
4. **A movement is a property of the sheet.** `showcase | deeper | quiet | close`, derived from the placement count, the role and
   the step record. Putting it on a placement would let one sheet be two movements at once.
5. **A showcase page that carries no second placement says why** (`no-opening-to-carry`, with the day's own words). It is never
   demoted silently, and **breadth is never a quota**: a deep page may carry nothing but the article.

## The falsifier that replaced mine

The stated improvement was *"Σ free across the edition falls"*. That is arithmetically impossible: `Σ free = Σ capacity − Σ used`,
and a producer that **moves** text leaves `Σ used` unchanged — measured **1464.6 → 1464.6**. The falsifier that does move, and
the one that names the reader-visible fact:

> **pages that end short and could not take an available opening: 2 → 1**, target **0** wherever the share rule permits.

## Consequences

- `long-read` A4 page 6 now prints `item-09`'s head and first run (135.9px), recorded `page.opening-shared` / `page.opening-handed`.
- Every consumer that read "the page's item" now reads placements: `contract`, `reconcile`, `ledger`, `heads`, `fold`, `plan`,
  and the reader adapter (a region's blocks resolve against **the region's** item).
- The plan's pages equal the drawn sheets, including a **close page with rows and no regions** — the edition finally ends.
- Grid monotony is now **reported, not fixed**: `review.monotone` still counts fourteen consecutive two-column pages, and a
  placement cannot change it — only a stance or a device can.

## What this does not decide

- **How many columns a page takes** — that is the stance's, and it is what will move the monotony number.
- **Where the index sits and what its folio means** (`TASK-DK0340`): a numbered sheet whose rows resolve against the finished plan,
  reusing the `relocated` mechanism rather than inventing a second numbering.
- **The reader's panel model**: the adapter now draws a second body, and whether the product's page component should model
  placements natively is rung 4's question.
