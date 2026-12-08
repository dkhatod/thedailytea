> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# A paper that does not lose text or crop previews

> Source of truth for: block ownership, measurement and continuation rules.
>
> **Status:** superseded by `docs/paper-page-design.md` for the preview size
> and page shape.
> The block-index, measurement and continuation rules below still stand.
>
> **Scope:** newly composed editions only.

## Intent

The reader saw page A6 of edition No. 1: one article's text ran behind the next headline and the next article's photo was cut by the cell. The first page also had a large gap below the masthead. The goal of this slice is trustworthy frozen pages: each placed part contains exactly the blocks it owns, within its measured cell, with visible continuations. The paper uses small, uncropped photo previews; the article reading view retains full images.

This is the first of separate efforts. Later efforts will remove identifiable promotional material from newly ingested article versions, handle embedded media, and improve editorial hierarchy and paragraph rhythm. Do not conflate them with this correctness fix.

## Evidence and constraints

- User-provided reproduction: `harness-local/tmp/brokenarticle.png`, A6, Oct 20 edition No. 1 (local, not committed). The Blackbird Spyplane feed entry `on-having-zero-motion` is another real-content case: five images and a Vimeo iframe in its RSS body; the current converter emits text and image blocks but not an embed.
- `backend/app/composition/layout.py`: `item_blocks` excludes image blocks and expands lists into several strings; the solver writes `block_start` / `block_end` in that filtered sequence. `frontend/src/lib/layout/page.ts` slices the *original* body array using those indices. The current measurement uses text-line counts, not the rendered height of media, headings, title or spacing.
- `frontend/src/lib/reader/PlacedSheet.svelte` clips every placement (`overflow-hidden`). `frontend/src/lib/renderers/Media.svelte` uses `object-cover`. The first page reserves both masthead and section-band rows, but only draws the masthead; confirm the visual gap in-browser before changing its allocation.
- `docs/composer-design.md` §§5, 8, 11–12: deterministic frozen pages, no clipped text or cropped images, continuations with destinations, renderer and measurer agreement. `docs/data-model.md`: editions and item versions are append-only. Old editions are not repaired or re-paginated.

## Agreed behavior

1. A newly composed paper prints each included body block exactly once and in source order. A part's stored range addresses the same ordered sequence that the reader renders. An image belongs to a part and cannot be lost by text-only indexing. A list remains one display block unless a tested split rule explicitly says otherwise.
2. The print-page photo is a bounded, uncropped preview. Its fixed-size preview box is reserved in the frozen page plan; `object-fit: contain` shows the complete image inside that box, without stretching it. The distraction-free article reading view shows the full image without a forced aspect-ratio crop. An image that does not fit moves intact to a continuation rather than painting over the next story. An unavailable image has a bounded placeholder and source link, not a broken layout. Do not rely on post-render DOM measurement to change page assignment.
3. Text measurement includes the title and printed furniture on part 1, and the rendered space for paragraphs, headings, lists, quotes, images and continuation markers on every part. One canonical measurement contract is used by the solver and renderer; validate it in a real browser at desktop and phone scale. A tolerance must be an explicit reserved amount, never hidden overflow or text clipping.
4. The first page draws only furniture that the composer reserved, including its section band if one is reserved; no decorative margin may consume content rows. Retain semantic reading order and no-JS/print access.
5. If an included item cannot fit even as a continuation, retract all of its parts and record `cut_unplaceable {section}`; retract any earlier-section claim that was made before the solve. Do not print a partial item or label a geometry failure as a section cap. A later edition may try it again; this slice does not re-run selection across sections after solving. Preserve deterministic results for identical inputs.
6. Publish corrections as new editions. Edition No. 1 and its links remain unchanged. No mutation of `editions` or `item_versions` and no retroactive reader-side pagination. The existing `editions.composer_version` distinguishes old text-only placement indices from the new structured-block index space. Expose that stored value on the edition detail API and render old parts by their old contract; new editions use the new contract. Do not infer the version from null placement fields (some old editions already have placements).

## Non-goals

- No cleanup or rewriting of source prose in this slice. Promotional block removal is an ingestion/versioning task using real keep/remove examples; it must not change historical item versions.
- No iframe/video ingestion, remote image caching, new renderer registry, or arbitrary photo layouts. Embedded media needs a later source and presentation policy.
- No changes to section selection, ranker reasons, page budgets, presets, or settings UI. A visual hierarchy pass follows once paper geometry is reliable.

## Proof

- Build a minimal synthetic body shaped like A6: paragraphs, a list and an image, followed by a second headline and image. Tests must show non-overlapping placed rows, exact block coverage without omissions/duplication, full preview within its cell, and valid jump pointers. Add a second synthetic fixture with an image between text blocks and a multi-entry list to catch the index-space mismatch.
- In Chromium, compare rendered bounds of every placed part with its cell at the frozen page dimensions, including image and jump line; no text or media may cross into the next placement. Inspect opening-page furniture separately. The acceptance screenshot is a *newly composed* edition based on the same source mix as A6, not a rewrite of the broken original.
- Pin `composer_version` in the OpenAPI contract and generated client; test one pre-change placed edition and one post-change edition for stable part ranges. Run the existing backend composition/renderer tests, frontend rendering tests, `make verify-fast` and `make verify-full`. A failed image load must leave a bounded, legible placeholder, not change pagination.

## Builder discretion and gates

Prefer the smallest shared block contract over parallel text and body indices; use native `object-fit: contain` for previews. Determine the exact row accounting and preview bounds from the current frozen geometry and typography rather than adding a new media platform. The read-only edition API must expose its already-stored `composer_version` to separate old and new part semantics; regenerate its client and pin the contract. If any *additional* API/schema change is genuinely needed, stop for review; do not slip in a migration. Changes under composition and renderers are gated by `harness/harness.toml`; review ADR-0013 and the proposed `docs/adr/0016-measured-uncropped-paper-placements.md` before implementing this contract change. Do not start implementation until this design is approved.
