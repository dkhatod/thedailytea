# STATE — lane/page-png-picture-fetch-1-pass3

## Done (pass3 fixes on bb9113598)
- Blocker 1: `scripts/edition_reel/picture_fetch.py` now parses numeric IPv4 labels with ASCII digits only and bounded lengths (decimal <=10, octal <=12, hex <=8) and refuses any non-ASCII host as named `invalid-url` before IDNA/DNS; malformed Unicode digit hosts (circled, superscript, fullwidth, Arabic-Indic), huge decimal labels, and mixed valid+invalid batches never raise/abort: bad URLs count `invalid-url`, valid URLs still fetch and cache.
- Blocker 2: `_valid_image` validates SVG structurally (`_valid_svg`: size <= `DEFAULT_MAX_BYTES`, no `<!DOCTYPE`/`<!ENTITY`, ElementTree parse, root `svg` or SVG namespace `svg`); truncated `<svg` returns `invalid-image` and is not cached; valid minimal SVG caches; missing Pillow now returns False (fails closed `invalid-image`) instead of fail-open; magic-positive raster garbage still rejected.
- Tests: new `scripts/edition_reel/tests/test_picture_fetch_hardening.py` (140 lines, 10 nodes) plus existing `test_picture_fetch.py`; owning run 41 passed, 0 failed, 0 skipped in 12.89 s including both slow real-reader nodes (with `frontend/node_modules` linked).
- Docs/worklog followups: pass2 worklog corrected for combined page capture proof, actual pass2 tip bb9113598 and final verify-changed 94 passed/68.7 s receipt; pass3 worklog records be-ambitious/reframe honestly and trial merge/order conflicts; docs/composition-engine-operating.md and scripts/edition_reel/README.md state exact SVG/Pillow/non-ASCII host behavior.

## Proof
- Owning tests: `uv run pytest scripts/edition_reel/tests/test_picture_fetch.py scripts/edition_reel/tests/test_picture_fetch_hardening.py -q` -> 41 passed in 12.89 s.
- Mutations (all restored): revert Unicode/numeric guard -> 6 failed/4 passed; revert numeric length bounds -> 2 failed/4 passed; SVG magic-only -> 1 failed/9 passed; PIL ImportError fail-open -> 1 failed/9 passed.
- Final substantive/derived/walls tip: 4338b4a72 (the final worklog/STATE/context-map receipt commit follows it; report names the final sha).
- Scoped checks at 4338b4a72: verify-static-changed green for 3 python files; verify-changed green 105 passed, 0 failed, 0 skipped in 74.2 s (static 10.0 s + tests 61.7 s, 10/885 files); static_delta PASS 0 introduced; sizes 0 over (694/700, new 140 test); comments 0 unmarked; seam 0; log-lint 236 tracked logs 0 red; tip-audit 96/97 (stale lander suite receipt only, 0/4 walls stale); rederive clean.

## Next command (for the lander)
- Follow the trial merge order note in pass3 worklog §11: merge after floor/land-79 and watching/band, resolve state/derived pins by re-derive (size_pins, rederive, context_map --write last), re-read/re-sign walls at merged tip, write lander STATE.md, then land-suite receipt; keep fetch mode opt-in unless owner rules page_png defaults to fetch.

## Open question
- Product runtime image load path untouched; if the real reader has a separate miss bug, that is a separate product lane (out of scope here).
