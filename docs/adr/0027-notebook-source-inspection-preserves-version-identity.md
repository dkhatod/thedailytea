# ADR-0027: Notebook source inspection preserves version identity

- **Status:** accepted
- **Date:** 2026-10-28
- **Deciders:** requester, through in-session approval on 2026-10-29
- **Related:** TASK-DK0061, ADR-0014, ADR-0025, `docs/reading-notebook-design.md`

## Context

The user approved integrating the study's source/comment/reference workflow into
account-backed `/notes`. The product currently shows only quotes in one margin
tab. Kept marks identify an immutable item version, but there is no independently
addressable content endpoint for that version. An article attachment instead
stores an item id and already resolves its display metadata from the latest saved
version. It does not preserve a historical version and must not claim to do so.

The annotation proxy also masks failed list/delete requests as successful empty
results. The highlight repository scopes marks by user but does not verify that
a supplied version belongs to that user before creating a mark. Notebook wiring
must not inherit these false-success or cross-owner behaviors.

## Decision

Keep existing relationships and add two authenticated, read-only recovery doors:

- `GET /v1/item-versions/{item_version_id}` returns exactly the owned immutable
  version: `item_version_id`, `item_id`, `type`, `title`, `url`, `published_at`,
  and the unchanged JSON `payload`.
- `GET /v1/items/{item_id}/latest-version` returns the same shape for the latest
  saved version, ordered deterministically by fetch time then version id. The
  notebook labels this relationship **Latest saved version**. It is not a live
  fetch of the publisher's URL or a claim about the version originally attached.
- Every query takes the authenticated `user_id`; foreign and missing resources
  both answer 404. No browser calls FastAPI directly. SvelteKit proxies carry
  the session, disable caching and preserve failures.
- Preserve body block order and text verbatim. Source reading is notebook
  inspection, not edition rendering or recomposition; frozen editions and item
  versions are never updated. Never fetch an outbound URL to recover a source.
- Annotation list/create verifies ownership of its version. Keep existing
  annotation CRUD, nonempty-comment validation and version/block/range anchors.
  Preserve non-success status through the proxy; failure is not an empty list or
  a successful deletion. Do not introduce a comment table or merge algorithm.

The margin reuses the study's presentation, with Comments, Sources and Links.
Comments come from the attached articles plus independently kept marks; bare
highlights remain available in Sources, not counted as comments. Pins remain
per-note relationships. Removing an attachment does not remove independent pins,
annotations or prose. Opening a passage selects its exact version and original
block. A missing version has no latest/title/default-source fallback.

Reference browsing stays separate from the central editing target. Library
reference actions, Links and ordinary body-link inspection open a margin preview;
only **Edit this note** changes the centre. Existing title-valued wiki text is
not upgraded into a durable id-based link format by this checkpoint.

All asynchronous loads/mutations retain note/version identity. A stale response
cannot replace a newly selected note or article. Failures preserve the central
draft and offer retry. Account appearance and device geometry retain ADR-0026.
No extra dependency, schema migration, local-vault connector or reserved extension
seam is introduced. The requester accepted this bounded contract through
in-session review on 2026-10-29. This approval does not extend to a local-vault
connector, a new relationship schema or changed retention guarantees.

## Proof

Tests must distinguish exact old versions from newer versions with the same item
or title, enforce ownership/404 and unchanged block payloads, preserve proxy
failures, protect against out-of-order requests, and demonstrate article/comment
and note-reference inspection without changing the central draft. Include saved
comment edits, failed mutation retry, source removal with independent pins,
source-free notes, keyboard tabs, narrow overlays and reload persistence.
Run the existing full gate, focused Chromium/WebKit journeys, official Svelte
analysis and generated OpenAPI drift checks. Firefox and physical touch/IME or
assistive-technology checks remain manual; fixture-browser evidence is not a
personal live-account check.
