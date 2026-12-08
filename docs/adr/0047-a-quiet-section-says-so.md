# 0047 — A quiet section says so on the page, and the preview answers three questions

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed
- **Date:** 2026-11-02
- **Task:** TASK-DK0123
- **Touches:** `backend/app/composition/` (`walk.py`, `plan.py`),
  `backend/app/services/layouts.py` (`LAYOUT_KEYS`), `backend/app/services/editions.py`,
  `backend/app/api/v1/editions.py`, `backend/app/models/__init__.py`,
  `backend/migrations/versions/20261102_0900_0015_edition_notes.py`,
  `frontend/src/lib/settings/`, `frontend/src/lib/layout/` (`page.ts`,
  `QuietNotice.svelte`), `frontend/src/lib/reader/PlacedSheet.svelte`,
  `docs/composition.md` §9, `docs/layout-and-rendering.md` §6
- **Supersedes:** the sentence "empty sections do not collapse; their pages
  render an empty state" in both docs — the page it describes never existed.
  Extends ADR-0045 with the rules a shared sheet needs.
- **Design:** `docs/paper-flow-design.md`

## Context

Two asks from the owner, and one correction found while scoping them.

The asks: *"I'd still want to be able to see that section and see how its layout
could be shaped"* (the preview cannot show a section full) and *"There's no
point to have empty space in our paper just to do so, unless an article ends
early and a new section starts"*, with a printing constraint: *"I don't want to
waste extra papers … and gets empty pages."*

The correction: **the composer never reserved pages**, and this ADR does not
change that. `_over_budget` counts pages a section *starts* a unit on; a page it
merely shares with the section above is free (ADR-0018); a section with nothing
to print leaves the sheet where it is. The reservation the design assumed lives
only in a doc sentence — `docs/composition.md` §9 and
`docs/layout-and-rendering.md` §6 both say an empty section "renders an empty
state on its page", and no renderer ever drew one. Docs described behaviour the
code did not have, and the owner read the docs.

What is real, and wasteful in a different way: a quiet section is **invisible in
the paper**. Its notice lives in `quiet_sections()` → `QuietNotice`, which is
reader chrome — on screen, outside the flow, never printed. So the paper silently
skips a section, which is what §9 wanted to prevent, and the sentence that
promised otherwise is false.

## Decision

1. **The docs stop promising a page that never existed.** `docs/composition.md`
   §9 and `docs/layout-and-rendering.md` §6 now say what the composer does: a
   quiet section charges no band and no page, and the edition page plus the
   reader's chrome name it with the section's own `empty` copy (TASK-DK0102).
2. **The note is stored on the edition, in a nullable `notes` column.** The one
   line reserves a row on a real page, so its position has to survive into a
   stored edition. `frozen_layout` is the input the paper was composed from,
   `edition_items` is one row per printed item, and a note has no item, so
   `editions.notes` (JSONB, migration `000000000015`) carries
   `[{section_key, title, text, page, row}]`. Null means "nothing to add": an
   edition composed before the column and a paper whose sections all printed read
   the same. The renderer draws each note at its row and measures nothing, which
   is the same rule every other row follows.
3. **Fullest draws the allowance a section has not spent.** A section's `pages`
   is a ceiling on how much the paper may spend, not a promise that stories
   exist to fill it — so Fullest used to answer "what is full" with a drawing
   that stopped where the pool stopped, and a reader designing a shape could not
   see the shape. Fullest now draws the unspent sheets as empty, hatched sheets
   labelled *2 of 10* and so on, under a line that says nothing prints on them.
   They are paper, not content: no item is invented, no row is charged, and
   *Today* draws none, because today is about what prints.
4. **Sketch composes the shape, rather than drawing a promise.** The owner's
   next ask, in their words: *"any user with whatever sources can see how their
   paper could look like with lets say 10 pages and work with that data"*. Empty
   sheets answer *how much*, not *what it looks like*: type has to be there.
   The pane cannot invent that type — it draws frozen placements and must not
   re-derive an arrangement (RULE-006) — so `mode="sketch"` enlarges the pool
   before selection runs (`app.composition/sketch.py`), copying the reader's own
   items and rewording the text inside their real payload structure. Every cap,
   page budget, look and measure is the real one; only the supply is pretend.
   Three items and a ten-page section now compose ten pages (97 rows placed).
   Nothing is written, and the sketch says so: the fill line reads *as samples*,
   never *held*.
   **The sample carries no prose.** A copy has no stored version, so reading its
   content back would drop every row and draw ten empty sheets — and sending the
   borrowed words would ship text the paper never printed. The plan therefore
   carries the sample's own row, marked `sketch`, with its headline and no body;
   the pane draws placeholder rules in the rows the composer measured. The
   geometry is real, the words are not, and neither is stored.
5. **The note stands where the section would have printed.** The composer holds
   a quiet section in line and writes its row at the top of the next section that
   does print — one row, above that section's band, so the band's own blocks
   never overwrite it. When the quiet sections are the last ones, the notes close
   the paper instead of being dropped. The title and the sentence come from the
   layout, so the paper and the settings surface never disagree, and
   `quiet_sections()` stays for the chrome.
6. **Cross-references resolve after layout, and name a page only when the target
   prints on a different, later page.** A contents line whose target lands on its
   own page is skipped and the block tries its next target; a quiet section named
   by a contents block prints "quiet today" with no letter; a continued story
   names both ends ("continued on A6", "from A2"), frozen with the edition.
