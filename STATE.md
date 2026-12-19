# STATE — lane/page-png-picture-fetch-1

## Done
- `scripts/edition_reel/picture_fetch.py`: bounded HTTP(S) GET fetch-on-miss into hash-named cache;
  15 s timeout, 32 MiB cap, image content-type only, loopback/credentials/path-traversal refused,
  atomic temp+replace, cache reuse (no refetch), concurrency 4, distinct failure cause per URL.
- `scripts/page_png.py`: `--fetch-pictures` fetches missing plan URLs before shooting; no
  `picture_cache` withholding in page_png; unavailable URLs printed `<name> <hash16> <cause>`;
  nonzero unless `--allow-missing-pictures`. 425/425 lines.
- `scripts/edition_reel/pictures.mjs`: serves cached loopback stub URLs; `page.mjs` settle waits
  `img.decode()` and background decode, treating naturalWidth 0 / rejection as definitive failure.
- Tests `scripts/edition_reel/tests/test_picture_fetch.py`: local stub PNG/WebP fetch, atomic+reuse,
  distinct 404/403/timeout/content-type/too-large/empty causes, scheme/loopback/traversal/credentials
  refusal, page_png wiring/exit, slow real-reader red-pixel non-placeholder proof. Mutation: 5 fail red.
- Docs: page_png docstring, docs/composition-engine-operating.md, scripts/edition_reel/README.md.

## Proof
- Real `--fetch-pictures`:
  - watching-2026-11-15 phone: baseline page 1 `0/1 drawn broken 1`; fetch `7 fetched, 0 reused,
    0 unavailable`; all 10 phone pages 0 broken (page 1 1/1, p3 3/3, p4 1/1); cache 33 -> 40 files.
  - fullstory-2026-11-16 phone: `12 fetched, 0 reused, 0 unavailable`; all 37 phone pages 0 broken;
    cache 40 -> 52 files, 3,576,436 -> 9,560,135 bytes.
- Checks: verify-static-changed green; static_delta PASS new 0 pre-existing 0; seam 0; sizes 0 over;
  comments changed 0 unmarked; context_map green; rederive clean; log-lint 0; tip-audit 96/97 (lander
  receipt only) 0/4 walls stale; no merge/push.

## Next command (for the lander)
- Push/land; run land-suite at landed tip for the lander receipt; keep fetch mode opt-in unless owner
  rules page_png defaults to fetch.

## Open question
- Product runtime image load path untouched; if the real reader has a separate miss bug, that is a
  separate product lane (out of scope here).
