# STATE — lane/page-png-picture-fetch-1

## Done
- Added scripts/edition_reel/picture_fetch.py: bounded HTTP(S) GET fetch-on-miss into the hash-named
  warm cache, atomic writes, content-type/size/scheme/loopback/traversal checks, distinct failure causes.
- page_png.py: --fetch-pictures mode fetches missing plan URLs before shooting; no picture_cache
  withholding in page_png (plan never silently loses pictures); report lines for unavailable URLs;
  nonzero exit unless --allow-missing-pictures. 426 lines (budget 435).
- pictures.mjs serves cached loopback test URLs; page.mjs settle waits img.decode() and background decode.
- Tests: scripts/edition_reel/tests/test_picture_fetch.py (fast fetch/safety/CLI + slow real reader shot).
- Docs: page_png docstring, docs/composition-engine-operating.md, scripts/edition_reel/README.md.

## Real attempt
- watching-2026-11-15 phone --fetch-pictures: 7 fetched, 0 reused, 0 unavailable; before page 1 0/1
  broken 1, after all pages 0 broken (page 1 1/1, page 3 3/3, page 4 1/1); cache +7 files.
- fullstory-2026-11-16 phone --fetch-pictures: 12 fetched, 0 unavailable; all pages 0 broken;
  cache 40 -> 52 files.

## Next command (for the successor)
- Run mutation (revert fetch-on-miss), final context_map --write, worklog/STATE, verify-changed,
  verify-static-changed, static_delta, sizes, seam, comments, rederive, log-lint, tip-audit, review.

## Open question
- Product runtime cache is untouched (no product code changes); page_png now offline-fails instead of
  composing a second paper with pictures withheld, which is the owner's requested visual fidelity.
