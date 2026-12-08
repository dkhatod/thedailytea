# ADR-0043: The paper settings surface

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed
- **Date:** 2026-11-01
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0098, TASK-DK0102, TASK-DK0094; ADR-0038, ADR-0039;
  `docs/looks-and-arrangement-design.md` §12, §16.13–14;
  `docs/ARCHITECTURE.md` ("multiple papers per user")

## Context

The reader edits a paper at `/papers/<id>/settings`. That page is a faithful
inspector of the layout schema, and it works — but it is not a way to shape a
newspaper. A review of the page, its controls and its screenshots found seven
problems:

| # | Problem | Severity |
|---|---|---|
| 1 | The page never shows the paper, and a look is a word, not a picture | critical |
| 2 | Controls state the schema, not the outcome ("Allow older stories") | critical |
| 3 | Every section prints eight equal-weight controls; a paper of 24 sections is ~200 fields in one column | high |
| 4 | A section's source picker is a flat checkbox list; at 10,000 sources both it and `/sources` fail | high |
| 5 | No dirty state, two save buttons, one full-layout Reset at the bottom, no way to try a change | high |
| 6 | Copy explains the mechanism, then asks the reader to care | medium |
| 7 | `rank`, `cap`, `empty` and a block's `selection` work but are invisible, so the page is simpler than the composer and surprises people later | medium |

Two forces make this urgent. **Multiple papers per user** is in the
architecture (`docs/ARCHITECTURE.md`), so settings will be reached per paper
from the home page, as a card or a dialog. And the page is the only place a
reader can influence what the composer does, so its shape decides whether the
composer's care reaches anybody.

## Decision

1. **One surface, a workspace only.** The homepage Settings link opens the
   full-page workspace at `/papers/<id>/settings`. It replaces the masthead
   with a clear return to the newsstand. Page links retain the open section in
   the URL (`?section=latest`). The workspace starts with sections and sources;
   delivery and page layout remain available in the same draft. The earlier
   popup container is gone (TASK-DK0126): the workspace gives the paper and its
   controls room, and one container keeps one draft in one place.
2. **An outline and a drawn page.** The surface shows the paper's sections as
   an outline and, beside it, the composed page drawn at its real geometry. A
   block on the page is the handle: selecting it opens that block's Look and
   Width.
3. **A preview composes the draft, not a mock.** "Preview" composes the unsaved
   layout from the reader's own items through the real composer, so what is
   drawn is what the next edition will print. It is a new internal endpoint
   under the same SvelteKit boundary; FastAPI stays internal
   (`docs/auth-and-api.md`). If a compose costs more than the budget in
   `docs/looks-and-arrangement-design.md` §13, the preview degrades to the look
   thumbnails and says so.
4. **Every menu shows its outcome.** A look is a small drawing made from the
   reader's own items, with a fallback fixture only when they have none. A
   width is a drawn span on the page grid. A hint is visible text, never a
   `title` attribute alone, because a `title` is invisible to touch and to the
   keyboard.
5. **Name what a control does, in the reader's words.** "Allow older stories"
   becomes what it is: "Also use items we have never printed" with the count of
   what is available. Each section says what it will print in one sentence
   ("About 4 articles, at most 1 page").
6. **Scale is a rule, not a layout.** Routing is tags first and pins second
   (TASK-DK0102). The picker is a search over a grouped list, never a rendered
   table of every source, and `/sources` groups by tag before it lists names.
7. **Nothing is destroyed without a way back.** One save per surface, a visible
   dirty state, a Discard, and a Reset that names how many sections it will
   replace and asks once. A change that only affects the next edition says so
   at the control, not in a paragraph at the top.

Each of the seven findings gets its own task, so a partial delivery still
leaves a better page. The list is the roadmap; T1 (the preview) comes first
because items 2, 3 and 4 are cheaper and more honest once a real page is on
screen.

## Consequences

### Positive
- A reader can see the result before saving, and can recognise a look without
  knowing its name.
- The same surface serves one paper or ten; one paper, one settings page.
- The editor stops mirroring the schema, so invisible-but-working fields
  (`rank`, `cap`, `empty`) can be surfaced where they matter instead of never.

### Negative
- A preview costs a compose per interaction. It needs a cache keyed by the
  draft, a rate limit, and a budget that the design already sets.
