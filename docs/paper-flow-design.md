> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# The paper flows: allowance, quiet notes, and three previews

> Source of truth for: what a quiet section prints in the paper, how
> cross-references survive a shared sheet, what overflow does, and the two
> questions the settings preview answers. ADR-0047 records the decision.
>
> **Amended by ADR-0051:** non-empty sections start on fresh sheets, not shared
> sheets. A ceiling that prevents complete placement fails the composition
> rather than returning partial pages. Quiet notices remain printed and count
> as content in the page check. Sparse sharing is a later design.
>
> **Corrected 2026-11-02, after reading the composer.** This design first
> assumed a section's pages were a *reservation* that had to be removed. They
> never were: `_over_budget` counts pages a section starts a unit on,
> `start_section` already shares the previous sheet (ADR-0018), and a section
> with nothing to print costs nothing. The waste the owner saw is real, but it
> is in the *paper's silence*, not its paper stock: a quiet section is invisible
> in the pages, and its notice lives in reader chrome that never prints.
> `docs/composition.md` §9 and `docs/layout-and-rendering.md` §6 promised a
> rendered empty state that no code ever drew. Rules R1 and R2 below therefore
> describe the code as it stands, not a change.

## 1. Why

Two complaints, one cause.

**A quiet section should cost one line, not a sheet — and it already costs no
sheet.** What it costs is something worse: silence. The pages skip it, and the
notice that says why sits in the reader's chrome, which is not part of the paper
and not printed. The owner's words: "There's no point to have empty space in our
paper just to do so, unless an article ends early and a new section starts."
That rule is already how the composer works; the paper is silent, not empty.

**A preview must answer two different questions.** The settings preview runs a
real compose, so it can only show *what tomorrow prints*. That is honest and it
stays. But it cannot show *what this section looks like when it is full*, and
it cannot separate "quiet today" from "broken source" — both look like a hole.

The sentence §9 promised has a good reason: a reader should never guess whether
a section was empty or never set up. The sentence is the part worth having, and
it was never rendered. Keep it, place it in the flow, and correct the docs.

## 2. Goals

- A quiet section says so in one line and frees its paper for the next section.
- A section's page number is an **allowance**, not a reservation.
- The printed paper has no empty sheets and no blank half-pages between
  sections.
- The settings preview can show the paper as it will print **and** as each
  section could look at its fullest.
- Cross-references stay correct after a reflow, because sections point at each
  other (a front page may name a story in Books).

## 3. Non-goals

- Synthetic or placeholder content in any preview. Every picture is real items.
- Automatic type scaling to fill a page. The shape is the reader's, not the
  arranger's.
- Per-section flow overrides. Flow is a paper-level fact; the allowance is the
  only per-section knob.
- New page sizes, a new grid, or new looks.
- Changing what "Compose now" means.

## 4. The rule set

**R1 — An allowance is a cap, counted in the pages a section starts a unit on.**
That is what `_over_budget` does today: pages where something begins count, a
page shared with the section above costs nothing (ADR-0018), and a story's
continuation page belongs to the story (ADR-0019). No change to accounting.
Only the surface's wording changes: "up to N pages of type" in place of a bare
"Pages", so nobody reads a reservation into a cap.

**R2 — Content flows; sections share pages.** A section fills its allowance from
wherever the paper stands. When its content ends, the next section starts on the
following row — the same page if there is room. `pages` stays a cap: a busy
section never silently grows.

**R3 — A quiet section prints one line where it would have been.** The composer
emits a note placement: the section title and the section's own `empty` copy
(reader-written, default "Nothing new today"), one line plus its rules. The next
section continues on the same row, so the paper still spends no sheet on it.

`quiet_sections()` and `QuietNotice` stay: the chrome keeps telling a reader who
scrolls past the pages what was quiet. The page note is the same fact, printed.

**R4 — Overflow may continue later (setting, `overflow`).**

| Value | Behaviour |
|---|---|
| `"strict"` | Items past the allowance are cut as today (`cut_moved_for_space`, `params.reason = "budget"`). |
| `"continue"` | Items past the allowance print later, in pages the rest of the paper did not use, marked as a continuation ("continued on A6"). |

