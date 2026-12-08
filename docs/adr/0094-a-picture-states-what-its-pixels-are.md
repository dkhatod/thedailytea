# ADR-0094: A picture states what its pixels are, and a crop keeps its subject

- **Status:** accepted (owner, 16 November 2026)
- **Date:** 2026-11-16
- **Deciders:** the owner (accepted); drafted by DK0402
- **Related:** ADR-0088 (the curated engine's contracts), ADR-0091 (a fetched page's story),
  `backend/app/curated/facts/pictures.py`, `backend/app/core/picture_quality.py`,
  `backend/app/services/picture_sizes.py`

## Context

The composer chooses pictures from three facts and a hope: a URL, a size where the source
happened to state one, and a shape derived from that size. 21 of the 35 items on the
full-story day of 2026-11-16 state no size at all, so their pictures cannot be ranked, and a
page that wants a dominant photograph has nothing to choose on. Ingest already reads the
first 64 kB of an unsized picture to record its size from the header
(`services/picture_sizes.py`); it never decodes a pixel.

Two consequences followed. A printed page carried a comment form's 40x40 frame as a
photograph, and a spread cannot tell a sharp 1600 px plate from a soft 900 px one.

## Decision

We will measure each picture once, at ingest, where the bytes are, and state the result as
facts on the picture; the facts builder reads them and never decodes anything.

- `core/picture_quality.measure(body)` decodes a file once (Pillow, already a dependency) and
  states: true `(width, height)`; **sharpness** (variance of the Laplacian on a grey copy at
  256 px, normalised by `SHARPNESS_REF`); **contrast** (grey standard deviation over
  `CONTRAST_FULL_AT`); the **dominant colour** as `#rrggbb`; and a **focus point** (`x`, `y`
  in 0..1), the centroid of edge energy, measured inside a 2 px rim the kernel cannot reach.
- The measurement is bounded and polite: `QualityBudget` spends at most
  `MAX_QUALITY_PER_RUN` whole-file decodes a run, one per unique address, none above
  `MAX_DECODE_BYTES`. It never overwrites a size a source stated; it fills what is missing.
- `Picture` gains `sharpness`, `contrast`, `focus_x`, `focus_y` (0..1, each stated only when
  measured). A shape change to the curated contract, hence this ADR.
- `facts.pictures.can_dominate(picture)` is the one predicate a spread calls to choose a
  picture that holds half a page: at least 900 px wide, landscape or square, contrast at or
  above 0.15 and sharpness at or above 0.35 **when stated**. A picture that states neither is
  not refused for it: nothing guesses a measurement.
- `facts.pictures.safe_crop(picture, aspect)` returns the crop box of a target shape that
  keeps the focus point, slid inside the frame. A picture that states no focus is cropped
  about its centre.

## Consequences

### Positive

- Every picture a page can draw states a real size, a sharpness and a shape, so a spread can
  choose a dominant photograph from facts instead of a guess.
- A crop has a stated rule that keeps the subject, checked by eye on five real photographs
  (`evidence/dk0402/crops/`).
- The facts builder stays pure and offline: it reads blocks, never bytes.

### Negative

- Ingest downloads whole files where it used to spend one 64 kB range request: up to 24
  decodes a run, bounded at 3 MB each, and only for pictures that are not already measured.
- Two more numbers on a stored payload, and a re-run is needed before old items state them.

### Neutral

- `SHARPNESS_REF = 600` is a calibration, not a law: it was set on five corpus photographs and
  the degradation ladder (blur, downscale, JPEG crush) that must fall monotonically.

## Alternatives considered

- **Measure in the facts builder:** rejected. The builder is pure and offline; a fetch and a
  decode per picture per build is a network call inside a computation.
- **Rank on stated size alone:** the state before this ADR; it cannot tell a flat file from a
  photograph, and it leaves 21 of 35 items on one day unranked.
- **A third-party smartcrop library:** rejected; Pillow is already here, and the centroid rule
  is twenty lines that a test can pin.

