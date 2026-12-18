# ADR-0088 amendment 33 — the edition's own Mincho, and the house's furniture hand

**Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: drafted for a human to merge with the code (gated path `backend/app/curated/`).
**Amends:** ADR-0088 (§8 type, §1 the house hand), amendment 31 (the faces and the mood).
**Base:** `3b96bbec` (`lane/integration`), branch `lane/foundations`.

## Context

Amendment 31 made every typeface a style row and gave the Watching movement a Mincho cut to
kana. The poster study (`evidence/foundations/EXIT-F1.md`, `study/native-100.png`) measured the
consequence: a kanji title is drawn by two hands — 君 and 名 by the platform's face, の and は by
Shippori — and the seam is visible at 100 %. A 2.6 MB working set or a 16-chunk
`unicode-range` split both answer it and both refuse the phone: a title may not cost a page a
megabyte.

The art judge (amendment 32) also reported, on the real 1 December paper,
`ghost.hand_changed observed=fraunces-600-opsz44 expected=newsreader-400-opsz16`: the style
said the house's furniture face was Newsreader, and every page printed Fraunces. The style row
and the pages disagreed; the judgment was never about the pages.

## Decision

### 1. The edition brings its own Mincho, cut to its own titles (D14)

At compose time the movement's Mincho is cut to exactly the glyphs of that edition's native
titles, on top of the kana the shipped cut already draws (`typeset/native_face.py`). A face row
may state `source`: the file the shipped cut was struck from, committed under
`backend/app/curated/typeset/sources/` (3,164,376 B, OFL-1.1, licence beside it). The edition's
face adds glyphs; it replaces nothing.

- One title (君の名は。) is 1,060 B; an edition of fifteen Japanese titles (48 new glyphs) is
  11,640 B — inside the 10–30 KB the decision named.
- The same glyph set yields the same bytes: the compile timestamp is off and the hash is the
  glyph set's, so the face is content-addressed.
- A glyph the source cannot draw is refused (`faces/native.glyph_missing`, with the glyph and
  its code point). A title is never silently set in two hands.

### 2. The plan carries the face, not a URL to it

`PagePlan.native_face` states `{hash, family, base, glyphs, bytes, woff2_b64}`; the reader
declares `curated-native-<hash>` once per glyph set and stacks it in front of the movement's
own native cut (`frontend/src/lib/curated/native-face.ts`, `Page.svelte`).

Why the bytes and not a route: a plan already carries every resolved value the reader draws,
the browser talks only to SvelteKit, and a font is part of what the page draws. A route would
need a store the backend keeps across restarts, a Docker volume the frontend and backend
share, and a second request per plan — for 1–12 KB a plan read already pays for. The plan is
~1.1 MB per frame, so the face is 1 % of it. If a later lane needs many faces per edition, the
route is the alternative; it is not needed for one.

### 3. The house's furniture is the display serif at a small size

`faces.roles.house.furniture` is `fraunces-600-opsz44`, which is what every page already
prints: the folio (11 px, caps, 0.88 tracking), the running head's section label (20 px), the
group label and the picture label. Measured on the real 1 December day at 100 %
(`evidence/foundations/study/folio-band-200.png`, `folio-hands-200.png`): at eleven pixels the
display serif keeps a firm stroke and reads as the paper's own mark; Newsreader 400 thins to
grey at the same size, and Newsreader 600 is quieter but splits the paper's identity between
two faces for the same mark. The text face still sets the body and the caption.

The ghost test's model — one furniture cut per paper — is right; the row now states the cut the
pages print, so `ghost.hand_changed` is silent on the real day for that reason.

### 4. The face generator is a build step

`FACES_WRITE=1 make faces-check` makes the cuts and their tables (`scripts/instance_curated_fonts.py`) and writes
the reader's sheet (`scripts/export_faces.py`). `make faces-check` proves the committed files
are the ones the style's rows state, offline (`bytes` and `sha256` per row), and `verify-fast`
runs it. `fonttools` (4.68.0, MIT, 3,067 KiB) and `brotli` (1.2.1, MIT, 841 KiB) are product
dependencies now, because the native face is cut at compose time.

## Consequences

- A Japanese title prints in one hand on A4 and the phone, for one to twelve kilobytes.
- The kana coverage has one authority (`typeset/glyph_coverage.py`); the generator reads it.
- The judge's ghost fixtures name Fraunces as "another hand" and must name a cut the house does
  not print (e.g. `newsreader-600-opsz16`); the data change makes those fixtures illegal.
- Still open: no shape prints the native title yet (the poster rung is Layer 3), so the face's
  bytes reach the reader but no page asks for its glyphs. G11 (a type role naming a face role),
  G12 (a typed movement scope on the plan) and the compose-time call site in `flow/` remain.

## Undo

Revert this branch's commits. The source file, the module and the plan field go together; the
`faces.json` furniture row may be reverted alone, and the ghost finding returns.
