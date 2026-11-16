# ADR-0090: a drawn picture is resized for the page, cached, and served through SvelteKit

- **Status:** accepted (owner, 16 November 2026)
- **Date:** 2026-11-16
- **Deciders:** the owner (decision of 16 November 2026, plan §8.0); draft by the manager's delegate (`TASK-DK0379`)
- **Related:** ADR-0036 (the worker's render door), ADR-0089 (the curated plan the reader draws),
  `docs/extension-seams.md` ("Image caching is required before moodboards"), `docs/auth-and-api.md`
  §4-5, `docs/ARCHITECTURE.md` §4 (FastAPI is internal)

## Context

Real sources serve 4-5 MB originals. The paper draws a lead picture at about 350-470 px wide, so
19 of every 20 bytes are thrown away by the browser — after they have crossed the network. Measured
on the dev instance, one real day: the readable edition is 30 plan pages with 56 pictures, the first
sheet takes 15.8 s to paint on a desktop connection, and the print output is 49 MB, because every
picture is embedded at its original size.

Three facts shape the decision:

1. `app/fetch` already owns the network rules — it refuses private, loopback and link-local
   destinations on every hop, caps the body, limits redirects and timeouts. A second guard would be
   a second rule to keep true.
2. The reader draws the plan's picture primitive (`<img src>` inside the box the composer measured),
   and a primitive names `item_id` for a story's own picture. Furniture art names none.
3. A picture's url is not a capability: it must only be fetched when it belongs to a story the
   asking reader can read.

## Decision

1. **The backend resizes, once.** `Pillow` decodes the original and encodes WebP at one of three
   fixed widths — 480, 960, 1440 — chosen by the reading box: the reader asks for the smallest width
   at least `ceil(box_px × devicePixelRatio)`, capped at 1440. A request for another width snaps to
   the nearest set member. No JPEG fallback: every browser the reader targets decodes WebP, and a
   second format doubles the cache for no reader.
2. **One internal route, item-scoped.** `GET /v1/items/{item_id}/picture?url=<encoded>&width=<n>`
   answers `image/webp`. The item id is the scope and the proof at once: the route reads that
   item's stored payload for the caller, answers 404 unless the url is in it, and 404 for an item
   of another reader (never 403). An arbitrary url therefore cannot be fetched, even by an
   authenticated reader.
3. **A disposable disk cache.** One file per `sha256(url) + width + format` under
   `PICTURE_CACHE_DIR` (default `.cache/pictures`), written atomically (temporary file, then
   rename) and evicted oldest-modified-first past `PICTURE_CACHE_MAX_BYTES` (default 512 MB). The
   cache is never a source of truth and never a database row: a cold cache costs one resize.
4. **SvelteKit streams it, same origin.** `GET /api/pictures/{item}/{width}?url=…` forwards the
   session, streams the body and answers `Cache-Control: private, max-age=31536000, immutable`
   with an `ETag`. The browser never calls FastAPI (ADR-0036 aside: this is a read, not a render).
5. **Only a story's own picture is proxied.** A picture primitive that names no item keeps its raw
   url (the same rule that keeps an open proxy closed). The station keeps raw urls too: its dev
   bundle has no reader session to scope a picture by.
6. **Every failure is a clean 404.** A refused destination, a body over the cap, a non-image
   content type, an undecodable file: the internal route answers 404 and SvelteKit passes it on.
   The reader's picture primitive already falls back to its alt label on `onerror`, so a missing
   picture is a label, never a broken layout.
7. **The proxy records what it measured, in the cache index only.** It never writes an item's
   payload on a read: a GET that changes the composer's input is a trap. Ingest keeps reading
   header sizes (`app/services/picture_sizes.py`), which is where a payload gains a size.

## Consequences

### Positive

- A paper's first sheet stops waiting for originals: the same lead is a WebP of tens of kilobytes.
- Print embeds the drawn sizes instead of the originals (the 30-page PDF above was 49 MB).
- No open proxy: a url is only fetched when it is one of the reader's own stories' pictures.
- One network rule (`app/fetch`) and one cache, so a plugin and a picture cannot disagree about
  what the server may reach.

### Negative

- A new dependency (`Pillow`) with native wheels; it is the only code here that decodes pixels.
- The first reader of a picture pays the resize; every later one pays a file read.
- A disk cache needs a cap, an eviction rule and a directory that survives a deploy.

### Neutral

- An edition's frozen plan still states the original url: the resize is a drawing concern, not a
  stored one. A future step that freezes the resized width per picture would change the contract.

## Alternatives considered

- **Fetch on the client from the CDN url** (what happens today): 4-5 MB per picture, 15.8 s to the
  first sheet, 49 MB to print, and a reader on a train sees blanks.
- **A url-only route** (`GET /v1/pictures?url=`): no item to prove the url belongs to the reader,
  so it is an open proxy with a scope check that has to scan payloads.
- **A cached row per picture in Postgres** instead of files: durable, but a migration, a second copy
  of the same bytes, and a cache that can no longer be thrown away.
- **Resize at ingest** (store the derivative beside the item version): no route and no cache, but it
  resizes pictures nobody draws, and an immutable version table is the wrong place for a drawing
  decision that changes with the frame.

## References

- `harness-local/agent-workflow/handoffs/DK0379-picture-proxy-brief.md` (the brief and its proofs).
- `docs/extension-seams.md` "Image caching"; `docs/auth-and-api.md` §4-5; ADR-0036, ADR-0089.
