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
- Tests in `scripts/edition_reel/tests/test_picture_fetch.py`: 31 passed (31 fast+slow; 2 slow
  reader tests: valid red pixel still draws, corrupt cached `.jpg` counted broken 1/missingFrames 1
  and `page_png.main` exit 1).
- Docs/worklog followups: `docs/composition-engine-operating.md` and
  `scripts/edition_reel/README.md` state exact attempts/timeouts/size/600-item budget, byte checks
  and address refusal; parent worklog pre-watching bytes, real passtip sha and base baseline
  provenance corrected; pass2 worklog records be-ambitious/reframe.

## Proof
- Owning tests: `uv run pytest scripts/edition_reel/tests/test_picture_fetch.py -q` -> 31 passed.
- Mutations and scoped checks: see pass2 worklog (recorded after final commit).

## Next command (for the lander)
- Run land-suite at landed tip for the lander receipt; keep fetch mode opt-in unless owner rules
  page_png defaults to fetch.

## Open question
- Product runtime image load path untouched; if the real reader has a separate miss bug, that is a
  separate product lane (out of scope here).