Default: `"continue"` for a layout written from a preset after this change,
`"strict"` for any layout that does not say. No existing paper changes shape
without its owner asking. The setting is one sentence in the surface: "Let a
full section's extra stories print later, in pages the rest of the paper did not
use."

**Space flows forward; content flows forward only when asked.** R2 frees space
for the *next* section, never for an earlier one, so the order a reader designed
holds on quiet days. A busy section reaches later space only through R4, which is
the reader's choice.

**`pages: None` ("As needed") stays, last section only.** With R1 it now reads as
"take the rest of the paper": no allowance, until the edition ceiling. The
`sections[-1]`-only rule from `docs/extension-seams.md` is unchanged.

**R5 — Cross-references resolve after the paper is laid out.** Sections are
connected, not isolated: a `contents` block with `from_sections` names the page
of a story in another section, and a brief may point at the story's full page
(`ADR-0045`; `_number_parts` in `backend/app/composition/plan.py` already runs
after pagination). Flow makes this load-bearing, so the rules are explicit:

- A pointer names a page only when the target prints on a **different, later**
  page. A target on the pointer's own page is skipped and the block tries its
  next target, because a contents line that says "this page" is noise.
- A pointer whose target printed nowhere is not drawn, as today. Its target may
  have been quiet or cut; the section's own note already says why.
- A quiet section named by a contents block prints as "Books — quiet today"
  without a page letter, so the paper still promises what is inside.
- A continued story names its origin ("from A2") and its first part names where
  it continues ("continued on A6"). Both page letters are frozen with the
  edition.

**R6 — Print prints content.** The print stylesheet and the page list use
`plan.page_count` only. A sheet with no placements is not emitted, so an empty
section can never produce a blank printed page.

## 5. The three previews

`POST /v1/profiles/{id}/editions/preview` gains `mode`:

| Mode | Window | Seen state | Supply | Answers |
|---|---|---|---|---|
| `"today"` (default) | as authored | respected | the reader's own items | "What does tomorrow print?" |
| `"fullest"` | off | off | the reader's own items | "How much could this section hold?" |
| `"sketch"` | off | off | the reader's items, copied and reworded | "What does a full one look like?" |

All three use the same caps, the same page budget and the same layout, and all
three answer with a per-section reading. Only `sketch` enlarges the supply, and
it does so in the composer, not in the pane: placeholder text drawn by the
browser would be a second renderer that drifts from the printed sheet
(RULE-006). The copies keep each item's payload structure, so rows measure like
rows; the words are samples, and the reading says *as samples*, never *held*.

```json
"fill": [
  { "key": "front", "pages_allowance": 1, "pages_used": 1, "starts_on": "A1", "items_placed": 6, "items_available": 6, "quiet": false },
  { "key": "books", "pages_allowance": 4, "pages_used": 2, "starts_on": "B1", "items_placed": 9, "items_available": 9, "quiet": false }
]
```

The surface turns that into one sentence under the sheet: "Books · starts B1 ·
2 of 4 pages — your sources hold 9 items since 12 October." That sentence is the
diagnostic that separates quiet from broken, and it is the reason the mode
exists.

`starts_on` is the letter the section begins at, derived after the page is
solved and never authored. It is `null` for a quiet section: the paper charges it
no page, so there is no map to give. The letter is the reading contract a reader
navigates by, so a section that moves must be able to say where it moved to
rather than let the pane guess from the section's order.

One refusal the fill line cannot explain on its own: a post the paper would not
print because it could not prove the body is whole (a paywalled preview, or a
paywall it could not check, ADR-0070). The fill reading carries `held_back` for
that section — the refused posts **its** feed, **its** window and the paper's
seen set reached, one row per source (`{source, name, paid, unverified}`) — and
the surface says it beside the fill line in the reader's words
(`frontend/src/lib/settings/paywall.ts`): "The Long Margin held back 4 posts (4
it could not vouch for)." Scoped that way, a post that is old or already printed
is never reported: it was never held back from this section. Without the line a
section that refused every post reads as a broken source.