- The drawn page is a second consumer of the placement and look data. It must
  read the frozen placement, not re-derive it, or the preview and the edition
  will disagree (RULE-006).
- An outline plus a page needs width. On narrow screens, the preview and
  settings stack in one column; the real preview remains available.

### Neutral
- No schema change. The preview endpoint is a read; it writes no edition.

## As built: the preview (TASK-DK0103)

`ComposeService` split in two: `plan()` decides the edition and returns a
`Composed` value, `persist()` writes it, and `compose()` is
`persist(plan())`. The preview endpoint calls `plan()` and stops, so the drawn
page comes from the same reads and the same solver as the printed one — a test
compares the two item by item. The alternative, composing inside a transaction
and rolling it back, would have been fewer lines and would also have been a
write path pretending not to be one.

Two consequences worth knowing:

- A draft is read with `read_profile`, not `lock_profile`. A preview must not
  queue behind a compose, and must not hold a row lock while it draws.
- The layout the caller sends is validated with the same `validate_layout` the
  save uses, so a preview cannot show a page the paper would refuse to hold.

A preview costs a compose. The full 24-section / 51-item budget in
`docs/looks-and-arrangement-design.md` §13 belongs to the solver task
(TASK-DK0076), which does not have a fixture yet; this task asserts a small
paper previews in under a second and reports `ms` in the response so the page
can degrade instead of guessing.
- The layout form keeps its one save path. The outline edits the same draft.

## Design: the settings surface is a page of the paper

The review found a second problem beside the structure: the settings surfaces do
not look like this product. The paper settings page is built from Tailwind
`neutral-*` greys, and the source card carries its own mini palette
(`#fffdf6`, `#eeeade`, `#f9f7ee`, accent `#665332`) and sets its text in
`system-ui` at 11–13px. Neither uses `--paper`, `--rule`, `--accent`,
`--font-body` or `--font-label`, and the card is a rounded, shadowed box — the
SaaS card kit — on a product whose whole visual language is hairlines, small
caps, and aged paper. That is why it reads as out of place.

The decision, in five rules:

1. **One ground.** Settings sits on the paper ground (`--paper`, `--paper-2`
   for a raised band), inside one hairline `--rule` box. No inner card, no
   second radius, no shadow except the sheet's own.
2. **Two faces, no third.** Source Serif 4 (`--font-body`, `--font-headline`)
   for anything a reader reads: section titles, sentences, values. Inter
   (`--font-ui`) for control labels and numbers. `system-ui` disappears from
   these surfaces.
3. **Rules divide, fills do not.** A property is a rule-separated row, not a
   pill. Section headers are small caps over a 1px `--rule` line. The vertical
   rule between the outline and the page is the same rule as a column rule in
   the paper.
4. **One accent.** `--accent` (#7a2a18) marks the single primary action and the
   chosen control. Everything else is ink, muted ink, or a rule. Semantic
   colours (healthy / degraded / failed) keep their hues because they carry
   meaning, not decoration.
5. **Controls are drawn like the paper's furniture.** 0 radius, 1px `--rule`,
   paper-highlight fill on focus, 30px minimum height for touch, a drawn square
   checkbox with an ink tick. A label is small caps, not 11px bold sans.

The bolder choice the brief already made is the aged paper and the blackletter
masthead; borrowing that identity for settings is the point, not a template. The
element allowed to be memorable is the drawn paper itself — everything around it
stays quiet.

## Alternatives considered

- **Card, one section at a time, no preview:** cheapest and fits a 520px
  dialog, but leaves findings 1 and 2 unsolved, so the reader still guesses.
- **Three questions ("what do you read, how long, how many pictures"):** the
  right shape for *creating* a paper, and a poor tool for tuning one. Kept as
  the create flow, not as settings.
- **Client-side mock preview:** instant and free, but it invents an
  arrangement, so it can promise a page the composer will not print.
- **A second renderer for the preview:** would drift from the reader's own
  components. The preview reuses the look components.

## References

- `docs/looks-and-arrangement-design.md` §12 (settings), §13 (performance
  budget), §16.13–14 (previews, "show me how this would look")
- `docs/paper-page-design.md`, `docs/page-contract.md`
- `docs/auth-and-api.md` (the browser talks only to SvelteKit)
- Screen review: `/papers/<id>/settings` and `/sources?settings=<id>`, 2026-11-01
