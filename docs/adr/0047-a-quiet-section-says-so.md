# 0047 — A quiet section says so on the page, and the preview shows two days

- **Status:** proposed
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
4. **The note stands where the section would have printed.** The composer holds
   a quiet section in line and writes its row at the top of the next section that
   does print — one row, above that section's band, so the band's own blocks
   never overwrite it. When the quiet sections are the last ones, the notes close
   the paper instead of being dropped. The title and the sentence come from the
   layout, so the paper and the settings surface never disagree, and
   `quiet_sections()` stays for the chrome.
5. **Cross-references resolve after layout, and name a page only when the target
   prints on a different, later page.** A contents line whose target lands on its
   own page is skipped and the block tries its next target; a quiet section named
   by a contents block prints "quiet today" with no letter; a continued story
   names both ends ("continued on A6", "from A2"), frozen with the edition.
4. **Overflow may continue later**, `layout.overflow: "strict" | "continue"`.
   `strict` cuts past a section's allowance as today. `continue` prints those
   items later, in pages the rest of the paper did not use. Absent means
   `strict`, so no stored paper changes shape; a preset written after this ADR
   says `continue`. This is the one place the old ask — "if more is filled, fill
   it properly" — is honoured without letting a section's own size drift.
5. **The preview answers two questions.** `mode: "today"` (window and seen state
   as authored) and `mode: "fullest"` (window and seen state off, caps kept, real
   items only — never synthetic text), both returning a per-section fill reading
   (`pages_allowance`, `pages_used`, `items_placed`, `items_available`, `quiet`).
   The surface says "2 of 4 pages — your sources hold 9 items since 12 October",
   which is what separates a quiet section from a broken source.
6. **The settings surface stops implying a reservation.** The field is "up to N
   pages of type", and the section summary says the same, because that is what
   the composer has always done.


## Consequences

### Positive

- A reader who prints the paper sees "Books — nothing new today" instead of a
  section that silently vanished, at the cost of one line.
- The preview can show a full section, and can say why a short one was short.
- "If more is filled, fill it properly" is available without the paper's shape
  drifting: it is a setting, and it defaults off for stored papers.
- Two docs stop asserting a page that nobody ever rendered.

### Negative

- A quiet note in the flow of every quiet section can read as a stub on a very
  quiet day; grouping consecutive notes is a later option, not part of this rule.
- `overflow: "continue"` puts a section's stories after other sections' content,
  which is normal newspaper practice and still surprising the first time.
- A per-section fill reading is one more field to keep honest as the composer
  changes.

### Neutral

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
