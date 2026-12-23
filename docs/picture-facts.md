# Picture facts

**TL;DR:** the in-body picture record, its fields, and the reasons a picture does not print.

| | |
|---|---|
| **Status** | Interface. In-body pictures are stated as facts a page shape reads. |
| **Audience** | Contributors who build a page shape that prints pictures. |
| **Source of truth for** | The in-body picture record (`BodyPicture`), its fields, and the reasons a body picture does not print. |

The lead picture record is `Picture` with its `PictureFacts` (ADR-0088 amendment 22). This file
adds one record beside it. It does not change the lead.

## 1. The lead picture

A story states one lead picture. `facts.pictures.lead_picture(payload)` returns it. Every
measurement lives in one record, and every reader calls `of(picture)`:

- `of(picture).capacity` holds the pixels, the content's own frame, the shape, the focus, the
  quiet map, the subjects and the burned-in caption band.
- `of(picture).affordance` holds the first refusal, whether the picture was measured, and the
  reason it states no numbers.
- `picture.kind` names what the picture is (`photograph`, `video still`, `key art`, ...).
- `picture.caption` is the words the page prints beside the picture, its credit removed.
  `picture.credit` is the credit those words state, and `picture.credit_label` is the word the
  page put before it (`Photo`, `Credit`, the copyright mark). All three are `None` when the
  page states none, and an `alt` never supplies any of them: an alt describes the picture, it
  never credits its maker.

The lead's words come from the figure under the headline. The plugin SDK keeps a figure's
`<figcaption>` as the picture's `figcaption` (`app/plugins/blocks.py`), the card carries it
(`app.plugins.feedparse._image_card`), and `lead_picture` splits it with the same label table
an in-body picture uses (`facts.body_pictures.split_credit`). A stored picture converted
before the harvest states no caption: the field is additive.

A body picture is the same `Picture` record. This file adds only the words a figure prints
beside its picture.

## 2. The in-body picture

A story body is a list of blocks (`BodyBlock`). A picture block carries `picture` and may carry
the figure's own words. `facts.body_pictures.essay_pictures(blocks, lead)` returns the pictures
of the body, in the read's order, as `BodyPicture` records.

| field | type | what it states |
|---|---|---|
| `picture` | `Picture` | The picture record, unchanged. |
| `caption` | `str \| None` | The `<figcaption>` words with the credit removed, cleaned by `facts.clean.readable`. `None` when the figure states no caption. |
| `credit` | `str \| None` | The credit the caption states, without its label. "Photo: AP" states "AP". `None` when the caption states none. |
| `position` | `int` | The picture block's index in the story body. |
| `dedupe_key` | `str` | `facts.pictures.photo_key(url)`: one photograph's identity, without its size token. Two sizes of one photograph have one key. |
| `unmeasured_reason` | `refused \| skipped \| absent \| None` | Why the picture states no pixels. Read from `of(picture).affordance`. |

One photograph states one record. A copy of the lead, or a copy of a picture already in the
body, is the same photograph at another size, so it states no second record.

