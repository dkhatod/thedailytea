# ADR-0138: A reader states a section's room, whether it prints, and its order

> **Implementation notice (2026-12-12):** The absence of storage described below is historical. `profile_desks` (revision 33) stores room, visibility and position. [Paper desks](../../backend/app/services/paper_desks.py) supplies `editor_choices` to the curated composer.

- **Status:** accepted (owner, 2026-12-06)
- **Date:** 2026-12-06
- **Deciders:** Dhruv Khatod (owner)
- **Related:** DK0558, ADR-0100 (sections as style rows), ADR-0126 (paper settings v5), ADR-0134 §1.9
  (opt-in desks), `docs/mockups/curated-edition/settings-v6.html`

## Context

The editor already reads a reader's choice per section. `Edition.desk_rooms` maps a section to
`less`, `usual` or `more` (`ROOM_WEIGHTS`, 0.5 / 1.0 / 2.0), `open_desks` leaves out a section the
style marks `hidden` until a room is stated for it, and a section's `position` fixes its print order.
Nothing stores any of the three for a reader. Production passes an empty `desk_rooms`, so every paper
runs every section at `usual`, in the style's order. Settings v5 could only draw these controls as
"Not saved yet" (ADR-0126 rule 3). A reader cannot say "more Technology, less News", switch off Long
reads, or move Listening up.

## Decision

1. **One row per paper and section.** A new table `profile_desks` holds
   `(user_id, profile_id, desk_id, room, hidden, position)`. A missing row means the style's
   defaults, so an existing paper is unchanged and a new section needs no migration.
2. **The compose service reads it.** `curated_compose._edition` builds `Edition.desk_rooms` from
   `room`, drops a desk whose row says `hidden`, and orders open desks by the row's `position`, then
   the style's. A hidden desk's items fall to the fallback desk, as an unopened opt-in desk's do today.
   *Superseded in part by [ADR-0101 amendment 01](0101-amendment-01-every-eligible-item-keeps-one-home.md) (#129, 20 December 2026):* a hidden winning claim's eligible item goes **strictly to More** (destination fallback/More), never promoted to the next open claim, lead, feature or band; a valid explicit open source assignment wins over a hidden topical match, and an assignment to an explicitly hidden desk goes to More only. An unopened opt-in desk is not a reader-hidden desk; exclusions and mutes are upstream and have no home, including More. Non-hideable fallback, outline order, user scope, old editions and structured reasons stand.
3. **Choices are data, validated against the style.** `desk_id` must name a style desk; `room` is one
   of the engine's room names, read from `ROOM_WEIGHTS`, never retyped. The fallback desk cannot be
   hidden. The frontend mirrors desks and rooms and a parity test fails on drift, as `desks.parity`
   does today.
4. **Scoping.** Every query takes `user_id`; another reader's paper answers 404 (hard invariant).
   Editions stay immutable: a saved choice changes the *next* edition, never a stored one.
5. **Every effect states its reason.** A section made smaller, larger or hidden by the reader emits a
   `{kind: "desk", code: "desk.room" | "desk.hidden", params}` reason so the colophon can say so.
6. **Settings prints only what saves.** The section list's Room, Hide and Move controls are live and
   save through one draft and one Save. Look and a second arrival time stay labelled "Not saved yet".
7. **Order is an outline.** A move exchanges sibling sections and carries each section's children
   with it. Settings and the editor put a newly followed child under its parent even when the reader
   has already saved an order. A child whose parent is not open remains independently placeable.

## Consequences

### Positive
- The settings surface stops lying about its three loudest controls.
- A reader can shape the paper with knobs the engine already honours, so the engine change is small.
- Rooms and hiding are data, so a new section (a new Google News topic) appears in settings with a
  style row alone.

### Negative
- A migration and a repository: a schema seam, so human review is required.
- Colophon, reason catalogue and `words.json` gain two codes.
- A hidden desk's items reprint in `More`; a paper that hides most sections prints one long digest.
  Mitigation: the settings count says how many sources each hidden section holds.

### Neutral
- Per-paper Look and a stored custom section name remain out of scope; each needs its own ADR.

## Alternatives considered

- **Columns on `profile_sources`.** Rejected: a section is not a source, and a section with no source
  could not be hidden or sized.
- **A JSON blob on `profiles`.** Rejected: no constraint ties a key to a style desk, and no query can
  count how many papers hide a section.
- **Style-wide defaults edited by the owner.** Rejected: the reader, not the house, chooses a paper.

## Proof the build must carry

- A falsifier that fails first: saving `technology: more` changes `desk_rooms` in the composed
  `Edition` and the section's page count in the plan; today it changes nothing.
- A hidden section's items print in `More` and its page disappears.
- Another reader's paper cannot read or write the rows (404).
- A knob test changes only data: a new style desk row appears with its default room and no code change.

## References

- `backend/app/curated/editor/ledger.py` (`ROOM_WEIGHTS`), `editor/desks.py` (`open_desks`)
- `docs/paper-settings-v5-design.md`, `docs/mockups/curated-edition/settings-v6.html`
