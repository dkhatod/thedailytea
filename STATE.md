# STATE — lane/watching-native-title-1-pass2

- Base lane/watching-native-title-1 @ 46893505f in /tmp/wt-wnt1p2; corpus present. Skip OptMem.
- Phone spine blocker fixed (root causes: `flow/desk_parts.py::_render` omitted
  `type_scale=frame.type_scale`; `flow/measure/block_text.py::_vertical` re-derived `line_px` per step
  and decayed the leading ratio): page parts carry the frame's type cell; vertical width-fit
  recomputes `line_px` from the stated ratio with a `ceil(size_px)` floor.
- Measured: A4 unchanged 44.0/54.0 w44 h594/648; phone 22.0/27.0 w22 h297 and 21.5/26.0 w22 h312 on
  both refetched nights; no vertical has `line_px < size_px`. Rendered 100 % (page_png, node_modules
  APFS-cloned from /tmp/wt-db1 after lock sha match): both nights a4 p39/40, phone p63/64 (n1) and
  p66/67 (n2); pixel analysis 0 ink rows outside any glyph cell, min gap 15/17 rows A4, 7/8 phone.
- Owner visual addition fixed: `flow/desk_forms.py::_draw` no longer replaces a desk page when a
  chosen procedure draws nothing (Anime `page.atelier` plate -> `plate.unavailable` on live-2026-11-16);
  keeps the desk's own page + states reasons, drops inserted blank pages; dead `_cap`/`pages_of`
  deleted so desk_forms stays 619/619. New `test_curated_desk_page_content.py`: red 8 failed 45.06 s,
  green 8 passed 48.07 s. live-2026-11-16-refetched a4 p27 now 66 primitives / 15 anime items (was
  3 / 0), phone p52 29 / 7 (was 3 / 0); page counts unchanged (live 37/67; refetched 35/66).
  `page_hashes --check` 6/6; `page_compositions_baseline.py --write` byte-identical.
- Proofs/tests: page_parts 20 + page_compositions 7 + desk_page_content 8 = 35 passed 179.09 s;
  related 40 passed 7.12 s + 35 passed 376.57 s (3 heavy captured_days deselected); focused owning
  group (before empty-page fix) 100 passed 417.48 s; both phone mutations red (drop type_scale ->
  phone 40/49; old leading loop -> phone 22/16). Tracked writer
  `backend/tests/page_compositions_baseline.py --write` (36.8 s, byte-identical; budget 295->273).
- Followups: pass1 worklog metadata fixed (tip 46893505f, 27 files, 13 python files) + pass2
  correction; docs decisions/style-authoring/composition-engine updated (Provisional narrowed to art
  judgement).
- Checks: verify-static-changed BASE=46893505f green (5 python files); static_delta PASS; seam 2
  curated checks passed; sizes whole tree 0 over budget; comments 0 unmarked; context_map green;
  rederive every pin matches; log-lint 0 red; tip-audit 97/98 (lander suite receipt only), 0/4 walls
  stale; verify-changed plan 245 files (honest gap; owning run directly); trial merges: land-79
  clean, band lanes conflict only 4 derived/STATE, debloat B pass3 conflicts 8 product files + tests/docs.
- Next command: review (watching-native-title-1-pass2); no merge/push.
