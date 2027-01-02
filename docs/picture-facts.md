# Picture facts

The picture record, local vision models, and the reasons a picture does not print. Code paths are relative to `backend/app/`.

## Vision models at a glance

All vision passes run locally on CPU via `onnxruntime` and Pillow (no cloud vision API, GPU, or runtime LLM). Model files, licenses, SHA-256 pins, and fetch commands live in [core/models/README.md](../backend/app/core/models/README.md).

| Pass | Module | Model | Purpose | Failure fallback |
|---|---|---|---|---|
| Subject saliency | `core/subject_mask.py` | `u2netp.onnx` (4.6 MB) | Subject mask, box, coverage (`MAX_SUBJECTS_PER_RUN = 8`) | Maskless frame |
| Text detection | `core/text_detect.py` | `ppocr-v4-det.onnx` (4.7 MB) | `baked_text` boxes only (no OCR recognition) | Crop without text-box fact |
| 4× upscale | `core/upscale.py` | `realesr-general-x4v3.onnx` (4.9 MB) | `enlarge-v3` derived plate (`MAX_ENLARGED_PER_RUN = 2`) | Original resolution |
| Subject matting | `core/matte.py` · `core/matte_process.py` | `birefnet-portrait`, `isnet-general-use`, `isnet-anime` (1.4 GB out-of-tree) | Cut-out plate in isolated child process | Uncut picture (`cutout_absent`) |

## Lead and in-body pictures

- **Lead picture:** `facts.pictures.lead_picture(payload)` returns one `Picture` record; every reader calls `of(picture)`:
  - `of(picture).capacity`: pixels, content frame, shape, focus, quiet map, subjects, burned-in caption band.
  - `of(picture).affordance`: first refusal, whether the picture was measured, and why it states no numbers.
  - A `Picture` carries its identity fields and one `facts: PictureFacts` record; a measurement is never a top-level key on `Picture`.
  - `picture.kind` (`photograph`, `video still`, `key art`, ...), `picture.caption` (credit stripped), `picture.credit`, and `picture.credit_label`. All three text fields are `None` when the source states none; `alt` never supplies them.
- **Body pictures:** The plugin SDK preserves `<figcaption>` as `figcaption` (`backend/thedailytea_sdk/blocks.py`). `facts.body_pictures.essay_pictures(blocks, lead)` returns `BodyPicture` records (`picture`, `caption`, `credit`, `position`, `dedupe_key`, `unmeasured_reason`).
- **Deduplication:** One photograph states one record — a lead copy or repeat at another size or host width form (`?w=640`, `,w_1456,`, `-640x427`) shares `photo_key` and creates no second record.
- **`unmeasured_reason` values:** `refused` (cost), `skipped` (already read), or `absent` (no file).

## Why a body picture does not print

A refused or repeated picture is omitted from the body's blocks and recorded once in `Body.edits` / `Draft.body_edits` with a closed `BodyEditKind`:

- `beacon`
- `duplicate_picture`
- `author_image`
- `source_chrome`
- `author_divider`

A picture whose facts state no pixels stays in the record with its `unmeasured_reason`: it earns no rung and no page fills a box with it.

## Sizes and the ladder

- Floors are style data (`PictureFloors`). Pages read **content pixels** (`contracts.picture_facts.content_size`), never raw file edges.
- `facts.body_pictures.rung_of(picture, floors)` returns the highest earned rung (`full_bleed`, `half_page`, `column_figure`, `small_mark`) or `None`.
- The photo-essay earning rule belongs to the shape (≥3 `column_figure` pictures and ≥1 `half_page`; [art-direction](art-direction.md)).

## Consumers

- Read only the fields above and `of(picture)`; every refusal uses a `Reason` with a closed code.
- `facts.picture_crop.crop_of(picture, aspect)` returns the crop `box` (frame shares), `reason` (`crop.subject`, `crop.subject_untrusted`, `crop.fit_whole` with `kept`, `words_kept`, `why`), and `fit` (`cover` crops; `whole` letterboxes the full frame). `safe_crop(picture, aspect)` returns the box alone.
- `subject_trust(picture)` checks whether a crop may follow the subject using `contracts/picture_crop_rules.py::PictureCropRules`:
  - Rejects `kind`, `no_subject`, `speck` (subject box < 4 % of frame), or `words` (mattering lettering ≥ 10 % of frame; mattering lettering = box ≥ 2 %).
  - An untrusted subject states no `plate.subject_absent`.
