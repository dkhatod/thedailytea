# ADR-0125 — A cut-out is served only where the server can prove which original it cut

**Status:** accepted under the owner's delegated architectural grant **D296**, pending the literal
boundary correction recorded below (FD1b, 2 December 2026; DESIGN-FD1b-cutout-delivery.md REVISION 1).
**Not claimed:** browser-verified — the ordinary authenticated-reader smoke is deferred to the
integrated final check, not proved by this lane.
**Date:** 2026-12-02
**Deciders:** manager (approved A′ with six required fixes), FD1b.
**Related:** ADR-0090 (pictures are resized for the page, §2/§4 — the proxy this route copies),
ADR-0094 amendment 07 (a picture offers a cut-out; `services/cutout_store.py`), ADR-0122 (the
drawing vocabulary; `contracts/page_draw.Clip.cutout_src`), `docs/auth-and-api.md`.

## Context

A plan states a matte cut-out as `/cutouts/<digest>.webp` (`PictureCutout.url`,
`services/picture_passes._matte_payload`). The bytes live in a disposable derived store
(`services/cutout_store.py`), keyed by `core.matte.digest(model, body)` =
`sha256(model ‖ FACTS_VERSION ‖ sha256(body))`. The reader draws the mask with a CSS
`mask-image`, so the address is fetched by the browser — and today **nothing serves it**: the
reader's only picture route is `/api/pictures/{item}/{width}`, which proxies
`/v1/items/{item_id}/picture`.

Two things are therefore missing, and they are different questions:

1. **Delivery.** No route serves a cut-out at all, so a real page can never print one. FD1b
   proves the drawing by serving the store from the shooter (`scripts/edition_reel/pictures.mjs`)
   — a diagnostic, not a reader path.
2. **Authority.** A digest is `sha256` of a *public* picture's bytes: guessable for a known
   cover, and shared by every reader whose item holds that picture. Serving the store by digest
   would let any caller read any plate; the picture route's own proof
   (`position(:url in CAST(payload AS text)) > 0`) is a substring search over a payload that can
   also carry article text, so it is not an exact provenance for a *new* asset class.

Measured on the real night: page 17 of `2026-12-01-refetched` prints the Anime plate with the
figure cut by `isnet-anime` (2.0 s, 2279 MB peak, `holds_px` 460) and the mask is a
`/cutouts/c858….webp` the reader cannot load.

## Decision

**We will serve a cut-out only through an item-scoped route, and only when the server can prove
that the plate was cut from that item's own stored picture, by the model the plate names.**

1. **The measurement records its provenance.** The printed-picture measurement that already spends
   the matte (`services/picture_passes._state_cutout`) writes, in the plate's own sidecar, under
   `provenance`:
   `{model, facts_version, content_digest, sources: [url, …]}` — the model, the facts version, the
   sha256 of the bytes it read, and every source address it has *verified* those bytes for. The
   formula is `core.matte.expected_digest(model, content_digest)`, the same one the store's key
   uses, so the record can be re-checked without the bytes.
2. **A cache hit verifies and can backfill a source; it never re-runs the model.** When the plate
   already exists, the pass recomputes the key from the body it holds and the model the sidecar
   names. A sidecar with no provenance is given one (the fix that makes plates written before this
   ADR servable); a sidecar whose record is malformed, whose key does not recompute, or whose
   content digest is not the body's is **refused** (`provenance_inconsistent`) and never served.
   A source is added only after that check, so two legitimate URLs of one picture share one plate
   and neither revokes the other.
3. **The route proves three things before one byte is read out:**
   `GET /v1/items/{item_id}/cutout?url=/cutouts/<digest>.webp`, internal FastAPI, proxied by
   SvelteKit (`frontend/src/routes/api/cutouts/[item]/+server.ts`, the existing `pictureProxy`):
   - the caller owns `item_id` (a scoped read; another reader's item is 404, never 403);
   - the sidecar's provenance **recomputes to the plate's digest** and names the model the plate
     names;
   - one of its verified `sources` is **exactly** one of the item's stored picture addresses,
     read as structured picture objects from the item's stored versions (`image.url`,
     `image_extra_large.url`, `pictures[].url`) — never a substring of a payload, never a url the
     request invents.
   The plate is served `image/webp`, `Cache-Control: private, max-age=31536000, immutable`.
   Every refusal is 404 with no detail. GET never runs inference.