Tabs in the pane become **Today · Fullest · Sketch · As printed**. Fullest draws
the unspent allowance as empty sheets under the drawing; Sketch fills that
allowance with sample type, so the two together answer *how much* and *what it
looks like*. A refusal from the API
still names the field (`describeLayoutFault`) — a preview that fails must never
read "unavailable".

## 6. What changes, by file

| File | Change |
|---|---|
| `backend/app/composition/arrange.py` | Unchanged. `pages_of` already reads a cap. |
| `backend/app/composition/walk.py` | A quiet section emits a note placement instead of nothing. Overflow continues later when the layout says `"continue"`. |
| `backend/app/composition/plan.py` | Post-pagination pointer rules R5; the same-page skip. |
| `backend/app/services/layouts.py` | `LAYOUT_KEYS` gains `overflow` with an enum; a preset writes `"continue"`. |
| `backend/app/api/v1/editions.py` | `mode` on the preview body; `fill` in the response. `openapi.json` regenerates. |
| `frontend/src/lib/paper/layout.ts` | Read and write `overflow`; page allowance summary says "up to N pages of type". |
| `frontend/src/lib/settings/SettingsSurface.svelte` | The one new control, the tab pair, the fill sentence. |
| `frontend/src/routes/layout.css` | Print: a sheet with no placements is not emitted. |
| `docs/composition.md` §9, `docs/layout-and-rendering.md` §6 | Rewritten to R3. |

## 7. Calls I made (check these while reading)

1. **Allowances stay counted as pages a unit starts on** (R1). Rows would be
   more precise across a mid-page start, and the gain is a fraction of a page;
   the risk is a rewrite of the accounting for no visible benefit.
2. **`overflow` defaults to `"strict"` when absent**, so no stored paper changes
   behaviour on upgrade.
3. **Tab names** Today / Fullest / Sketch / As printed.
4. **One ADR covers both documents** the rule touches, because it is one
   decision about paper and space.
5. **The quiet note names the section and the date**, never an apology and never
   an icon.

## 8. Risks

- **The paper's length varies day to day.** That is the point, but a reader who
  prints the paper may want a stable length. If so, the answer is a per-paper
  page *floor* later, not a return to reservations.
- **Quiet note stacking.** Five quiet sections print five lines; that is honest
  but reads as a stub. If it bites, group consecutive quiet sections under one
  note.
- **Pointer churn.** Every composition renumbers pages. Correct by construction
  (resolution after pagination), but every edition's frozen letters differ, so
  tests must not assert absolute page letters across runs.

## 9. Left to the builder

- Whether a continued story prints under its own section head at the back, or in
  a shared "continued" band with a rule. The second reads better and is more
  work.
- The exact row cost of a quiet note (one line plus its rules).
- Whether `fill` also belongs on stored editions. Default: preview only, because
  a stored edition is a record, not a meter.

## 10. Sequence

Rewritten after the premise correction. Ordered by the value each slice gives
the owner, and each slice stands alone.

1. ADR-0047 (proposed). The two doc corrections land with slice 2, so no doc
   describes behaviour that does not exist yet.
2. **Preview `mode` and `fill`, then the surface.** This is the owner's first
   ask: see a section full, and see why a short one was short.
3. **Spare sheets, done.** Fullest draws the allowance a section has not spent
   as empty sheets, so a shape that needs stories the reader has not found yet is
   still visible. Nothing is invented and nothing prints on them.
4. **Sketch, done.** `mode: "sketch"` copies the reader's own items until every
   allowance can be met, then composes for real. Three items and a ten-page
   section compose ten pages. Nothing is written and nothing prints on it.
5. **The doc corrections, done.** Both sentences now describe what the composer
   does, and the Length hint says the page count is an allowance.
   **Printing the quiet note is parked on one decision:** the line needs a row on
   a real page, so its position has to survive into a stored edition, and
   `editions` has nowhere to keep it. Fork: a nullable `editions.notes` JSONB
   column, or a renderer that draws the note in space the composer did not
   charge (which breaks "the composer owns every row").
4. **Overflow `continue`** (R4) and the cross-reference rules (R5).
5. Print check and e2e.
