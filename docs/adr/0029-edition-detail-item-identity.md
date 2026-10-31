# ADR-0029: Edition detail exposes item identity for annotations and the notebook

- **Status:** accepted for bounded implementation
- **Date:** 2026-10-30
- **Deciders:** user, through the in-session design/contract review
- **Related:** ADR-0010 (full-text edition detail), ADR-0027 (notebook preserves
  version identity), the reader↔notebook study (in flight),
  `docs/auth-and-api.md`, `docs/data-model.md`

## Context

ADR-0010 made the edition detail response (`GET /v1/editions/{id}`) full-text:
each `EditionItemEntry` carries the article body, so the reader renders it.
ADR-0027 lets the study notebook open a saved reading beside the draft.

Both surfaces now let a user attach content to, and link back to, the exact
article they are reading:

- **Highlights and comments** are stored keyed on
  `(user_id, item_version_id, block_index, start_offset, end_offset)`
  (`backend/app/repositories/highlights.py`). The backend must know *which item
  version* the reader is annotating.
- The **notebook** keeps a saved reading and offers a "return to article" link,
  so it must know the item identity to land on the right version.

The edition detail response did **not** expose that identity. An entry was
addressed by `section_key` + `position`, which is not stable: positions change
on re-composition, and the immutable unit of user content is the `item_version`
(append-only, never updated — `docs/data-model.md`). So the reader had no way
to attach highlights/comments to the right version, or to re-open a saved reading.

## Decision

We expose the stable item identity on the edition detail response, per item.

1. `EditionItemEntry` (`backend/app/schemas/editions.py`) gains two **nullable
   string** fields:
   - `item_id` — the source item; a version belongs to an item.
   - `item_version_id` — the immutable version the reader is looking at; the
     key for highlights, comments, and notebook links.

   UUIDs are serialized as strings.

2. `get_edition` (`backend/app/api/v1/editions.py`) populates them from the
   `edition_items` row and the existing `item_versions` join. No new endpoint,
   no migration: additive, nullable fields on the full-payload, ETag-cached
   response ADR-0010 already ships. The OpenAPI spec and the generated TS
   client regenerate automatically (doc trigger: auto).

3. **Nullability.** Both are `None` when the item/version row is absent. In
   practice they are present (the composer builds editions only from the
   user's own versions); the null case is defensive.

4. **Scoping.** The query is user-scoped (`WHERE ei.edition_id = :id AND
   ei.user_id = :u`). The `item_versions` join now also carries
   `AND v.user_id = :u`, matching `get_edition_cuts`, so a foreign version's
   data is never read (the no-unscoped-reads invariant).

## Consequences

### Positive
- The reader attaches highlights/comments to the exact version and re-finds
  them on reload, because the identity is stable across re-compositions.
- The notebook "return to article" link and saved-reading re-open land on the
  right version.
- Reuses the immutable `item_version` unit; no new identity, no migration.

### Negative
- The response carries two extra short strings per item; negligible against the
  full body.

### Neutral
- Consumers that ignore the fields are unaffected (additive + nullable); older
  clients keep working.

## Alternatives considered

- **New per-item identity endpoint:** the full-payload response is already
  fetched and cached; a second round trip is not needed. Rejected.
- **Address by `section_key` + `position`:** not stable — positions shift on
  re-composition, and user content is keyed on the immutable version. Rejected.
- **Expose only the edition-level ID:** user content is per-item and per-block,
  so a per-item identity is required. Rejected.

## References

- `backend/app/schemas/editions.py`, `backend/app/api/v1/editions.py`
  (`get_edition`, `get_edition_cuts`).
- `backend/app/repositories/highlights.py` (the annotation key).
- ADR-0010, ADR-0027.
- `docs/auth-and-api.md`, `docs/data-model.md`.
