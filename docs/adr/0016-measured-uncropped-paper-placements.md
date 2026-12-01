# ADR-0016: Measure the blocks that a placed page actually renders

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed; its small-preview size is superseded by ADR-0017
- **Date:** 2026-10-20
- **Deciders:** paper owner (preview policy, new editions only); implementation pending design approval
- **Related:** `docs/archive/uncropped-paper-design.md`, ADR-0010, ADR-0013, `docs/composer-design.md` §§8, 11–12

## Context

A real A6 page showed text behind the next headline and a photo cut by its cell. The current composer indexes text-only fragments for continuation ranges, while the reader applies the same indices to the original structured body. The composer also assigns text-line heights to parts that contain titles, lists, spacing and photos. The renderer clips overflowing cells and crops images to a fixed ratio. The result violates the frozen-page and no-clipping guarantees in ADR-0013.

## Decision

For newly composed editions, a placement range refers to the ordered, structured body blocks emitted by ADR-0010, not a separately filtered/flattened text list. The composer's reserved height includes the actually rendered furniture, text and bounded image preview for that part. A printed preview is small and uncropped; the full image remains in the article reading view. When a part cannot fit, it continues to a named page rather than overpainting another placement. If one body block cannot fit even on a fresh page, the entire item is retracted and recorded as `cut_unplaceable {section}` rather than a false `cut_cap`; any pre-solve `cut_claimed_by_section` for that item is retracted too. A renderer may never use clipping to hide a geometry mismatch. Old editions remain immutable and render with their existing contract. The edition detail API exposes the existing stored `composer_version` so the reader interprets old and new placement ranges correctly; regenerate and pin the generated client. Keep the existing six block kinds and stored placement fields unless implementation proves that they cannot express this contract; any further schema or API change returns for review before implementation.

## Consequences

### Positive
- A page cannot silently lose an image or mis-slice a list when it splits a story.
- The server's frozen geometry and the browser's drawing obey one block sequence and one height contract.
- Previous editions and their URLs remain unchanged.

### Negative
- Accurate measurement may add continuation pages for image-heavy stories.
- Post-solve unplaceable stories do not get a second selection pass for later sections; a later edition may try again with a different page plan.
- Renderer changes and measurement changes must be tested together in a browser, not independently.

### Neutral
- Embedded videos, promotional-copy cleanup and image caching are separate follow-on decisions.

## Alternatives considered

- **Only add `overflow: visible`:** would expose the text but paint over other stories; not a page-layout fix.
- **Only use `object-fit: contain`:** would prevent an image's own crop but not keep its cell from clipping it.
- **Re-page historical editions in the browser:** would break frozen editions and change previously published pages.
- **Use text-only continuation indices and translate them in the reader:** duplicates logic and still cannot reserve image/list height reliably.

## References

- User-provided A6 screenshot: `harness-local/tmp/brokenarticle.png` (local, not committed).
- `backend/app/composition/layout.py` (`item_blocks`, `_rows_per_block`, placement ranges).
- `frontend/src/lib/layout/page.ts` (`partBlocks`), `frontend/src/lib/reader/PlacedSheet.svelte`, `frontend/src/lib/renderers/Media.svelte`.
