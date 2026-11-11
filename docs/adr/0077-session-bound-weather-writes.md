# ADR-0077: Bind weather preference writes to the originating session

- **Status:** Draft
- **Date:** 2026-11-11
- **Related:** ADR-0062, ADR-0063, TASK-PG0040

## Context

Weather preferences include a location and are replaced as a full snapshot. A queued write can outlive the panel that created it. If the browser signs in to another account before the write is sent, the current cookie alone can attribute the old snapshot to the new account.

## Decision

A weather preference read returns an opaque write token bound to the authenticated session. A write must carry that token. A missing or mismatched token returns 409 without writing or returning the location. The token uses a domain distinct from the appearance token and does not expose the session cookie.

A layout-scoped owner orders reads and writes across panel remounts. A session conflict discards queued writes for the old token rather than retrying them for a different account. Navigation, visibility changes and cross-tab notifications invalidate stale weather state before reloading it. Session notifications contain no account or location data.

Weather preference requests count as authenticated session activity. The API remains internal; the browser uses the SvelteKit proxy. See `docs/auth-and-api.md` for the request and response contract.

## Consequences

- A queued location cannot be saved under a different session merely because the browser cookie changed.
- Writes are ordered within a layout instance, not across tabs or devices.
- The client must load a token before saving. On a session conflict the reader must reload and choose again.
- Cross-tab notifications require BroadcastChannel or browser storage. When both are unavailable, navigation or tab visibility triggers revalidation.

## Alternatives considered

- **Use only the current cookie:** a queued snapshot can be attributed to a later session.
- **Use a user ID supplied by the browser:** an identifier is not proof that the write belongs to the active session.
- **Cancel pending requests on unmount:** cancellation cannot guarantee a request has not already reached the server and does not bind later queued writes to their originating session.