7. **Overflow may continue later**, `layout.overflow: "strict" | "continue"`.
   `strict` cuts past a section's allowance as today. `continue` prints those
   items later, in pages the rest of the paper did not use. Absent means
   `strict`, so no stored paper changes shape; a preset written after this ADR
   says `continue`. This is the one place the old ask — "if more is filled, fill
   it properly" — is honoured without letting a section's own size drift.
   **A proof of one section does not continue** (amendment, TASK-DK0181). §10
   scopes a preview to one section, but the shed fragment is authored with
   `pages=None`, so an opened section's leftover grew to the page ceiling: 24
   reported pages for a one-page allowance on the owner's draft. The walk takes
   `no_continue`, the set of sections that may not hand leftovers to the back, and
   a scoped preview names its subject there. The excess is cut and counted, which
   is the only honest answer to "how full is this section": its allowance.
8. **The preview answers three questions.** `mode: "today"` (window and seen
   state as authored), `mode: "fullest"` (both off, caps kept, real items only)
   and `mode: "sketch"` (both off, caps kept, items *copied and reworded* so an
   allowance can be filled — never stored, never printed). All three return a per-section fill reading
   (`pages_allowance`, `pages_used`, `items_placed`, `items_available`, `quiet`).
   The surface says "2 of 4 pages — your sources hold 9 items since 12 October",
   which is what separates a quiet section from a broken source.
9. **The settings surface stops implying a reservation.** The field is "up to N
   pages of type", and the section summary says the same, because that is what
   the composer has always done.
10. **A proof is a question about one section.** (Amendment, TASK-DK0180.) §8
    let a *mode* change the rules for the whole paper. On the owner's own paper
    that answered the wrong question twice. `fullest` turned every section open
    at once, so their unlimited section drew 24 pages; `sketch` invented copies
    for every section, so the paper grew around a question about one. Either way
    the shape reached the page ceiling and was refused, on the screen that exists
    because their sources cannot fill it.
    The preview now names its subject: `plan(subject=...)`, and the pane sends the
    open section's key with every mode but `today`. Only that section loses the
    window and the seen set, and only that section sees the sketch's copies.
    Every other section prints what the paper prints today, so the drawing around
    the answer is the reader's own paper and cannot grow. There is no paper-wide
    preview: the paper answers that question itself, so the API refuses `fullest`
    or `sketch` with no `section`.
    A section with no length has no allowance to fill, so the preview probes it at
    **one page** (`PROBE_PAGES`) and the note says which number it used. One page
    is the smallest unit that still shows a shape; four would show more, but four
    pages of invented type is a paper nobody asked to read, and inventing a length
    silently would make the proof disagree with the saved layout.


## Consequences

### Positive

- A reader who prints the paper sees "Books — nothing new today" instead of a
  section that silently vanished, at the cost of one line.
- The preview can show a full section, and can say why a short one was short.
- A reader with three stories can see the ten-page shape they are designing,
  in type, at print size — which is what "design my layout" actually needs.
- "If more is filled, fill it properly" is available without the paper's shape
  drifting: it is a setting, and it defaults off for stored papers.

### Honest limits of the sketch

- A sketch repeats the reader's own items, so a small pool reads as a rhythm of
  the same few stories. It is labelled, but it is not a forecast of variety.
- Reworded text follows a fixed length schedule, so the sketch is more evenly
  measured than a real news day. A day of one long feature and six shorts will
  still surprise the reader — the sketch cannot show supply it was never given.
- The sketch is the composer's, not the press's: it proves what the *layout*
  does, not what the sources will do tomorrow.
- Two docs stop asserting a page that nobody ever rendered.

### Negative

- A quiet note in the flow of every quiet section can read as a stub on a very
  quiet day; grouping consecutive notes is a later option, not part of this rule.
- `overflow: "continue"` puts a section's stories after other sections' content,
  which is normal newspaper practice and still surprising the first time.
- A per-section fill reading is one more field to keep honest as the composer
  changes.

### Neutral

- A sample's id is derived from the reader's item, not from the paper, so two
  papers sketching the same story invent the same version id. Harmless while a
  sketch writes nothing, which §4 makes a rule. If a sketch is ever stored, seed
  it with the profile id first.

- Page accounting, `pages: None` (last section only), the 12-column grid and
  `EDITION_PAGES_MAX` are untouched.
- `quiet_sections()` remains the chrome's source of truth; the page note is a
  placement, so both describe the same fact.

## Alternatives considered

- **Change page accounting to rows (the original design).** Built on the wrong
  premise: there is no reservation to remove. Rejected after reading
  `_walk_section`, `_over_budget` and `start_section`.
- **Keep the quiet notice in the chrome only.** Costs nothing and prints
  nothing — but the paper is the artifact, and a printed paper would still skip
  the section silently.
- **Let a section borrow space unasked.** Makes the paper's shape depend on the
  day; made a setting instead.
- **Synthetic text in the Fullest preview.** Always fills the shape and teaches
  nothing about the reader's own sources.

## References

- `docs/paper-flow-design.md` — the design, with §1 corrected to the code's
  actual behaviour
- `docs/composition.md` §9, `docs/layout-and-rendering.md` §6 — the sentences
  corrected by this ADR
- ADR-0018 (a section starts on the sheet the last one left), ADR-0019 (a story
  continues onto its own pages), ADR-0045 (contents blocks point at sections)
- TASK-DK0102 — the quiet notice in the chrome, which this ADR keeps