`unmeasured_reason` is a reading of the picture's facts, not a second record. `refused` is a cost
decision (the byte ceiling, the run's allowance), `skipped` is an address read already, and
`absent` is the file itself.

## 3. The reasons a body picture does not print

A refused picture and a repeated picture do not print, and they are not in the body's blocks.
The body states that once, in its own edits (`Body.edits`, `Draft.body_edits`): a closed
`BodyEditKind` and the address or the words it removed. No second reason language exists.

| edit | meaning |
|---|---|
| `beacon` | A counter, an icon, an avatar, a logo, or a frame that never loaded. |
| `duplicate_picture` | The story's lead photograph at another size, or a copy already in the body. |
| `author_image` | The writer's own face. |
| `source_chrome` | The page's own picture, not the story's. |
| `author_divider` | The writer's section break, printed as a break, never as a picture. |

A picture whose facts state no pixels stays in the record with its `unmeasured_reason`. It earns
no rung, so no page can fill a box with it. It is not a missing file.

## 4. Sizes and the ladder

The floors are style data (`PictureFloors`). A page reads the rung with the picture's **content
pixels** (`contracts.picture_facts.content_size`), never the file's edges: a letterboxed still is smaller
than its file. `facts.body_pictures.rung_of(picture, floors)` answers the highest rung the picture
earns (`full_bleed`, `half_page`, `column_figure`, `small_mark`), or `None`.

The photo essay's earning rule belongs to the shape, not to this record: at least three pictures
that earn `column_figure`, and at least one that earns `half_page` (`art-direction.md` §8). The
record supplies the facts. The shape states the rule and its reason.

## 5. Where the facts come from

- The figure harvest is in the plugin SDK (`app/plugins/blocks.py`). A `<figure>` keeps its
  first `<img>` and its first `<figcaption>` text. A page may write the caption with no figure
  (theverge.com does): then it belongs to the picture just above it. A `<cite>` beside the caption
  is the same picture's credit. The caption is not a paragraph. A page that writes one `<div>`
  per paragraph ends a block at the block-level element, so a page's controls cannot be welded
  to the writer's sentences.
- The credit split is `facts/body_pictures.py`. One label table names the words a page puts before a
  credit (`Photo`, `Credit`, `Image`, ...).
- The dedupe is `photo_key`: the address without its size token, so a CDN's two copies of one
  frame are one photograph.

## 6. What a consumer may read

- Read only the fields above and `of(picture)`.
- State no new reason language. Every reason is a `Reason` from a closed code.
- The lead fields do not change. A consumer that prints the lead calls `lead_picture(payload)`
  as before.
- Never crop a picture through its subject. Never generate pixels on journalism
  (`art-direction.md` §5 and §8).

## 6a. The crop law (SC1)

`facts.picture_crop.crop_of(picture, aspect)` is the box a plate draws, and the fact that chose it.
`safe_crop(picture, aspect)` is that box alone, for a caller that owns its fit.

| field | what it states |
|---|---|
| `box` | `(x0, y0, x1, y1)` in frame shares: the largest box of the plate's aspect that keeps the subject whole when the subject can be trusted, then the picture's *mattering* lettering, then sits nearest the subject's middle (or, untrusted, the measured focus). |
| `reason` | `{kind: facts, code: crop.subject | crop.subject_untrusted | crop.fit_whole, params}`. `crop.subject` carries `kept` and `words_kept`; `crop.subject_untrusted` carries `why` and `words_kept`; `crop.fit_whole` carries `why`. |
| `fit` | `cover` crops the picture to the box; `whole` fits the picture inside it, letterboxed on the paper. `fit="whole"` is the one outcome where the box is the whole frame. |

`subject_trust(picture)` states whether the crop may follow the subject at all, and the fact that
says not: `kind` (a screenshot or an identity mark's address), `no_subject`, `speck` (the subject's
box is under 4 % of the frame), or `words` (mattering lettering covers 10 % or more: the picture is
its words). The numbers are one row, `contracts/picture_crop_rules.py::PictureCropRules`, measured
on 26 real pictures of the four nights (`harness-local/agent-workflow/evidence/crops/`); a caller
passes its own row to change them. *Mattering* lettering is a box of 2 % of the frame or more: the
detector states a box on 56 % of pictures, and 2 % is the floor that separates words from scene
lettering. A subject the law cannot trust states no `plate.subject_absent`: the crop was never
following it.

## 7. The poster's facts (build 9)

The poster rung (B1) needs four facts beyond the first six. They are additive; an older stored
picture states none of them.

**Baked text.** `of(picture).capacity.baked_text` states the boxes that carry lettering burned into
the pixels: a drawn title, a logo, a caption. The measure is a local text-**detection** model,
PP-OCR's DB detector (mobile `ch_PP-OCRv4`, Apache-2.0, 4 745 517 B,
`backend/app/core/models/ppocr-v4-det.onnx`), run on the CPU at 736 px long side: 16 ms a picture,
66 ms to load, about 180 MB of working memory. Nothing reads the letters. The box is a place a crop
must keep clear; it is never a claim about the words, and an empty tuple means "no lettering
measured", never "none exists".

