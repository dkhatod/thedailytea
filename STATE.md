# STATE — lane/page-png-picture-fetch-1-pass2

## Done (pass2 fixes on 6c8fcb370)
- Safety: `scripts/edition_reel/picture_fetch.py` canonicalizes IPv4 shorthand/octal/hex/short
  and IPv6, resolves every hostname and refuses any resolved loopback/private/link-local/
  metadata/CGNAT/unique-local/unspecified/multicast/documentation/reserved address; validates every
  redirect target; connection re-resolves, validates and pins one allowed address (DNS rebinding).
  `allow_loopback=True` is the explicit test-stub seam only.
- Decode truth: fetch requires image content-type plus magic matching kind and Pillow verify
  (`invalid-image`); undecodable bytes are never cached. `page.mjs` settle records
  decode rejection/naturalWidth 0 and init-script `img` error events; `pictures.mjs` tally excludes
  failed URLs from printed and counts them broken; `page_png` exits nonzero unless allowed.
- Tests in `scripts/edition_reel/tests/test_picture_fetch.py`: 31 passed (29 fast + 2 slow
  reader tests: valid red pixel still draws, corrupt cached `.jpg` counted broken 1/missingFrames 1
  and `page_png.main` exit 1).
- Docs/worklog followups: `docs/composition-engine-operating.md` and
  `scripts/edition_reel/README.md` state exact attempts/timeouts/size/600-item budget, byte checks
  and address refusal; parent worklog pre-watching bytes, real pass1 tip sha and base baseline
  provenance corrected; pass2 worklog records be-ambitious/reframe honestly.

## Proof
- Owning tests: `uv run pytest scripts/edition_reel/tests/test_picture_fetch.py -q` -> 31 passed.
- Mutations: address refusal disabled -> 21 failed/8 passed; `_valid_image` bypassed -> 1 failed;
  tally ignored decode failure -> 1 failed; page failure capture disabled -> 1 failed; all restored.
- Scoped checks: static_delta PASS (0 introduced); sizes 0 over; comments 0 unmarked; seam 0;
  log-lint 0 red; tip-audit 96/97 (lander suite receipt only), 0/4 walls stale; rederive clean;
  verify-changed green at final tree (see pass2 worklog and report for final sha/counts).

## Next command (for the lander)
- Run land-suite at landed tip for the lander receipt; keep fetch mode opt-in unless owner rules
  page_png defaults to fetch.

## Open question
- Product runtime image load path untouched; if the real reader has a separate miss bug, that is a
  separate product lane (out of scope here).
