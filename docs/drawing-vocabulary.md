# Drawing vocabulary

The moves a page can draw; shapes live in `backend/app/curated/contracts/shots.py` and page parts draw from `backend/app/curated/styles/` data. A designer picks the move, copies the row, and changes numbers; every move is a row with a structured reason.

| Move | Plan/style row |
|---|---|
| A figure breaks its frame | picture drawn twice with `{ "type": "picture", "source": "picture", "clip": { "by": "mask" }, "z": 2 }` |
| Type in depth | a text numeral with `z` below the cut-out's `z` |
| An outlined numeral | `stroke_only`, `stroke_px`, `stroke_tone` on a text primitive |
| Screentone | `filter { "kind": "screentone", "ink": ..., "pitch_px": ..., "angle_deg": ... }` |
| Duotone / one colour | `filter { "kind": "duotone", "dark": ..., "light": ... }` / `{ "kind": "one_colour", "ink": ... }` |
| Bars or rings from stated counts | `shape` with `series { "source": "entries" | "metrics", "code": ..., "mark": "bar" | "ring" }` |
| A slanted strip | `transform { "rotate_deg": ..., "origin": [0.5, 0.5] }` |
| The vertical spine | `writing_mode: "vertical"` on a text primitive |
| A chart of one colour | a `shape` mark's `fill` |
| An ordered row with a stated duration | a `rows` part over `ItemFacts.rows`; the duration rides its last line as the right-aligned tail, and a long title wraps inside its own row |

A requested clip with no picture or offer states `clip.unavailable {by, cause, need_px}` (kind `layout`; `by` cutout/mask, `cause` missing_picture/missing_offer or the picture's stated `cutout_absent` word such as `alignment_mismatch`); an existing mask or cut-out too small for the box states `clip.mask_too_small {holds_px, need_px, clip}`. Generated paper art is ground furniture with no photographic clip or filter. `clip_of` lives in `flow/draw.py`; `filter_of` lives in `flow/filter_offer.py`.

A picture that did not arrive is the reader's own state: never a lit empty box. Shapes, filters and marks are data; a new move is a new row/field in the contract, not a bespoke component.