It replaced a hand stroke measure (edge rows above the frame's median) that was precise and blind to
a title drawn on busy art. **On a 28-picture labelled set** (`evidence/picture-sourcing/label_10.py`,
plates at 100 % in `build-10/plates/`), counting the boxes that matter — 2 % of the picture's area,
or a caption band — the two measures are:

| measure | recall (boxes that matter) | precision | pictures with lettering found |
|---|---|---|---|
| hand stroke (set 9) | 12/27 = **0.44** | 10/13 = 0.77 | 7/9 |
| the detector, as shipped (8-box cap) | 24/27 = **0.89** | 19/19 = **1.00** | 9/9 |
| the detector, uncapped | 27/27 = 1.00 | 19/19 = 1.00 | 9/9 |

The three shipped-measure misses are all one picture: the departures board, whose rows are a texture
rather than a title, under the contract's `baked_text` cap of 8 boxes (the bottom rows are physically
larger, so they are the ones kept). Every other picture's mattering box is found. The set is 16
AniList covers (1 with a burned-in title), 8 YouTube thumbnails and 4 news photographs; a scene's own
lettering — a billboard, a brand on a fuselage, a neon sign — is not truth, and the measure may still
state a box on it (5 of 19 negatives state a small one, none of them 2 % of the frame).

**Known limitation, measured:** a large soft shape on a perfectly flat gradient (a synthetic plate,
not a photograph) can be read as a region of strokes and stated as one box.

**The quiet region's ground.** `of(picture).capacity.quiet_region` now states `luma` and two
worst-case WCAG ratios: `contrast_light` (the house paper's ink on the frame's brightest pixel of
the region) and `contrast_dark` (the house ink on its darkest). A page picks an ink from them; the
house tones are fixed (art direction §1). A region that clears neither 4.5:1 floor is not stated. A
dark, edge-free ground is quiet too: paper ink stands there.

**A stated photograph.** A caption's credit states its own medium. `BodyPicture.credit_label` is that
word as a closed set (`photo`, `photograph`, `image`, `illustration`, `video`, `credit`, `copyright`).
A shape that needs "a photograph" reads `credit_label in ("photo", "photograph")` — a statement the
source made, never an inference from pixels. **A pixel measure of `photograph` does not exist**: four
were measured on a labelled set and all failed to separate a photograph from key art
(`DESIGN.md`, build 9). Until one lands, `picture.kind` stays `None` for an ordinary photograph.

**The native title.** `ItemFacts.native_title` is the work's own title in its own script, from the
payload the source stored (AniList `title.native`). It states nothing when the source states none,
and it costs no read: the adapter already holds the payload.

**The studio.** `ItemFacts.studio` is the maker the source names for the work itself — AniList's
main animation studio (`studios(isMain: true)`), and nothing when AniList names no maker. A poster's
credit block prints it; a page with no studio prints no studio label rather than an empty one. The
same credit travels on a stated row (`Entry.studio`), because a band prints its credits from the row
and not from the item: `flow/form_primitives._meta` and `_native` read rows, so a row that states no
title and no studio makes the page print nothing while the facts hold both.

**The studio is not the creator.** `ItemFacts.creator` stays the most specific name the record holds
— an episode's show, a listing's outlet. AniList states no person maker (0 of 208 stored versions
carry an author or a channel), so no page may print a studio where a byline belongs.

## 8. The cut-out offer (MK1, ADR-0094 amendment 07)

A page can clip a figure only if it knows the edge is clean at the size it prints. The subject facts
say *where* the figure is; `PictureFacts.cutout` says *what can cut it* and *how big that cut holds*:

| field | what it states |
|---|---|
| `url` | `/cutouts/<digest>.webp`: an opaque reference to the stored plate (lossless WebP, in the disposable derived cache), never inlined in a plan. |
| `model` | The matting model that made it: `birefnet-portrait`, `isnet-anime`, `isnet-general-use`. A tools row chooses it by the material's kind; a model change moves the digest, so a picture is re-measured instead of served under a new name. |
| `kind` | `photo` or `anime`: the material the row was chosen for, stated so a page and the colophon can tell drawn art from a photograph without reading the rows. |
| `px_w`, `px_h` | The plate's own pixels, at most the tools row's `plate_max_px` (2400) and never more than the picture. |
| `holds_px` | **Measured** from the shipped plate: `px_w × min(1, hold_tolerance_px / ramp_px)`, where the ramp is the typical outside-to-inside crossing of the alpha. Never above `px_w`. The number a page negotiates with. |

`cutout_absent` states why a picture has no offer, from a closed set: `small_size` (under a row's
`min_px`), `over_budget` (the night's allowance is spent), `model_absent` (this machine has no model
file), `no_subject` (the matte found under `min_coverage` of the frame), `not_eligible` (a measured
title card, or a kind no row cuts). An offer and an absence are never both stated.

**The negotiation.** The layout asks for a clip at a printed size; the material answers with
`holds_px`. A clip wider than the hold is refused with `clip.mask_too_small {holds_px, need_px}` and
the page falls back to the uncut picture and says why. The plate's band has the ground unmixed out of
it, so composited on another ground no fringe of the old one remains.

**The same pass re-states the subject.** `capacity.subject` arrives from the matte's full-resolution
alpha (`source: subject.mask.matte`): the box, the coverage, the separate figures and the 32-column
shape. The crop law reads the record it already read; the measurement behind it is better.

**Where the pass runs (D237).** Where a plan prints. `scripts/measure_printed.py` already measures
the pictures a composed plan draws; the matte runs there, ordered by what the page prints each
picture as (cover, then a feature or the lead story, then the rest), and a printed picture is
re-read until it states an offer or the reason it has none. The ingest-time ranking (`lead_only`, the
minimum pixels, the material kind) is the fallback for a night with no plan yet.

**Cost.** Measured on this machine (CPU, one picture at a time): `isnet-anime` 1.5 s and 2.0 GB;
`isnet-general-use` 1.2 s and 2.2 GB; `birefnet-portrait` 5.7–7.7 s and 10.9–11.7 GB. A plate is
40 KB–1.3 MB of lossless WebP. The models are 1.4 GB and are **not in git**: `scripts/fetch_models.py`
fetches and verifies them by md5, and a machine without one states `model_absent`.

## 9. How a first edition pays for its pictures (2026-12-17)

The worker's picture pass measures a **bounded slice** of the paper's debt (ADR-0127, ADR-0136) in
two shapes, and the difference between them is what a reader waits for:

- **First edition (`cheap_passes`)** — on the reader's path: the decode, the measure (with the text
  detector) and the subject mask. It spends **no matte and no upscaler**: a page prints a cut-out
  only where a poster treatment clips one and an enlargement only where a plate needs it, so both
  are owed by the picture, not by the slice. A picture the cheap slice measured states nothing about
  its cut-out (`cutout` and `cutout_absent` both null), so `DecodePasses(owed_cutouts=True)` still
  owes it the answer.
- **Scheduled ingest (`background_passes`)** — off the reader's path: the full set including the
  matte and the enlargement, slice-bounded (`OWED_PER_INGEST`).

Rules, each one a test (measured on the 16-source dev pool, `records/studies/visuals-10x-2026-12-17.md`):