4. **Only the reader proxies.** The reader resolves a store-relative cut-out to
   `/api/cutouts/<item>?url=…`. An absolute `https://` cut-out is not proxied in reader mode (it is
   not that reader's asset, and fetching it would leak the reader's address to a third host); it
   prints uncut. The review station keeps `raw` mode for specimens, which is diagnostic.
5. **The store's pair is not a transaction.** `CutoutStore.write` replaces two files one at a time;
   the reader path therefore serves only a pair whose record verifies against the plate's name, and
   an interrupted write (a plate with no sidecar, a sidecar with no plate) is a 404.

**Scope of the first slice, stated rather than assumed.** An item's stored picture addresses are
the lead picture (`payload.image.url`), its extra-large sibling when the source states one
(`payload.image_extra_large.url`), and the payload's own body pictures (`payload.pictures[].url`).
A cut-out whose source address is none of those is refused: a *rendition* the plan prints but the
item never stored (AniList's `large` file name) is not an alias we invent. The plate's own
rendition choice and the cut-out's source must be the same address before a registered pair (B)
can be claimed; that belongs to B's design, not to this route.

### Amendment 01 — the reference's shape is literal (2 December 2026)

`digest_of` first kept the leaf after the last slash, so `https://evil.test/<digest>.webp`,
`../../<digest>.webp` and `/wrong/<digest>.webp` each carried a *real, authorised* digest through
the shape check; the endpoint's 404s for those classes were only ever reached because the tests used
an invalid leaf. The accepted shapes are now literal and exactly two: the plan's reference
(`/cutouts/<digest>.webp`) and the store's bare leaf (`<digest>.webp`, the helper's own contract).
Red first: `test_api_cutouts_db.py::test_only_the_documents_reference_shape_is_accepted` holds a
valid plate, record and item and refuses the three foreign shapes; `::test_the_documents_reference_and_a_bare_leaf_are_the_two_shapes`
states both accepted shapes and seven refused ones.

## Consequences

### Positive

- A reader's page prints the matte its plan states, and no one else can: the digest alone is not
  a key, and an item that does not hold the picture cannot read the plate.
- The provenance lives with the plate (one JSON beside it), so it survives a cold compose, a
  re-compose and a different frame, and it costs no table, no migration and no version write
  (append-only `item_versions` untouched).
- The same record answers the question B needs ("did these two parts read the same bytes?").
- A cache hit can be enriched, so plates written before this ADR become servable without
  re-running a model.

### Negative

- Two files, not one write: an interrupted store leaves an unservable plate. Accepted; it is a
  cache, and the next measurement rewrites both.
- The first slice refuses a plan's alternate rendition when the item never stored it. A page whose
  plate draws `large` while the item stored `medium` prints its figure uncut until the measurement
  cuts the address the plan draws (named, not hidden).
- One scoped read and up to 64 hex of parsing per cut-out request; the picture route pays the same.

### Neutral

- `docs/auth-and-api.md` gains one row for the route; the OpenAPI schema grows by one path.

## Alternatives considered

- **Serve the store by digest** (`/cutouts/<digest>.webp`): one line, no authority. A digest is a
  hash of public bytes, guessable for a known cover. Rejected.
- **Reuse `PictureScopeRepo.holds`' substring search**: it would authorise any digest whose text
  appears anywhere in a payload (a markdown body, a caption). Rejected as authority for a new asset.
- **Persist the offer on `item_versions`**: violates append-only (`docs/data-model.md`), and MK1
  spends the matte on printed pictures, not at ingest. Rejected.
- **An edition-scoped route** reading the frozen plan: the plan is composition state, not asset
  provenance (a plan composed from a measured overlay can name a plate nobody recorded), and each
  page re-authorises the same asset with a plan parse. Rejected for this asset; it stays the right
  shape for an asset with no owning item.
- **Inline the plate in the plan** (base64 in `clip.mask`): ~300 KB per picture per page.
  Rejected.

## References

- `harness-local/agent-workflow/evidence/foundation/DESIGN-FD1b-cutout-delivery.md` (REVISION 1,
  the manager's six required fixes).
- `backend/app/services/picture_passes.py::_state_cutout`, `::_matte_payload`;
  `backend/app/services/cutout_store.py`; `backend/app/core/matte.py::digest`.
- ADR-0090 §2/§4; ADR-0094 amendment 07; `docs/auth-and-api.md`.
