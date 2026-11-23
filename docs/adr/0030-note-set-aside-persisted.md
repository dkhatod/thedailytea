# ADR-0030: A note remembers which comments it set aside

- **Status:** accepted (owner, 23 November 2026, as the record of the code that ships; was: proposed (drafted with the code; a human accepts on merge))
- **Date:** 2026-10-30
- **Deciders:** user, through the in-session review
- **Related:** ADR-0025 (a note keeps its own identity and material),
  `docs/data-model.md` §8–§9, `docs/auth-and-api.md`, TASK-DK0071

## Context

Set-aside is a judgment a reader makes while working a note: sink one shared
comment out of *this* note's list, and bring it back when asked. It is not a
property of the comment — the same highlight can be pinned in one note and set
aside in another — and it is not a pin: a comment can be set aside without ever
being pinned.

Today it is stored **only in the browser** (`localStorage`, keyed by account and
note; `frontend/src/lib/notes/aside.ts`). Consequences of that choice:

- It does not follow the reader to another device or browser.
- Clearing site data silently loses curation the reader believed was durable.
- It cannot be reasoned about server-side, and no export or backup includes it.

The rest of a note's material — its pins (`note_marks`) and attached sources
(`note_sources`) — is already durable, account-scoped and link-based. Set-aside
being the one device-local exception is an inconsistency, not a design.

## Decision

We will persist set-aside in the database as a per-note link row, and serve it
with the rest of a note's kept material.

1. **New table `note_aside_marks`**, mirroring `note_marks`:
   `(note_id, user_id, highlight_id)` with `created_at`, primary key
   `(note_id, highlight_id)`, and an index on `highlight_id`. It is a **link
   row, not a copy**: it names a highlight; it does not duplicate its quote or
   comment.

2. **Composite, user-scoped foreign keys.** `(note_id, user_id)` references
   `notes(id, user_id)` and `(highlight_id, user_id)` references
   `item_highlights(id, user_id)`, both `ON DELETE CASCADE`. A cross-tenant link
   is a foreign-key violation (404 at the edge), not a bug a test must catch
   (ADR-0025, `docs/data-model.md` §8). Deleting a note or a mark leaves no
   dangling aside row.

3. **API.** `PUT`/`DELETE /v1/notes/{note_id}/aside/{highlight_id}`, idempotent
   like the pin routes. `GET /v1/notes/{note_id}/kept` gains `aside:
   [highlight_id, …]` — ids only, because the notebook already holds the mark it
   hides, so a second copy of the quote would be dead weight.

4. **The browser keeps a device fallback only where there is no server row.** A
   saved note reads `aside` from `kept`; a device-only note (no server id yet)
   keeps using `localStorage`. This preserves offline/draft behavior.

## Consequences

### Positive

- Set-aside follows the reader across devices and survives cleared storage.
- One consistent model: every per-note judgment is a user-scoped link row.
- No content duplication; the table is tiny (a few UUIDs per mark).

### Negative

- Every aside toggle is now a network round trip; we show it optimistically and
  revert on failure, so a lost response is visible, not silent.
- One more table on the `notes` domain, and `kept` grows a field.

### Neutral

- No retention interaction: nothing here references `item_versions`, so the
  retention registry (`docs/extension-seams.md` §2 item 4) does not list it.
- The existing `localStorage` data is not migrated; a reader's older device-only
  set-asides are simply re-established on the server as they use it.

## Alternatives considered

- **A `set_aside` boolean on `note_marks`:** rejected. Set-aside is independent
  of pinning — a mark can be set aside without being pinned — so folding it into
  the pin row would force a placeholder pin or a nullable state machine.
- **Keep it device-local and add export/import:** rejected. It treats a
  correctness gap (curation can be lost) as a convenience feature, and every
  consumer would still special-case it.
- **Store set-aside in the note's `properties` JSONB:** rejected. It is a
  relationship to a highlight with referential-integrity needs (cascade on mark
  deletion), not free-form reader data.

## References

- `backend/migrations/versions/20261029_0900_0014_note_aside_marks.py`
- `backend/app/repositories/notes.py` (`aside_marks`, `set_aside`, `clear_aside`)
- `docs/data-model.md` §9 (note material), §8 (composite keys)
- `docs/auth-and-api.md` (notes routes)