- **Hard rules:** Never crop through a subject; never generate pixels on journalism.

## More picture facts

- `of(picture).capacity.baked_text`: detected lettering boxes from PP-OCRv4 (`core/models/`). Boxes only, never OCR text.
- `quiet_region`: luma and worst-case WCAG contrast ratios.
- `BodyPicture.credit_label`: closed set of source-stated medium words (e.g., `"photo"`, `"photograph"`), never pixel inference.
- `ItemFacts.native_title` and `ItemFacts.studio`: from source payloads (e.g., AniList main studio, never a byline creator).
- `picture_kind`: source-sent body image block carries `PictureKind` into `Picture.kind` via `facts.body.cleaned`, so source-made art (such as title treatments) is not mistaken for a photograph.
- **Cut-out delivery:** Item-scoped and server-verified. `cutout_absent` uses the closed vocabulary:
  `small_size` | `over_budget` | `model_absent` | `no_subject` | `not_eligible` | `provenance_inconsistent` | `inference_failed` | `asset_missing` | `alignment_mismatch`.
  A model or child failure records `inference_failed`, never `no_subject`.
- **Supplied cut-outs (`origin="supplied"`):** Same `PictureCutout` offer with pack `asset` (path, pinned SHA-256, license), source `content_hash` in `source_digest`, and `alignment="same_frame"`. Hold is measured from the supplied alpha by `core/matte_image`; a broken pin refuses with `asset_missing`, `alignment_mismatch`, `provenance_inconsistent`, or `no_subject`. Never spends a model budget row.
- **Enlargement (`enlarge-v3`):** `PictureFacts.enlargement` records transform, model, source/artifact digests, pixel sizes, and post-crop sharpness. The plan's `picture_scale` carries the same identity with reason `art.picture.enlarged {from, to, model, sharpness}`.

## Source photographs and generated paper art

`contracts/picture_provenance.py::picture_class` separates:

1. **Source photographs** (`http`/`https` address).
2. **Trusted generated paper art** (exact `data:image/svg+xml;charset=utf-8,` prefix) — ground furniture only (`role="ground"`, no owner/item IDs, non-empty `alt`, no photographic clip/filter; arbitrary `data:` URLs are refused).

`picture_item_id` binds each source picture to the item, entry, or series band whose facts prove its exact URL (`proves_source`, `source_picture_of`). `flow/picture_binding.py::require_proven_pictures` runs in `flow/plan_assemble.py::page_plan` and refuses:

- `picture.source.owner_missing`
- `picture.source.unproven`
- `picture.source.credit_mismatch`
- `picture.source.digest_mismatch`

A picture's `picture_digest` holds the measured `PictureFacts.content_hash` **only** when the drawn address matches the measured address. A style row's `picture_placeholder` policy is data: `"omit"` (default, drop and reflow) or `"plate"` (render a labelled placeholder with `data-placeholder`).

## Clips and the reel tally

- Missing picture or offer: `clip.unavailable {by, cause, need_px}` (`cause` = `missing_picture`, `missing_offer`, or the `cutout_absent` code).
- Cut-out/mask too small for slot width: `clip.mask_too_small {holds_px, need_px, clip}`.
- Reel tally (`scripts/edition_reel/pictures.mjs`, `scripts/tests/test_picture_tally.py`) tracks sources, masks, and generated art separately (required, printed, broken).
- Reader preloads stated masks; on load failure it drops mask CSS so the uncut picture prints and sets `data-mask-missing` (`mask` or `cutout`; see [reader](reader.md)).

## Serving measured pictures

