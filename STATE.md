# STATE — lane/watching-native-title-1-pass2

- Base lane/watching-native-title-1 @ 46893505f in /tmp/wt-wnt1p2; corpus present. Skip OptMem.
- Blocker fixed (root causes: `flow/desk_parts.py::_render` omitted `type_scale=frame.type_scale`;
  `flow/measure/block_text.py::_vertical` re-derived `line_px` per step and decayed the leading ratio):
  page parts now carry the frame's type cell, and vertical width-fit recomputes `line_px` from the
  stated ratio with a `ceil(size_px)` floor.
- Measured: A4 unchanged 44.0/54.0 w44 h594/648; phone 22.0/27.0 w22 h297 and 21.5/26.0 w22 h312 on
  both refetched nights (day-2026-12-01-refetched, day-2026-11-30-refetched); no vertical has
  `line_px < size_px`.
- Proofs: `test_curated_page_parts.py` 20 passed in 48.68 s — data-only/second-desk/custom-section/
  two-band tests parameterized over a4+phone, 40 px wide-box type-cell test (phone 36/44 vs A4),
  narrow shipped-box test, both-nights a4+phone test, both mutations red (drop type_scale → phone
  40/49; old leading loop → phone 22/16).
- Rendered 100 %: page_png with node_modules cloned APFS from /tmp/wt-db1 (same package-lock sha);
  both nights a4 p39/40 and phone p63/64 (n1), p66/67 (n2). Pixel analysis: every glyph cell has ink,
  0 ink rows outside its `line_px` cell, min blank gap 15/17 rows A4 and 7/8 phone.
- Followups: tracked writer `backend/tests/page_compositions_baseline.py --write` (byte-identical,
  36.8 s; page_compositions budget lowered 295→273); pass1 worklog metadata fixed (tip 46893505f, 27
  files, 13 python files) plus pass2 correction; docs decisions/style-authoring updated (Provisional
  narrowed to art judgement).
- Checks: verify-static-changed BASE=46893505f green (5 python files); static_delta PASS; seam 2
  curated checks passed; sizes whole tree 0 over budget (30 pre-existing over ceiling); comments 0
  unmarked; context_map green; rederive every pin matches; log-lint 0 red; tip-audit 97/98 (lander
  suite receipt only), 0/4 walls stale; focused owning 7 files 100 passed 417.48 s; verify-changed plan
  selects 245 files (honest gap; owning run directly); trial merges: land-79 clean, band lanes conflict
  only 4 derived/STATE, debloat B pass3 conflicts 8 product files + tests/docs.
- Next command: review (watching-native-title-1-pass2); no merge/push.
