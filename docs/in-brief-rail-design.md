> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# The In Brief rail: compact, content-sized entries

Status: built and verified under TASK-DK0048, including the live-usage

correction. The user confirmed the existing mockup's right-hand rail as the
target; no new mockup was needed. The original typography change alone did
not fix placement; the follow-up corrected the solver and the row charging.

## Intent and why

The live front page (screenshot: `harness-local/tmp/inbrief.png`) shows the In
Brief rail competing with the lead instead of stepping back from it:

1. A brief's headline and body print at 17 px — the lead's body size — so a
   brief headline is as large as the copy of the story it teases.
2. Every entry runs close to the full 10-row brief budget, so the rail reads
   as three uniform slabs with air between them.
3. Entries are separated by air only; the mockup closes each entry with a
   faint rule.

The reference (`docs/mockups/reader/newspaper-front-page.html`) sets brief
type at 14.5/11.5 px over a 17 px lead body, sizes each entry by its content
(bodies of two to four lines), and rules each entry shut. The user asked for
the rail to be more compact, smaller, and to read as a rail.

## What the user decided

- **(a) Shrink the rail type.** The brief role moves from 17 px to 13 px —
  the fourth step of the frozen five-step ladder (38/22/17/13/10). Headline
  and body both move. This is a page-contract change: `ROLE_TYPE_PX`, the
  contract document, the checker, and the renderer's fallback.
- **(b) Entries pack by content.** An entry charges the rows it prints, not a
  fixed cell. The initial 13 px implementation still charged one 26 px grid
  row per small-type line, leaving visible gaps. Compact entries must instead
  charge their drawn pixels, including source, pointer and spacing.
- **(c) Preserve the reference's region.** A lead and authored brief/rail
  block form an 8+4 pair. The named In Brief area stays beside the lead,
  not below a full-width story. The heading belongs to the brief group.

## Decisions left to the builder (builder's calls — reject any of them)

1. **Body clip: 6 → 4 lines** (`BRIEF_BODY_LINES`). At 13 px, four lines of
   body carries the same visual mass the mockup's two-to-three lines of
   11.5 px carry. Six lines of 13 px would still print more body than the
   mockup rail ever shows. The max stays a maximum: the composer clips at 4
   and charges what prints, so a two-line brief still charges a two-line
   brief.
2. **Headline: 2 lines, bold, at 13 px.** The mockup's h4 is bold by
   default. The ladder cannot express the mockup's 1.26 headline/body ratio
   with both steps under 17 (17 is the complaint), so the 1:1 size with
   weight carrying the hierarchy is the closest legal approximation.