- **The pass builds its own client at the decode's ceiling.** `work_tick` may be called with
  `http=None` (as `worker_cli` does); `pay_owed_for_paper` then opens `build_client(max_bytes=
  MAX_DECODE_BYTES)` (8 MB, not the fetch layer's 5 MB default) rather than handing `None` to a
  pass that returned before reading a picture. `_whole_from` maps the guarded client's
  `ResponseTooLargeError` to `Decoded(refused=True)` — a cost decision, never a transport retry.
- **The store is written after every pass has spoken.** `measure_body` runs the subject, the
  cut-out and the enlargement, then `_remember_facts`: the address-keyed store is what the page
  reads, and writing it early dropped what the models measured (4 mattes, 28 s, 0 facts).
- **The debt is per address, states lead/body, and is ordered by its age.** `owed_rows` dedupes
  addresses, `Owed.lead` comes from the payload (a body still never spends `lead_only`'s matte),
  and the slice is oldest owed first (`items.created_at` ASC, nulls first).
- **A cheap slice batches with one thread per picture; a matte slice does not.** `measure_owed`
  fetches `PICTURE_BATCH = min(4, cpu//2)` pictures at once and measures each picture in its own
  thread (Pillow and onnxruntime release the GIL; 8 real pictures measured 798–931 ms sequential
  vs 530–547 ms at 3 threads, facts byte-identical). A slice that may spend the matte is one
  picture at a time: `birefnet-portrait` peaks at 13.6 GB resident RSS measured (`ru_maxrss`), and
  `intra_op_num_threads` is 8 (5.55 s → 4.3 s a matte).
- **The page-need join point pays what the plan prints.** On a first edition the cheap slice runs
  before any plan exists. `ComposeService.compose(..., after_plan=page_need_hook(...))` then runs
  once the plan is decided (and not for a retried publication) and pays **exactly the
  printed-and-owed set**: `printed_addresses` reads the composer plan's `picture` dicts and the page
  plans' `picture` primitives, and `pay_page_need` measures their intersection with the debt. No
  recompose: the edition written is the plan already decided, byte-identical to the run without the
  hook (edition items, plan digests and normalized page-plan bytes equal), and the next compose
  reads the facts. A warm (non-first) compose pays nothing here.
- **Admission before the matte.** `admit_peak(row.peak_mb)` checks available memory (+ 1 024 MB)
  against the row's stated budget (`birefnet-portrait` `peak_mb: 12000`); a refusal defers — no
  `cutout`/`cutout_absent` is stated, `{kind: picture, code: memory_headroom, params}` lands on the
  attempt ledger with `retry_after`, no `MatteBudget` admission is spent and the model never runs.
- **The matte runs in a child process.** `matte_of` spawns `python -m app.core.matte_worker`
  (`core/matte_process.py`, `core/matte_worker.py`): the forward's 13.6 GB leaves with the child,
  a hung child or one over the row's stated peak plus 3 072 MB headroom is killed by process group
  and reaped (no orphan), and the parent's RSS never holds the model. The plate arithmetic lives in
  `core/matte_image.py` (pure functions of arrays/bytes).
- **Owed states: pending / failure / success with reason, and a retry clock.** `picture_owed_state`
  is a derived ledger keyed by **address + params** (`facts_params()` or `cutout_params(model)`
  carry the fact-family version — the same gate `MEASURED_KEYS` is). A deferral records its reason
  and `retry_after` without spending an attempt; a failure spends one attempt and a backoff (three
  attempts max); success is terminal. `owed_rows` skips a key inside its clock or out of attempts.
- **The reader sees the debt.** `GET /v1/editions/{id}` carries `owed_pictures`: distinct pictures
  the edition's plan prints that still have no measured facts at the current version.
- **A measured picture serves its first view with the origin down.** `_remember_facts` keeps the
  original bytes it already read in the disposable `DERIVED_PICTURE_DIR/picture-bytes` store
  (`PictureBytesStore`, keyed by address sha256 with a sha256 sidecar, capped by
  `PICTURE_BYTES_MAX_BYTES`, default 512 MB, oldest-first eviction). `served` reads, verifies and
  resizes stored bytes off the event loop before it asks the source host, and stores bytes it
  fetches on a cold miss; the item scope check still runs first, and a measurement disk failure
  only costs a refetch. The digest proves the on-disk file, not upstream freshness: stored bytes
  can outlive an upstream content change until evicted.

To see it: `make pictures-probe` on a scratch pool seeded by
`records/studies/data/visuals-10x-2026-12-17/seed.py`; it refuses the dev `dailytea` database and
prints the worst-first leaderboard, the decoded-vs-placed counts and the plan digests
(`--json` writes the raw result, `--compare BASE.json` the base → tip table). What it cannot see:
the compose's own cost (another lane's), the rendered pixels, and a matte's memory in another
process (the child's `peak_rss_mb` is in the worker's reply, not in the probe's JSON).
