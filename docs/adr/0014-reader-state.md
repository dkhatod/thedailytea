# ADR-0014: Reader state — preferences, reads, and highlights

| | |
|---|---|
| **Status** | Accepted (owner, 23 November 2026, as the record of the code that ships; was: Proposed) |
| **Date** | 2026-10-18 |
| **Deciders** | Owner (product), agent (draft) |
| **Related** | `docs/reader-rebuild-design.md` (Persistence and accessibility boundaries), `docs/data-model.md` §5, `docs/extension-seams.md` §2 item 4 |
| **Gated** | Reader slices R2 (sticky settings), R3 (article reader), R4 (read state) |

## Context

The reader keeps three kinds of state about a reader: how they like the paper
drawn, what they have read of today's edition, and what they marked in the
margin. None of it exists yet, and the mockup fakes all of it in `localStorage`.

Two facts constrain the answer.

First, `profile_item_seen` already exists and is easy to mistake for read state.
It is not: `docs/data-model.md` §5 defines a row as "shown in a stored edition",
written by the composer so a section does not repeat an item. Reusing it would
mark a paper read the moment it was composed, which is the opposite of the
truth, and users would stop trusting the unread count on day one.

Second, `docs/extension-seams.md` §3 lists tables for annotations under
"deliberately not reserved": an annotation table is an ordinary change later,
not a seam. So there is no reserved shape to conform to, and getting the key
wrong is a durable mistake rather than a deferred one. The same section reserves
a retention registry (§2 item 4) which *every* table referencing `item_versions`
must join, and whose rule is that a feature must never let retention purge an
item a reader has saved. A highlight is such a save.

The product requirement that decides the shape is stickiness: "these settings
should be sticky, as in saved for the user so they don't have to reconfigure."
`localStorage` satisfies that on one browser and fails it on the next device, so
the settings belong to the user row's owner, in the instance's own database,
where they are also exportable — the self-hostable principle applied to memory.

## Decision

Three tables, one per kind of state, with three different lifetimes.

1. **`reader_prefs`** — one row per user, primary key `user_id`. Columns: `pace`
   (`paper`|`magazine`), `pages` (1|2), `text_size_px` (14–26, step 1.5, default 17), `turn`
   (`none`|`slide`), `motion` (`auto`|`reduce`), `updated_at`. Closed sets are
   `CHECK` constraints, not free text. Replaced wholesale by `PUT`, because it is
   one record with five fields, not a document store.

2. **`item_reads`** — primary key `(user_id, edition_id, item_id)`. Read state is
   *about this paper*, not about the article forever: the same item may lead
   tomorrow's edition, and reading it today must not mark tomorrow read. Foreign
   keys cascade from `users`, `editions` and `items`, so it dies with the
   edition (30-day retention) without a sweeper of its own. It does **not**
   reference `item_versions`, so it stays out of the retention registry.

3. **`item_highlights`** — `(user_id, item_version_id, block_index,
   start_offset, end_offset)` unique, plus `quote`, `colour` (a closed set of
   four), optional `note`, and timestamps. Anchored to a **body block index plus
   character offsets inside that block**, never a global document offset:
   body text is a list of typed blocks (ADR-0010) and a split story prints a
   *range* of blocks (ADR-0013 §11), so a global offset would need the reader to
   rebuild the whole document to resolve one highlight and would shift silently
   when a part boundary moved. `quote` is stored alongside the offsets so the
   reader can re-anchor or show a stale highlight rather than lose it.

4. **Retention**: `item_highlights` references `item_versions` with
   `ON DELETE RESTRICT` and is added to `RETENTION_REGISTRY` in
   `backend/app/core/retention.py`. The fast registry-versus-migrations test and
   the slow live-Postgres test then enforce it. The consequence is deliberate: a
   highlighted version is never pruned. Bounded growth is the acceptable cost of
   not deleting a reader's note; a highlight is small, and the registry check
   fails loudly if someone adds a second such table without saying so.

5. **Scoping**: every route reads the user from the session and filters by
   `user_id`. No unscoped read exists. Another user's highlight id returns 404,
   not 403, per `docs/auth-and-api.md`.

## Consequences

**Positive**

- Settings follow the reader across devices, and are exportable with the rest of
  their data, because they live in the same database as everything else.
- Read state cannot be confused with compose-time deduplication; the two have
  different keys and different meanings, and both remain true.
- A highlight survives a re-composition of the paper, because it points at the
  item version rather than at a page or a placement. Next month's edition can
  carry the same article and the highlight still resolves.
- Offsets resolve against one block, so the renderer needs no document model and
  a part boundary cannot corrupt a highlight.

**Negative**

- Three tables and one migration for what a reader experiences as "the reader
  remembers". Each is small; the schema is the cost of not faking it.
- `RESTRICT` on highlights means retention cannot prune a highlighted version,
  so the pool grows with readers' marginalia. Accepted: a note is the reader's,
  not the instance's.
- Settings are last-write-wins across devices. Two open browsers can overwrite
  each other. Acceptable for five preference fields; revisit only if conflict
  reports appear.

**Neutral**

- `block_index` assumes the block list for a version is stable. It is, by
  immutability of `item_versions`; a future re-normalisation that rewrote blocks
  would need a re-anchor pass, which the stored `quote` makes possible.
- Colours are a closed set of four, so the palette can change without a
  backfill, and an unknown value fails at the database rather than in CSS.

## Alternatives considered

- **`localStorage` only.** Simplest, and what the mockup does. Rejected: it
  contradicts "saved for the user", breaks across devices, and is invisible to
  export, so a reader loses their marginalia when they clear site data.
- **A single `user_settings` JSON column.** Faster to add. Rejected: preferences
  become untyped, unindexed and unvalidated, and read state and highlights are
  not settings at all — they are per-object records that need keys and cascades.
- **Reuse `profile_item_seen` for read state.** Rejected: it means "shown", is
  written by the composer, and would report a freshly composed paper as read.
- **Global character offsets for highlights.** Rejected above: fragile against
  block ranges and split parts, and requires rebuilding the document.
- **A `highlight_ranges` child table keyed by edition item.** Rejected: a
  highlight is about the text, not about where the composer happened to put it
  today, and placements change on every re-composition.

## References

- `docs/reader-rebuild-design.md` — the reader this state serves.
- `docs/data-model.md` §5 — editions, `profile_item_seen`, and why it is not read state.
- `docs/extension-seams.md` §2 item 4 (retention registry), §3 (annotations not reserved).
- `docs/adr/0010-item-body-blocks.md`, `docs/adr/0013-composer-engine.md` §11 — block lists and parts.
- `backend/app/core/retention.py` — the registry the new table joins.
