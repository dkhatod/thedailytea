# ADR-0017: The page is columnar, and media is grouped in panels

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed
- **Date:** 2026-10-20
- **Deciders:** paper owner (page model, picture-only panels); implementation
  pending design approval
- **Related:** `docs/paper-page-design.md`, ADR-0013, ADR-0016,
  `docs/composer-design.md` §§5, 11, 13, `docs/layout-and-rendering.md` §4

## Context

The composed page is a run of full-width blocks. On a real first edition, body
text printed through the next headline and a photo was clipped by its cell. The
page also reads as a stack of posts: no lead, no columns, no department for
video or audio. The planner's own objective asks for hierarchy, but the block
shapes cannot express it, and the media types the plugin roadmap adds (YouTube,
Spotify) have no grouped destination.

Two decisions follow. A story must be set in columns with measured pictures, and
media must appear as a grouped panel rather than as an item inside a story.

## Decision

For newly composed editions, we will:

1. **Measure stories in columns.** A story block declares its text column count
   and the width those columns give. Height is computed from that width, so the
   stored rows match what the browser draws.
2. **Reserve everything a page prints.** Headline, byline, deck, body blocks,
   picture boxes, captions, pull-quotes, float clearance and jump lines are all
   part of the measured height. A block that does not fit is continued, never
   clipped.
3. **Print in the measured face, at the role's size.** The page sets body copy
   and headlines in `source-serif-4` at weights 400 and 700, the faces the
   committed metric tables describe, at the edition's frozen size and leading. A
   block's role decides the headline size — 38px for the lead, 22px for a story,
   17px for a brief — and a lead also prints a kicker, its deck and its byline.
   A system serif as fallback draws a different number of lines than the composer
   reserved.
4. **Charge a height where it prints.** The jump line is charged only to a part
   that splits; a floated cut costs the area it displaces rather than its whole
   box; a heading is measured bold, a pull-quote at the 16px it is set in, and a
   list at its indented measure.
5. **Fill a band before continuing.** Blocks that share a band are placed on the
   page together — the lead and its rail — and only then do the parts that need
   another page follow. A story that continues must not take the band a rail
   beside it still needs; that rule is what makes a front page look like one.
   The part that lands on a later page takes the whole grid width, not the
   narrower span of the story's first part.
6. **Print pictures large and uncropped.** A lead plate spans the story; a
   floated cut is one third of its column wide and text wraps beside it. Both use
   a reserved box and `object-fit: contain`.
7. **Add a panel block.** A panel groups items of one media kind, with a header
   that states how many items it prints, a per-block `max`, and atomic picture
   tiles that carry a duration only. Its items' titles, sources and play
   affordances live in the article view.
8. **Never split a panel through a tile.** A panel that does not fit moves to the
   next page of its section, or sheds its last tile; a continued panel repeats
   its header.
9. **Order by hierarchy.** The largest block on a page is placed first; a rail or
   panel may not outrank the lead.
10. **Version the contract.** A new `composer_version` marks columnar editions.
   Old editions keep their old rendering and are not re-paginated.

## Consequences

### Positive

- A page reads as a newspaper: a lead, support, readable measure, real pictures.
- Video and audio get one cohesive home per edition instead of scattered cards.
- The composer can prove a page fits, because every printed element has a
  measured height.
- Plugin types plug into panels without a renderer registry or a new page model.

### Negative

- The measurement contract grows: float clearance, panel headers and tile grids
  are new heights the solver must reserve.
- Fewer stories fit a page once pictures and columns take their share; story
  tails move inside the paper more often.
- Picture-only tiles hide titles on the page. A reader must open the item to
  learn what it is, which is a deliberate trade for a calmer page.
- Body and headline type is now a bundled webfont (`source-serif-4`) rather than
  the reader's system serif, so the paper ships more font bytes and no longer
  inherits the host's typography.

### Neutral

- Rail and panel blocks are additive to the schema-3 block model; the stage list
  does not change.
- Embedded players, media downloads and image caching stay deferred.

## Alternatives considered

- **Keep full-width text and only enlarge photos:** the line length stays
  unreadable and the page still reads as a feed.
- **Let each source define its own card:** two blocks drawing one channel could
  disagree, and the page would look assembled from parts.
- **Show titles under every tile:** rejected for the first slice; it crowds the
  band and duplicates what the item view already says.
- **One panel per source:** rejected for now; grouping by media kind is the
  reader's mental model (watch, listen), while a source is a plumbing fact.
- **Float the cut at half a column inside a narrow span:** what shipped first;
  beside a 216px column it left a 98px measure, so words stacked two a line. A
  third of a column, in a full-width continuation, matches the study.
- **Let the page print in the system serif (Georgia, Times):** cheap and
  platform-native, but the composer measures `source-serif-4`, so the browser
  drew a different number of lines than the page reserved. That produced both
  clipped cells and pages ending rows short; no constant can correct a line count
  that belongs to another face.
- **Re-paginate old editions in the browser:** breaks frozen editions.

## References

- `docs/paper-page-design.md` (the design this ADR authorises)
- `docs/mockups/reader/newspaper-front-page.html` (A1/A2 study at the frozen box)
- ADR-0013 (composer owns the page), ADR-0016 (measured placements; its preview
  size is superseded here)
