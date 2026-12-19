# STATE — lane/page-png-picture-fetch-1

## Done
- Recon: page_png passes picture_cache to cached_compose, so cold-cache pictures are negotiated away;
  offline router serves cache hash or aborts; warm cache only had 33 URLs from day-2026-12-02.
- Work log started at evidence/worklogs/lanes/page-png-picture-fetch-1.md.

## Next command (for the successor)
- Write red tests in scripts/edition_reel/tests/test_picture_fetch.py (local stub PNG/WebP, failure causes,
  reuse, safety, page render non-placeholder); then implement scripts/edition_reel/picture_fetch.py and wire page_png/page.mjs.

## Open question
- Does page_png stay offline-by-default with an explicit --fetch-pictures mode, or fetch by default?
- Design: explicit --fetch-pictures; no picture_cache withholding in page_png; report unique URL failures by cause.
