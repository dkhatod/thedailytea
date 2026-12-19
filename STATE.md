# STATE — lane/watching-native-title-1-pass2

- Base lane/watching-native-title-1 @ 46893505f in /tmp/wt-wnt1p2; corpus present. Skip OptMem.
- Blocker: phone-frame page-part verticals overlap (size 22 / line 11) because `_render` omits
  `type_scale=frame.type_scale` and `_vertical`'s width-fit loop re-derives `line_px` from the
  previous step, decaying the leading ratio to 0.5.
- Approach: pass `frame.type_scale` into the page-part BlockContext; make `_vertical` recompute
  `line_px` from the stated ratio on every step and floor it at `ceil(size_px)` so a vertical cell
  can never overlap its neighbour; prove with phone+a4 synthetic and both refetched-night tests and
  mutation runs; render both nights a4/phone if playwright can be obtained.
- Next command: edit flow/measure/block_text.py + flow/desk_parts.py, add phone proofs.
