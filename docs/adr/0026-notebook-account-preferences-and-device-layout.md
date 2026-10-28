# ADR-0026: Notebook appearance belongs to the account; layout belongs to the device

- **Status:** proposed (account/device split approved by the requester; schema/API draft for review)
- **Date:** 2026-10-28
- **Related:** TASK-DK0061, ADR-0014, ADR-0025

## Context

Notebook appearance currently lives in one unscoped browser key. Site-data removal, another origin, another browser, or another device loses those choices. Accounts using the same browser also share that key. The requester approved account defaults plus device-local layout, and deferred the local Obsidian connector to a blocked task.

## Decision

Store seven validated notebook appearance fields per authenticated user: theme, accent, writing font, integer size (15–25px), page width, list density, and source editor mode. Use a separate `notebook_prefs` row keyed by `user_id`, with account-deletion cascade and database checks. This is not a general untyped settings bag and does not change composed newspaper typography.

Expose authenticated, same-origin-protected `GET` and `PUT /v1/notebook/prefs` through SvelteKit. The response is `{user_id, saved, preferences}`; `preferences` contains `theme`, `accent`, `font`, `size`, `width`, `density`, `source_mode`. GET returns defaults and `saved: false` without creating a row. PUT validates the complete appearance record and returns `saved: true`. An `only_if_unset=true` PUT atomically creates only when absent and otherwise returns the existing record; use this for deliberate legacy import, never to overwrite another device's saved defaults. Ordinary edits use full-record, last-accepted-write semantics in this first version. No multi-device collaborative settings merge is implied.

The response's own user id names the local device cache. Never use a session token as a cache key. Local pane visibility, margin width, scroll and zoom are not sent to the account endpoint. Apply responsive safety even to remembered geometry.

The server copy wins on a successful load. Failed loads are not an absent row: do not auto-save defaults, import old storage, or treat a missing response as saved. Saving is optimistic and serialized, newer edits coalesce, and failures remain visible with retry. An earlier save acknowledgement must not overwrite newer controls. Browser cache failure must not block API saves or editing.

The legacy unscoped key cannot prove which account chose it. Offer explicit import only when this account has no saved row; do not silently assign legacy choices to whichever account logs in next. Never clear an unreadable legacy key as a side effect of rendering. Loss of browser storage loses device layout, not account preferences. Database backup remains an operator responsibility.

## Vault boundary

A server filesystem path is not a remote user's local directory. Existing prototype vault writes are not promoted to authenticated product sync here. A later local connector must use revocable scoped authentication, stable note identity, managed-file ownership, and conflict-safe two-way reconciliation. No arbitrary host paths from browser requests, whole-vault pruning, or silent overwrite of external edits.

## Verification

Repository and API tests prove defaults without writes, round trips, closed sets/bounds, user isolation, auth/origin protection, conditional initialization and concurrent initialization. Frontend tests prove API round trips, fresh-browser restore, account-specific device keys, no writes after a failed load, deliberate legacy import, serialized saves, visible failure/retry, and device geometry exclusion. Existing notebook/editor/browser journeys remain green.