- **Derived store root:** Anchored to the application data root, never the process cwd: `DERIVED_PICTURE_DIR` when exported in the process environment, else `TDT_DATA_DIR` (or `XDG_DATA_HOME/dailytea`) plus `derived-pictures`; `services/derived_root.py` reads both process env vars directly.
- **Recipe replay:** Recipe identity freezes every picture fact digest in `materials.picture_facts`; replay fills only store records matching those frozen content digests, ignoring later measurements and failing closed (`picture_facts_differs`) when a frozen fact is missing.
- **Origin byte store (`PictureBytesStore`):** `_remember_facts` keeps original bytes in `DERIVED_PICTURE_DIR/picture-bytes` (keyed by address SHA-256 + sidecar, capped by `PICTURE_BYTES_MAX_BYTES`, default 512 MB, oldest-first eviction). `served` verifies and resizes stored bytes off the event loop before contacting the origin host.
- **Content-identity cache:** Resized cache keys include `(address, width, content digest)`. A host's URL, query token, or ETag is **never** a content identity (e.g., hosts serving `Vary: Accept` may return JPEG or WebP for the same URL).
- **Bound digest check:** Frozen plans bind `picture_digest`; passing `?digest=...` refuses changed source bytes with `404` instead of silently substituting a new image.
- **Cache headers:** Picture route returns `Cache-Control: private, no-cache` + strong `ETag` (`304` on match); SvelteKit proxy forwards unchanged. Digest-addressed cut-outs use `private, max-age=31536000, immutable`.
- **Derived plates (`enlarge-v3`):** Keyed by `(source content digest, transform)` with JSON sidecar. Served **only** when the request specifies both `transform` and `artifact` matching the sidecar and measured source digest; stale or mismatched plates return `404`.

## Edition-bound pictures

New editions store one recompressed WebP rendition per printed picture in `edition_pictures` (exact-original archival remains deferred):

- **At publication:** Reads already-held source bytes (or verified `enlarge-v3` plate), resizes to `pictures.width_for(box_w, 2)` snapped to `WIDTHS` (never enlarged past source), and stores WebP under `(edition_id, digest)` with `transform="rendition-v1"`. No network request runs at publish or read.
- **Missing bytes:** Records `picture_rendition.state="missing"` with reason `art.rendition.missing {cause}`.
- **Serving:** `GET /v1/editions/{id}/pictures/{digest}` is owner-scoped, verifies stored digest, returns strong `ETag` + immutable private cache + `304`, and maps foreign/missing/corrupt pictures to `404` without refetching.
- **Portable bundles & replay:** Manifest lists stored renditions as optional non-reference assets; bundles carry verified bytes under `assets/pictures/`. Published recipes freeze digest-only `rendition_bindings` per `address_sha256`, failing closed with `rendition_missing` if a stored plan carries a bound picture without a binding.

## Cut-outs and the matte

- **Isolated worker process:** `matte_of` spawns `python -m app.core.matte_worker` (`core/matte_process.py`, `core/matte_worker.py`). `birefnet-portrait`'s **13.6 GB RSS** is reclaimed on child exit; a hung child or one exceeding `row.peak_mb + 3072 MB` headroom is killed by process group and reaped.
- **Authorized supplied alpha (`origin="supplied"`):** Bypasses the model entirely. `core/supplied_alpha.py` reads a same-frame RGBA PNG/WebP alpha channel or an 8-bit grayscale mask: mode `L`/`1`, an indexed mode `P` image with a grayscale palette and no transparency, an alpha-bearing mode such as `LA`/`RGBA`, or a mode `P` image whose palette carries transparency. A colored palette with no transparency is refused as unreadable, as is a 16-bit grayscale mask. It verifies the source picture's own frame, builds the canonical lossless WebP plate from the source's pixels and the supplied alpha, and measures `ramp_px`/`holds_px` with the matte's arithmetic. A crisp binary mask measures `ramp_px=0.0`; the hold calculation uses a 1 px minimum edge, so a crisp mask holds its full plate width while `ramp_px` states the measured crossing. `services/supplied_cutout.py` verifies the pack asset's SHA-256, non-empty license and declared source digest against the picture's `content_hash`, refuses missing/misaligned/mismatched assets, refuses conflicting duplicate claims for the same asset and source with `provenance_inconsistent` instead of taking manifest order, and writes the plate into the same digest-addressed store served by `/cutouts/<digest>.webp`.
