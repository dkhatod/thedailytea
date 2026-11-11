# ADR-0073: the printed page is the witness

- **Status:** **accepted by the owner** (2026-11-11). Acceptance is not implementation: the chain below
  is what the code does, and its limits are named in `docs/studies/slice-state.md` - the phone plans
  cycle, the intermediate surface, no edition, and the identity rules that are still evidence-gated.
- **Date:** 2026-11-10.
- **Deciders:** the owner (acceptance), the S1 slice work (drafting).
- **Related:** ADR-0072 (build alongside), ADR-0070 (a body prints only when it is whole),
  ADR-0067 (a device is a page shape with measured rows), ADR-0066 (a look may vary type and
  plate), `docs/studies/slice-s1.md`, `docs/studies/slice-pagination-numbers.md`.
  Code: `backend/app/composition/intent/` (`contract`, `pagination`, `geometry`, `plan`,
  `ledger`, `report`, `gate`), `scripts/slice/` (`build.py`, `probe-dom.mjs`,
  `shoot-pages.mjs`, `manifest.py`, `surface/`).

## Context

This pass found five published numbers that were not bound to the thing they were about. Each
one passed every test it had:

- `long-read` A4 page 6 printed the running title **"The OpenAI Saudi spy caper"** over blocks
  21–24, the *previous* story's tail; the segment for that title starts at block 35. Nothing
  compared a page's title with the block it sits above.
- `image-heavy`'s front printed one sentence twice: as the item's `deck` and as `note[0]`.
  Nothing compared the deck with the page's own rows.
- The phone front held **0 readable lines** on 311 of 493.3px: two credit stubs spent the room
  reserved for the reader's start, and the plate kept the rest.
- The plan wrote a continuation cue on every page and the renderer read a field nothing wrote,
  so **0 `.jump` elements** existed in any snapshot while the plan said each page had one.
- The generated gate wrote the image's repo-relative path into `<img src>`, so every picture on
  it resolved one directory too deep, and a sidecar could vouch for an image it did not sit
  beside, on a page it did not name.

The common shape: a claim (a title, a sentence, a full page, a cue, an image, a counter) was
stated in one place and never checked against the artifact it claimed about. Each was found by
measuring the drawing, not by reading the plan.

## Decision

**We will treat the *printed page* as the witness, and every arrow from the plan to the reader
as a computation rather than a transcription.**

The chain is fixed, and each arrow is computed:

```
printed material  →  plan  →  browser  →  saved pixels  →  manifest  →  generated gate
   (source)          (rows)    (DOM)      (measure/capture)  (states)    (page)
```

1. **Every number on a page comes from a record.** The gate page, the manifest and the captions
   are generated from the artifacts they name; no caption is typed, and a record that cannot
   name its plan, surface, image and page is refused, not shown.
2. **A claim is checked where it is consumed.** A running title is compared with the page's
   first body block (`ledger.identity`); a deck with the page's own rows
   (`deck.repeated-in-note`); a cue with the drawn element (`page.jump-missing`); an image with
   the file beside its sidecar (`stale-sidecar`); a picture's box with the plan's declared box;
   a page's height with its box.
3. **Fail closed.** A record that is not bound, a page taller than its box, a probe off, a
   ledger that cannot account for a block: the artifact is refused and the exit code says so.
   A summary may never disagree with the records it summarises (the gate printed "0 over-box"
   beside two refused over-box records; the manifest refused a *safe* reserve with exit 1).
4. **A witness may not write the plan.** A measurement may refuse the plan, never author it.
   The furniture case is the example: `geometry.furniture_front`/`furniture_reading` are
   *authored* page-box numbers, and the render checks them (`page.furniture-mismatch` when the
   reserve is short, `page.furniture-reserve-long` when it is generous). Feeding the render's
   measured chrome back into the paginator would make the next render judge itself, and a page
   that is wrong in the same direction twice would pass. When the numbers change, a human
   changes them from a dated measurement and records both values — as this pass did when the
   continuation cues started printing (A4 reading 51.5 → 139.5, phone front 221.4 → 232.7,
   phone reading 64.6 → 152.5, dated in the constant).
5. **An exclusion is not a fix.** A snapshot that prints over its box stays in the supported
   set; the overflow class is found and fixed (`synthetic`'s running head wrapped to a second
   line: 44.2px against the 29.4px the box carries, +14.8px on four of five phone pages). If a
   class proves genuinely unsupported, it is named in this ADR with the block that triggers it
   and the record stays refused.
6. **One author per fact.** A cue is the page's, not a region's; a note and a deck do not both
   print one sentence; a section mark and a story title do not both print an opener; identity
   is read from the whole segmentation, not from where the paginator happened to cut.

## Consequences

### Positive

- The five failures above are now refusals with tests, and the measured round is reproducible:
  `build.py` → `probe-dom.mjs` → `build.py --measured` → `probe-dom.mjs` → `manifest.py`.
- The gate can be believed: a page on it is a page whose plan, surface, image hash and rendered
  height were compared with the artifacts, and whose `src` resolves from the gate's own
  directory.
- A page's identity, cues, deck and pictures are all checkable from the saved DOM, so a
  regression in any of them fails a named check rather than a screenshot review.

### Negative / costs

- More artifacts to keep current: a stale plan now refuses the gate, so a pass must re-probe
  after changing anything the renderer draws. This is intended.
- The page box carries taller reserves than before (two cues per continuation page), so a page
  holds less text: `long-read` went from 11 to 12 A4 pages, `image-heavy` from 14 to 16.
- A record that cannot be bound is not shown at all: a missing sidecar field hides the picture
  rather than showing it with a caveat.

## Not decided here

- Visibility, clipping and perceived reading order are still not proved by any check (the probe
  records a non-zero box; it does not judge legibility).
- Offline image loading is unmeasured.
- `synthetic` proves the overflow *class* is caught, not that every future material is safe.

## Test

`make verify-fast`, plus the measured round above on all four snapshots at 1440 and 390:
8 records current, 0 over-box, every page 1122.5px (A4) or 844.0px (phone), cues on 10 / 14 / 3
pages, `ledger.identity` / `deck.repeated-in-note` / `opener.repeated` / `identity.mixed`
recorded where they apply. Falsification for each fix is in the commit that carries it.
