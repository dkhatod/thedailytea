# ADR-0197: the reader gets a projected, split, precompressed page plan

**Status:** Proposed · **Date:** 2026-12-17 · **Supersedes:** nothing · **Amends:** 0089 §6, §7 (the
reader's plan route)

## Context

A stored page plan is the whole artifact: `ledger`, `findings`, `score`, `printed_bodies`,
`provenance`, `badness`, `scale_step` and each page's fit records are read by the judge, the critic
and the review station (`app.curated.critic`, `app.curated.probes.review`). The reader draws none of
them. Measured on the dev database (`a4`, gzip-9 mtime 0) with `reader_plan.wire_artifacts()` and
`reader_plan.json_bytes` (canonical sorted-key JSON — the bytes the route actually serves; the
scout's insertion-order `json.dumps` gzip differs by <3 %):

| plan | stored raw / canonical gzip | reader projection (wire_artifacts[0]) | page 1 slice |
|---|---:|---:|---:|
| No. 1, 60 items (20 pages) | 954,783 B / **84,628 B** | 563,982 B / **31,724 B** | **1,184 B** |
| No. 1, 263 items (62 pages) | 6,520,504 B / **746,562 B** | 2,032,926 B / **122,251 B** | **2,251 B** |
| No. 3, 14 items (25 pages) | 820,724 B / **66,959 B** | 550,956 B / **36,191 B** | **1,863 B** |

Before this decision the reader downloaded every byte (the `ledger` is 20–45 % of a plan's text),
the proxy route re-ran `gzipSync(level 9)` per request, and the API sent `ETag` but never answered
`If-None-Match` with 304. Node's plan route also could not pass a gzip body through untouched:
Node fetch decodes `Content-Encoding: gzip` and keeps the header.

## Decision

**The reader wire is the projection of the stored plan, one page at a time, precompressed and
ETagged at publish; the stored plan remains the judge/critic view.**

- `app.services.reader_plan` owns the projection (`reader_plan`), the per-page slice (`slice_plan`)
  and the canonical bytes + gzip-9 + strong ETag (`wire_artifacts`). Its field sets are pinned to
  `frontend/src/lib/curated/page-plan.ts` and to the reader components' reads by
  `backend/tests/test_reader_plan.py`; `page.refs` and `page.blocks` stay because the reader model
  reads them (`memory.ts` `seenItemIds`, `frameContinuity.ts` `mapFramePage`).
- `edition_publish.write_edition` (re-exported by the `edition_writer` shim) stores the gzip bytes
  and ETag per frame (`page_n = 0`) and per page in `edition_plan_wire` (migration `0043`), in the
  same transaction as the plan. The plan row is never rewritten; an edition composed earlier gets its
  wire built on demand and cached in-process, keyed by `(user_id, edition_id, frame_id, page_n)` so
  a warmed entry cannot answer another reader.
- `GET /v1/editions/{id}/plan?frame=&page=` answers the projected plan (or one page slice) as
  canonical JSON with its own strong ETag, `Cache-Control: private, max-age=31536000, immutable` and
  304 on `If-None-Match`. `GET /v1/editions/{id}/plan/wire?frame=&page=&encoding=gzip|identity`
  answers the reader document alone for the internal hop, naming the representation in
  `X-Plan-Encoding`; the SvelteKit route states `Content-Encoding: gzip` to the browser and streams
  the stored bytes with no per-request compression.
- The reader asks for `?page=1` first, draws the first sheet, then asks for `2..page_count` one page
  at a time. A frame switch reads the whole plan in one answer so the reader's place can be matched.

## Consequences

### Positive

- The first sheet is 1.2–2.3 kB gzip (measured) instead of 85–747 kB canonical gzip; the whole
  projected plan is 2.7× smaller gzip on the 60-item edition and 6.1× on the 263-item edition.
- No compression CPU on the read path; both representations answer 304.
- The judge/critic view is untouched and needs no wire fields.

### Negative

- A plan now has two contracts (stored and reader); the pin test is the guard. A new field read by
  the reader fails the pin until it is added to `reader_plan.py` and the wire is republished.
- `reader_plan_wire` adds one table and one publish-time compression pass per edition (measured
  20.5 ms median of 7 runs, 20.2–22.2 ms, for the 20-page plan: 21 gzip-9 calls over ≤29 kB slices).

### Neutral

- Old editions without `edition_plan_wire` rows are projected and cached on demand; no backfill.

## Alternatives considered

- **Project only on the client:** the bytes still cross the network and node still compresses per
  request.
- **Brotli-11 per request:** 327.8 ms on a 587 kB fixture against 5.9 ms for gzip-9; brotli belongs at
  publish if a second encoding is added (this change stores gzip-9 only).
- **Keep `page.refs` / `page.blocks` off the wire to save ~1 kB gzip:** they are read by
  `seenItemIds` and `mapFramePage`; dropping them would change the reader's memory and frame mapping.

## References

- `harness-local/agent-workflow/records/studies/read-path-scout-2026-12-17.md` §4.5–4.6, §8 A3/A4/C2
- `backend/app/services/reader_plan.py`, `backend/migrations/versions/20261217_1200_0044_edition_plan_wire.py`
- `frontend/src/lib/curated/wire-identity.render.test.ts` (DOM equality), `backend/tests/test_edition_plan_wire.py`
