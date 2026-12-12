# Paper settings v5: design for the cutover

> **Historical scope:** approved for the v5 cutover on 2 December 2026, not a visual target for new work. Start with [Collection and discovery](product-architecture.md#collection-and-discovery).
> The original visual reference was `docs/mockups/curated-edition/settings-v5.html`.
> [ADR-0126](adr/0126-paper-settings-is-the-v5-surface.md) records the proposal; this document describes that build.

The remainder records the v5 brief in its original tense. “Current” refers to the screen before that cutover. For today’s decisions see [Paper Settings](product-architecture.md#paper-settings-decisions-under-pressure).

## Intent and why

A reader opens paper settings to change what their paper prints. The current
page asks them to assemble a layout: sections, blocks, looks, widths, windows,
ranking, caps and margins. The curated engine does not read most of those
values. A reader can work the page and change nothing. That is worse than no
setting, because it spends trust.

The goal beyond the goal is a settings page that never lies: every visible
control either changes the next edition or says plainly that it does not save
yet. The owner approved the v5 drawing for that surface and chose a full
cutover on 2 December 2026.

## Goals

- Replace `/papers/<slug>/settings` with the v5 surface in this change.
- Wire every control that has a stored value the curated engine reads.
- Show the v5 ideas that have no store today, labelled honestly.
- Delete the old screen and its dead code; leave no second settings route.
- Keep dirty state, Discard, Undo for destructive edits, no-JS access,
  keyboard and touch operation, and reduced motion.
- Prove each claim with a real-route test or a recorded browser observation.

## Non-goals

- No mockup file: `settings-v5.html` already exists and is the target.
- No change to composition rules, rankers, reason codes or the page kit.
- No schema migration. No per-paper Look, section name, section order, section
  hide or section format persistence. Those need their own decision. Small
  scoped read and write API routes are in scope where no route exists today.
- No change to the reader, the Library or any other route beyond removing dead
  settings code that nothing else imports.
- No acceptance of ADR-0088 amendment 09 by an agent.

## Anti-goals

- A control that looks live and saves nothing.
- An advanced drawer full of inert legacy fields to avoid deleting them.
- A second settings URL that leaves the old screen reachable.
- A "Preview" that composes the retired layout and calls it the next edition.

## Constraints

- Every repository query takes `user_id`. Another user's resource returns 404.
- Never `UPDATE` `editions` or `item_versions`. Never log item content or secrets.
- The browser talks only to SvelteKit; FastAPI stays internal.
- The paper's day, time and source links are stored today. `profile_sources`
  carries desk, treatment, alias and mute. A source's alias is account-wide;
  desk, treatment and mute are per paper.
- A Look is a named row in the style, not a stored paper choice.
- One arrival row is stored: a day set and a time. The mockup's extra rows,
  custom lengths, section names, formats, order and hide flags are drawings
  until a store exists.
- Memory counts are derived from editions and opens. Forget clears this
  reader's opens for this paper only, after an 8-second Undo; the paper's
  printed record never changes (ADR-0096 §4, narrowed by the owner).

## Comparison: v5, the current screen, and the engine

| v5 element | Current product | Engine truth today | Decision for the build |
|---|---|---|---|
| `Papers · Library` tabs | Settings is a full page; sources live on `/sources` and in per-section pickers | The Library repository already has desk, treatment, alias, mute and counts | Put the tab on the settings page; scope search and counts to this paper |
| Library search and quick filters | Search per section, with cursors and a flat alias list | `repositories/library.py` has filters, counts and per-paper scope | Reuse the existing API; render only visible rows |
| Source sheet: one row per paper | `SourcePicker` and `SourceSettingsCard` edit aliases and source settings | Desk, treatment and mute are columns on `profile_sources` | Wire desk and treatment; alias is account-wide and labelled as such |
| Three plain treatments | Not exposed as one control; mute and priority are separate | `curated/editor/treatment.py` reads `always_feature` and `list_only`; `None` means paper decides | Wire the three-way control to the stored treatment |
| Sections of your paper | Ordered sections with blocks, widths and looks | Desks come from the style and the paper's sources; no per-paper order, name, format or hide field | Generate rows from the sources, draw the format, and show rename, format, order and hide as disabled drawings labelled "Not saved yet" |
| When your paper arrives | Delivery panel: weekday checkboxes and one time | `profiles` stores days and time | Wire days and time; read as `Weekdays · 07:00`; show minutes only when derived from an edition |
| Add a time / custom length / optional name | No equivalent | One schedule row only | Show as a disabled future affordance with one plain sentence; do not fake a save |
| Look gallery | Old look menu of block shapes, not the style's Looks | `styles/magazine/looks.json` names seven Looks; no per-paper field | Draw the gallery from the style, state "not saved yet"; do not write a fake setting |
| Preview | A real compose of the old draft, through SvelteKit | The curated preview route is dev-only; no unsaved curated draft path is shipped | Open today's paper and say so; never compose the retired layout |
| Memory row | Not present | Read and forget endpoints shipped; counts derived | Wire counts and Forget behind More, scoped to reader and paper |
| Dirty state, Discard | Present and tested | Not a backend concern | Keep: one draft, one Save, one Discard, change count in a live region |
| Undo on destructive edits | No toast Undo in the old screen | Not a backend concern | Add Undo for Remove from paper and Forget |
| No-JS form | Present | Not a backend concern | Keep a usable form path for arrival and treatment |
| Keyboard and touch | Drag handles and focus states exist for sections | Not a backend concern | Keep visible focus, arrow-key move for generated rows, 30 px touch targets, reduced motion |

## Parts decided

1. **One route and one surface.** The page at `/papers/<slug>/settings` owns
   the new UI. The old `SettingsSurface` tree goes away when no other caller
   imports it.
2. **One draft, one save.** Source, desk, treatment and schedule edits live in
   one draft. Save writes through the existing proxy routes. Discard restores
   the read. A change count is announced once.
3. **Truthful labels.** A control without a store carries the words "not saved
   yet" next to the control, not in a paragraph above it.
4. **Component seams.** A `PaperSettings` shell owns the draft and the save;
   a `LibraryPanel` owns search and filters; an `ArrivalPanel`, a `SectionList`
   and a `LookGallery` own their own markup. Pure helpers own summaries and
   treatment labels so they can be tested without a browser.
5. **Deletion is part of the change.** Dead children, old tests, old route
   helpers and stale doc references are removed in the same diff.
6. **Library scope.** The Library opens on this paper. An All your sources
   switch reaches the whole account; counts and the paper scope change with it.
   Every write still goes through this paper's row.
7. **Memory.** Counts are scoped to this paper. Forget deletes this paper's
   opens after an 8-second Undo window. The toast says what was cleared.
8. **Preview.** The button opens today's paper. It never previews the retired
   layout and never claims an unsaved draft was composed.
9. **Evidence classes.** The tests must catch: two authors of a treatment,
   stale evidence after a save, an omitted source, another user's resource, a
   wrong scope on counts, and a control that reports success without a write.

## Left to the builder

- The exact token values and type scale come from the product's paper tokens,
  not from the mockup's separate CSS. The paper identity wins.
- Which small drawings of formats to reuse from the mockup, and how to make
  them accessible, is a builder call. A format drawing needs a text name too.
- The order of panels on a narrow screen is a builder call: arrival first,
  then sections, then Look, then More.
- The live "cost" line may state source and section counts it can prove. It
  must not state page or minute estimates the engine has not produced.

## Ambitious additions that stay honest

- A **first-run empty state** that offers the nearest sources from the Library
  instead of an empty list.
- A **why line** on each treatment using the engine's own reason vocabulary,
  where the engine actually emits one.
- A **change receipt** after Save naming exactly what was written, so the
  reader can tell a saved control from a drawing.
- **Undo** on Remove from paper and Forget, with a single toast. Forget is
  delayed until the toast expires.
- **Suggested sources** for an empty paper, drawn from the kinds its default
  sections already route.

## Builder check

A fresh builder reads this document without the conversation. It answers three
piles: answered already, minor calls it can settle, and questions only the
owner can answer. The last pile goes back to the owner before code is written.
