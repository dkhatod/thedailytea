# ADR-0026: Private account profile and local avatars

- **Status:** accepted (owner, 23 November 2026, as the record of the code that ships; was: proposed)
- **Date:** 2026-10-26
- **Deciders:** Human review pending; implementation scope approved by requester
- **Related:** TASK-PG0004; ARCHITECTURE.md §5; auth-and-api.md §1

## Context

The approved account/profile implementation adds account details, password
changes and private avatars. Papers remain the existing `profiles` aggregate;
account settings must not reinterpret that name or implement reserved seams.
The API/auth and documentation paths trigger a gated architecture review.

## Decision

Keep the authenticated `/v1/me` API behind SvelteKit's `/profile` forms and
private avatar proxy. Scope account SQL to the authenticated user. Use existing
signup validation and login throttling. Serialize password changes with the user
row lock, offload Argon2 verification/hashing, and revoke other sessions in the
same transaction. Changing timezone updates live paper schedule snapshots in
that transaction using existing schedule functions.

Store bounded, metadata-stripped RGB/RGBA PNGs under UUID-derived filenames in
an API-owned persistent volume, not a public static directory. Convert browser
images locally; retain PNG-only progressive upload without JavaScript. Enforce
same-origin mutations and private no-store responses. Deployment owns volume
backups and a web body limit with multipart headroom.

## Consequences

- No schema changes or reserved extension-seam implementations are required.
- The browser never needs an internal API URL or a public avatar resource.
- Local files require separate backups and shared storage for API replicas.
- The deliberately narrow PNG parser rejects interlaced/palette PNGs in native
  uploads; browser conversion produces an accepted PNG.
- This draft needs human review alongside the implementation. It does not claim
  acceptance or authorize reserved seam work.

## Alternatives considered

- Public static avatar files: rejected because avatars are authenticated data.
- Database blobs: unnecessary schema/storage expansion for this approved scope.
- Server-side JPEG/WebP decoding: browser conversion avoids a new image dependency.

## References

- docs/auth-and-api.md §1
- docs/testing-and-deployment.md §2
- harness/harness.toml doc_triggers