## Amendment 01 (2026-11-16, accepted by the owner): two more facts on a picture and one on an item

The mixed mockup needed four facts a sub-editor would otherwise supply by hand. Three are
shape changes, recorded here rather than in a second ADR:

- **`Picture.missing`** (bool, default false) — ingest states that it went to the picture's
  address and could not read a picture there (`services/picture_sizes.record_quality`). The
  page prints **no box** for such a picture: a frame that will never fill is worse than the
  space a photograph would have taken. Flow reads this field; it is stated in facts, not
  guessed in layout.
- **`ItemFacts.source_name`** (str | None) — the outlet's own name as the feed or channel
  states it. A plugin states it in `payload["source_name"]` (`plugins/feedparse` reads the
  RSS/Atom feed title); facts falls back to the stored source name the owner gave. No site
  is named in code: the field is a fact the plugin carries.
- **the title's trailing outlet segment** now matches a *display name*, not a spelling:
  `facts.titles.same_display_name` compares letters and digits, so a stored label
  ("YouTube BBCNews") and a masthead ("BBC News") agree. This is a rule inside the curated
  engine, so it is named here; it changes no contract field.

The deck rule also changed inside `facts.body`: a deck now prints even when the body opens
with it, and `dedeck` starts the excerpt after it, so the same sentence is not printed twice.
No contract field changed for that one.

## Amendment 02 (2026-11-16, accepted by the owner): a title's own full stop, and a programme's name

- **`TitleEditKind` gains `"stop"`** — a headline keeps no sentence full stop ("… return to
  Earth." → "… return to Earth"); "?", "!" and "…" stay, and so does a stop that belongs to
  an abbreviation ("U.S.", "Inc.", "… a.m."). The removal is recorded like every other title
  edit, so the enum change is the shape change this ADR carries.
- **A trailing " | <programme>" of the same organisation is the outlet.** A channel states one
  display name ("BBC News") and prints a programme's beside it ("… | BBC Radical"). The rule
  matches the segment's first word against the organisation words of the item's source *and of
  the paper's other sources on the same platform* (`build_facts(version, siblings=…)`), which
  the compose service fills from its source list. No site is named in code; a programme of
  another organisation ("The Gray Area") keeps its name.

## Amendment 05 (2026-12-01, proposed by the picture lane, set 10): a local detector states the lettering

`PictureCapacity.baked_text` was measured by a hand stroke rule (rows whose edge response stood
above the frame's median). It was precise and blind: on a 28-picture labelled set it found 12 of the
27 boxes that matter, and it missed the named case the poster study opened with, the title drawn on
busy key art.

- **The measure is a model.** PP-OCR's DB text detector (mobile `ch_PP-OCRv4` detection weights,
  4 745 517 B, Apache-2.0) runs through onnxruntime on the CPU at 736 px long side: 16 ms a picture,
  66 ms to load, ~180 MB of working memory. Detection only — no recognition model ships, because a
  box is a place a crop must clear and never a claim about the words. It is committed beside
  `u2netp.onnx` and `realesr-general-x4v3.onnx` for the same reason: a decode stays offline.
- **The DB post-process is re-implemented in numpy**, because this tree holds no cv2, no scipy and
  no pyclipper: run-based union-find components and a box unclip by area/perimeter.
- **The fact does not change.** `baked_text` is the same tuple of boxes, the same cap of 8, the same
  "empty means no lettering measured". Consumers read better boxes and nothing else.
- **Measured** on the labelled set: 27 of 27 boxes that matter found uncapped, 24 of 27 under the
  contract's 8-box cap (all three misses on one departures board, whose rows are a texture rather
  than a title), and no false box among the mattering detections. The hand measure's numbers sit
  beside them in `docs/picture-facts.md` §7.
- **Known limitation:** a large soft shape on a perfectly flat gradient can be read as a region of
  strokes. Measured on one synthetic plate; no photograph in the labelled set did it.
