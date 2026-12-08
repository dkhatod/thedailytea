# ADR-0024: The In Brief rail prints at the 13 px step, clipped in the face it draws

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed
- **Date:** 2026-10-23
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0048, ADR-0020 (a front-page teaser points inside),
  ADR-0021 (a picture prints at its own size), `docs/page-contract.md` §4, §6,
  `docs/in-brief-rail-design.md`

## Context

The In Brief rail matched the mockup in structure (the two-row "In Brief"
block header, the micro source line on its charged row, the faint
separators) but not in presence: the brief role printed at 17 px, the same
size as the lead body it teases, in six body lines, in the roman body face.
The mockup's rail reads as a rail because its entries are visibly smaller,
denser, and set in the italic cut of the body face. The user's 2026-10-21
reversal of the structure-only direction asked for that: the role moves to
the ladder's 13 px step, entries pack by content, and the body prints
italic.

Three constraints shaped the change:

1. **A row is charged per printed line, not per size.** The composer charges
   one grid row per text line (a 26 px reader row), so shrinking type alone
   saves zero vertical space. The compactness comes from the clip moving 6
   to 4 lines, and from the renderer drawing the brief body at a tight 1.42
   leading inside the charged rows: four lines at 13 px / 1.42 (~18.5 px
   each) fit in a 26 px row, so the drawn text can never overflow what was
   charged.
2. **The composer measures what the renderer draws.** The composer can only
   clip in a face it has metrics for, and the metrics tables are committed
   artifacts generated from the same WOFF `@fontsource` ships to the
   frontend. Italic advances differ from roman, so "charged at exactly what
   prints" (ADR-0021) extends to the *face*, not just the size: the italic
   cut must ship its own table, and the clip must be measured in it.
3. **The pull-quote believed it was reading the body step.** The quote was
   measured against `ROLE_TYPE_PX["brief"]` on the assumption that the brief
   key *was* the 17 px body step. Moving the key would have silently
   resized every pull-quote in the paper.

## Decision

1. **The role moves.** `ROLE_TYPE_PX["brief"]` and `["rail"]` move 17 → 13
   in `backend/app/composition/page_contract.py`; the composer's per-role
   title size, the edition's `geometry.contract.type_px`, the checker's size
   set, and the renderer's `ROLES` map all read from that one place, so the
   move lands everywhere at once. The lead (38), story (22), panel (17), and
   tile (10) roles do not move.
2. **The budget recomputes.** `BRIEF_BODY_LINES` moves 6 → 4;
   `BRIEF_ROWS_MAX` recomputes from the constants (2 headline + 4 body + 1
   source + 1 clearance = 8). Four lines of 13 px / 1.42 carry the visual
   mass the mockup's two-three lines of 11.5 px carry. The renderer draws
   the brief body in `Source Serif 4` italic at 13 px / 1.42; the reader
   size setting keeps acting on lead and story only.
3. **The italic table ships with the composer.**
   `scripts/gen_font_metrics.py` gains the italic cut
   (`source-serif-4-latin-400-italic.woff` →
   `backend/app/composition/metrics/source-serif-4-400-italic.json`);
   `TypeSpec` gains an `italic` flag that `FACE_FILES` keys on; the brief
   clip is measured in that face. The webfont was already imported by
   `layout.css`, so the browser draws the same face the composer measured.
4. **The pull-quote is pinned to the body step.** A new named constant
   `BODY_PX = 17` is the quote's size; the brief key is no longer its
   measurement. A move of the brief role can no longer move the quote.

## Live-usage correction: layout and pixel charging

The subsequent live edition (`harness-local/tmp/brokeninbrief.png`) showed
that the original typography-only result was insufficient. A full-width lead
pushed the four-column rail below it; the label condition then omitted In
Brief. Two entries each reserved 208 px while visible content ended around
144 px. The user confirmed the existing mockup's right-hand rail as the target.

- An opening non-empty lead plus an authored brief/rail block must use the
  8+4 arrangement. This is a role constraint before scoring, not a global
  objective rewrite: the old fill score rewarded the bottommost occupied row
  even when most of the width beside it was blank.
- Compact entries carry `display.brief.compact = true`. Their headline/body
  leading is 16/19 px; micro leading is 15 px; gaps are 4 px and clearance
  is 8 px. The composer sums the headline, italic body, reserved micro pointer
  and clearance in pixels, rounds once to page rows, and adds one source row.
  The source is clipped in uppercase Inter 10 px to one line. The eight-row
  bound remains a maximum, not an entry's fixed size. This supersedes the
  original one-small-type-line-per-grid-row premise above.
- Each entry is atomic, source included. Its group label is charged on the
  first entry and repeats after page spill. Section furniture can replace the
  label only when the brief group itself opens that section.
- The renderer selects the new spacing only for the stored compact marker,
  preserving the draw of older editions. Newlines in the measured body are
  preserved in the draw, and the paragraph renderer's normal 10 px margin is
  removed only inside compact briefs.
- Regression proof uses `solve()`, not just authored `[8,4]` placements. A new
  synthetic frontend fixture is regenerated by the real backend solver and
  checked for exact equality in pytest. Playwright measures the heading,
  right-hand rail, italic type, pointer and cell slack with fonts loaded.

## Consequences

- Editions composed before this change remain valid history: they stored a
  6-line clip at 17 px in the roman face, and the renderer prints what the
  composer stored, at the face and size the placement was charged in. The
  corpus fixture `harness/corpus/page-contract-edition-no1.json` is
  untouched evidence of that.
- `docs/page-contract.md` moves with the code: the brief row, the ladder
  description, and the constants table. The contract checker derives its
  limits from the same module, so it needs no separate edit.
- The reader-size setting no longer touches the rail: a page whose body is
  set large still prints a rail that reads as a rail.