3. **Italic body.** The user asked for it (2026-10-21, overriding the
   builder's original no-italic call). The composer can only measure what is
   bundled: `source-serif-4-latin-400-italic.woff` ships in `@fontsource`
   (already imported by `layout.css`), so the change is: extend
   `scripts/gen_font_metrics.py` to emit `source-serif-4-400-italic.json`,
   give `TypeSpec` an `italic` flag that `FACE_FILES` keys on, and measure
   the brief body (not the bold headline) with it. The renderer draws the
   same italic face, so charged and drawn agree. Headline stays roman bold.
   Italic is width-only here: the metrics tables carry advances, and a row
   of italic type is a row of roman type at the same size and leading.
4. **Separators are renderer furniture.** The renderer draws a
   `border-bottom: 1px solid --rule-faint` under each brief, none under the
   last, in the spacing that already exists between entries
   (`BLOCK_GAP_UNITS`). No new row charge: a hairline on the edge of the
   entry's last printed row costs no row of its own, the same way the block
   header's rule does not.

### Where the space actually comes from (builder check)

The live screenshot `harness-local/tmp/brokeninbrief.png` disproved the
initial claim that tight drawn leading alone packs entries. An entry reserved
208 px while its visible children ended around 144 px. Drawing smaller text
inside the same box leaves more blank space; it does not move the next entry.

New entries use `display.brief.compact = true` to select the pixel-charged
spacing specified by `docs/page-contract.md` §5. Their headline/body leading
is 16/19 px, micro leading is 15 px, gaps are 4 px, and clearance is 8 px.
Headline, body, reserved pointer and clearance are summed and rounded to rows
once; the source retains one row and is clipped to one measured micro line.
The entry is one atomic placement. Legacy entries without the marker keep
their previous spacing.

The solver treats the opening lead/right rail as an 8+4 role constraint,
not a soft score preference. The brief label survives both a later band and
page spill; it yields to section furniture only when the brief opens the
section itself. No global scoring rewrite is needed.

The brief body therefore does **not** follow `--reader-size` / `--reader-leading`:
those are the lead/story reading settings, and the rail is a structural
unit at its role size. The reader size keeps acting on lead and story.

### Two frontend facts the contract edits must cover

- Headline sizes on the reader come from the **static `ROLES` map** in
  `src/lib/layout/page.ts` (`brief`/`rail` `titlePx: 17`, `titleLeading: 1.2`),
  not from the edition's type map. It moves to `titlePx: 13,
  titleLeading: 1.2`, alongside `CONTRACT.typePx` brief 17 → 13.
- **The pull-quote is coupled to the brief key.** `layout.py _measure_rows`
  measures a pull-quote at `ROLE_TYPE_PX["brief"]` on the assumption that
  that key is "the 17 px body step". Renaming the brief key to 13 would
  silently resize every pull-quote in the paper. The quote measurement
  must read the body step explicitly (a named `BODY_PX = 17` constant in
  `page_contract.py`) so the brief move cannot touch it. Pull-quote
  rendering is unchanged.

Unchanged: the jump line (solver-charged, micro type), the source line
(one charged row, micro type), the "In Brief" block header (two charged
rows), the eight-row upper bound, and the lead/story/deck/pull-quote sizes.
Compact clearance is part of the pixel charge, not an extra empty grid row.

## The contract edits

- `backend/app/composition/`: new metrics table
  `source-serif-4-400-italic.json` (generated), `typography.py` `italic`
  flag on `TypeSpec` and in `FACE_FILES`, `layout.py _reading_unit` measures
  the brief body italic.
- `backend/app/composition/page_contract.py`: `ROLE_TYPE_PX` brief and rail
  17 → 13; `BRIEF_BODY_LINES` 6 → 4. `BRIEF_ROWS_MAX` recomputes (10 → 8)
  from the constants; the checker (`brief_rows` violation) follows it.
- `docs/page-contract.md`: §5 the Brief row (2 headline + 6 body + 1 source
  + 1 clearance = 10 rows → 2 + 4 + 1 + 1 = 8) and the "at most six lines of
  the author's own text" sentence; §6 the ladder ("17 px body (also the
  brief…)" → the brief prints at the 13 px step); the role-size line
  (brief 17, rail 17 → 13, 13).
- Frontend: `CONTRACT.typePx` fallback in `src/lib/layout/page.ts` brief
  17 → 13 (plus `page.test.ts`). Newly composed editions carry
  `geometry.contract.type_px` from the backend, so the renderer picks 13 up
  on its own; the fallback covers older fixtures.
- `scripts/check_page_contract.py`: follows the constants; verify it does
  not hard-code 17 or 10 anywhere.
- Keep historical fixtures unchanged. A new synthetic fixture,
  `compact-brief-edition.json`, is generated by the real solver through
  `backend/tests/brief_rail_fixture.py`. A backend test checks regeneration
  equality; Playwright checks the resulting label, right-hand placement,
  italics, pointer and reserved-versus-drawn height.
- Tests: update the brief-charging expectations in
  `backend/tests/test_composition_layout.py` (13 px metrics, 4-line clip,
  new max), add a regression test that a short brief charges fewer rows than
  a clipped one (the (b) guarantee), and the checker's new max.
- ADR-0024: draft alongside, in the pattern of ADR-0019/0020 — "a rail brief
  prints at the label step, charged at what it prints". A human merges it
  with the code.

## Verification

`make verify-fast`, then `make verify-full`. Compare the real-solver browser
fixture with the reference, including a screenshot and measured cell slack.
Use only synthetic content for the committed fixture. Existing user editions
remain immutable; new compositions receive the correction.

## Status

Built under TASK-DK0048 with the user's approval of (a) and (b) and the
builder calls: 13 px step, 4-line clip, tight leading, pull-quote pinned to
`BODY_PX`. Live usage then exposed the placement and row-charging defects
(see “Where the space actually comes from”); the follow-up shipped the 8+4
role constraint, the group label rule and the pixel charging, and the
task's full suite passed (833 backend/harness, 374 Vitest, 80 Playwright).
ADR-0024 records the final calls; a human merges it with the code.
The corpus fixture keeps its old 6-line / 17 px briefs untouched: editions
are immutable history, and the renderer prints what the composer stored.

## Non-goals and anti-goals

- No change to lead, story, deck, pull-quote, or section-band type.
- Not a general "rail theming" pass: this is the brief reading unit only.
- Anti-goal: the rail must not look like the lead. If an entry still reads
  at lead size after the change, the change failed.
