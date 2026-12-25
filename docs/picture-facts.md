# Picture facts

The picture record and the reasons a picture does not print. Code paths are relative to `backend/app/`.

## Lead and in-body pictures

A story states one lead picture: `facts.pictures.lead_picture(payload)`. Every measurement lives in one record and every reader calls `of(picture)`:

- `of(picture).capacity`: pixels, content frame, shape, focus, quiet map, subjects, burned-in caption band.
- `of(picture).affordance`: the first refusal, whether the picture was measured, and why it states no numbers.
- `picture.kind`: `photograph`, `video still`, `key art`, ...; `picture.caption` is caption text with credit removed; `picture.credit` and `picture.credit_label` state the source's credit words; all three are `None` when the page states none, and an `alt` never supplies them.

The plugin SDK keeps a figure's `<figcaption>` as the picture's `figcaption` (`app/plugins/blocks.py`). A body picture is the same `Picture` record plus the words a figure prints: `facts.body_pictures.essay_pictures(blocks, lead)` returns `BodyPicture` records (`picture`, `caption`, `credit`, `position`, `dedupe_key`, `unmeasured_reason`). One photograph states one record: a lead copy or repeat at another size has the same `photo_key` and states no second record. `unmeasured_reason` is `refused` (cost), `skipped` (already read) or `absent` (no file).

## Why a body picture does not print

A refused or repeated picture is not in the body's blocks; the body states it once in `Body.edits` / `Draft.body_edits` with a closed `BodyEditKind`: `beacon`, `duplicate_picture`, `author_image`, `source_chrome`, `author_divider`. A picture whose facts state no pixels stays in the record with its `unmeasured_reason`: it earns no rung and no page fills a box with it.

## Sizes and the ladder

Floors are style data (`PictureFloors`). A page reads the rung with content pixels (`contracts.picture_facts.content_size`), never file edges; `facts.body_pictures.rung_of(picture, floors)` answers the highest earned rung (`full_bleed`, `half_page`, `column_figure`, `small_mark`) or `None`. The photo-essay earning rule belongs to the shape (at least three `column_figure` pictures and one `half_page`; [art-direction](art-direction.md)); the record supplies facts.

## Consumers

- Read only the fields above and `of(picture)`; state no new reason language: every reason is a `Reason` with a closed code.
- `facts.picture_crop.crop_of(picture, aspect)` is the box a plate draws and the fact that chose it; `safe_crop(picture, aspect)` is the box alone. It returns `box` in frame shares, `reason` (`crop.subject`, `crop.subject_untrusted`, `crop.fit_whole` with params `kept`, `words_kept`, `why`) and `fit` (`cover` crops; `whole` letterboxes and is the one outcome where the box is the whole frame).
- `subject_trust(picture)` states whether a crop may follow the subject: `kind`, `no_subject`, `speck` (subject box under 4 % of frame), or `words` (mattering lettering covers 10 % or more). Thresholds are one row, `contracts/picture_crop_rules.py::PictureCropRules`; callers may pass their own row. Mattering lettering is a box of 2 % of the frame or more. An untrusted subject states no `plate.subject_absent`.
- Never crop through a subject; never generate pixels on journalism. A consumer that prints the lead calls `lead_picture(payload)`.

## More picture facts

`of(picture).capacity.baked_text` states detected lettering boxes (PP-OCRv4 detector in `core/models/`; boxes, not OCR text); `quiet_region` states luma and worst-case WCAG contrast ratios; `BodyPicture.credit_label` is a closed set of source-stated medium words (a stated photograph uses `credit_label in ("photo", "photograph")`, not pixel inference); `ItemFacts.native_title` and `ItemFacts.studio` come from source payloads (AniList main studio, never a byline creator). Cut-out delivery is item-scoped and server-verified. `cutout_absent` is the closed vocabulary `small_size | over_budget | model_absent | no_subject | not_eligible | provenance_inconsistent | inference_failed`; a stored measurement keeps its record and capacity when any word is stated, and a model or child failure is `inference_failed`, never `no_subject`.

`PictureFacts.enlargement` states the plate's transform (`enlarge-v3`), model, source and artifact digests, pixel sizes and post-crop sharpness when an upscale wrote one. The decoded path keeps it beside `capacity.px_w`/`px_h`, `px_source="enlarged"`, `enlarged_from` and post-crop sharpness; a plan's `picture_scale` carries the same identity and the structured reason `art.picture.enlarged {from, to, model, sharpness}`.

## Source photographs and generated paper art

`contracts/picture_provenance.py::picture_class` separates a source photograph (`http/https` address), trusted generated paper art (exactly `data:image/svg+xml;charset=utf-8,`) and other primitives. Generated paper art is ground furniture: `generated_art_problem` enforces role `ground`, no `item_id`/`picture_item_id`/`open_item_id`, non-empty `alt`, and no photographic clip or filter; `contracts/page_plan.py::Primitive` validates it, and arbitrary `data:` addresses are refused. `proves_source`/`owner_pictures` prove a source picture's exact address against its owner facts; they are reviewed helpers not yet wired into a composer check.

## Clips and the reel tally

A requested clip with no picture or offer states `clip.unavailable {by, cause, need_px}`; a mask or cut-out that exists but cannot hold the requested width states `clip.mask_too_small {holds_px, need_px, clip}`. The reel tally (`scripts/edition_reel/pictures.mjs`, `scripts/tests/test_picture_tally.py`) reports sources, masks and generated art separately (required, printed, broken) and counts stated masks as required; generated art is outside the remote-photo total. A failed CSS mask or cut-out preload emits the reader's `data-mask-missing` diagnostic and draws the picture uncut (see [reader](reader.md)).

## Serving measured pictures

A measured picture serves its first view with the origin down: `_remember_facts` keeps the original bytes it already read in the disposable `DERIVED_PICTURE_DIR/picture-bytes` store (`PictureBytesStore`, keyed by address sha256 with a sha256 sidecar, capped by `PICTURE_BYTES_MAX_BYTES`, default 512 MB, oldest-first eviction). `served` reads, verifies and resizes stored bytes off the event loop before it asks the source host, and stores bytes it fetches on a cold miss; the item scope check still runs first, and a measurement disk failure only costs a refetch. The digest proves the on-disk file, not upstream freshness.

The resized-picture cache is keyed by address, width and the known content digest from the stored origin sidecar or measured facts, so changed bytes at the same URL produce a new rendition instead of reusing the old file. The picture route answers unversioned URLs with `Cache-Control: private, no-cache` and a strong `ETag`, and returns 304 on a matching `If-None-Match` after the item scope passes. The SvelteKit picture proxy forwards the backend cache header, ETag, conditional request and 304 unchanged; digest-addressed cut-outs stay `private, max-age=31536000, immutable`.

Derived plates (currently only `enlarge-v3`) live in the disposable derived store keyed by `(source content digest, transform)` with a JSON sidecar naming the transform, source digest, artifact digest and measured fact; a corrupt or mismatched body or sidecar is a cold miss. The picture route serves a derived plate only when the request names both `transform` and `artifact` (the plan's `picture_scale.enlarged_transform` and `artifact_digest`), the plate's artifact digest matches, and its source digest matches this address's measured content digest. A request that names no plate gets the original bytes even when a plate is stored; a changed source at the same URL can never serve the old plate, and a requested stale plate is refused (404) rather than silently substituted.

## Edition-bound pictures

A picture printed in a new edition keeps one readable recompressed rendition with the edition (`edition_pictures`, owner custody decision 2026-12-24): not a pixel-perfect original, and exact-original archival remains deferred. Publication reads the bytes already held for the measured source (or the named `enlarge-v3` plate, verified by its artifact digest), recompresses them through the existing Pillow WebP owner at the width the reader asks for (`pictures.width_for(box_w, 2)` snapped to `WIDTHS`; never enlarged past the source), and stores the WebP under `(edition_id, digest)` with `source_digest`, `input_digest`, `transform="rendition-v1"`, optional `source_transform`, the source locator, the stated credit, stored pixels and the byte digest. No network request runs at publication or read for this path; a source without held bytes stays on its prior route, while a measured picture whose bytes are missing, undecodable, oversized or whose named plate is unavailable states `picture_rendition.state="missing"` with reason `art.rendition.missing {cause}`.

The plan primitive states `picture_rendition` (`state`, `digest`, `source_digest`, `transform`, `media_type`, `stored_px`) and reason `art.rendition.stored`; the reader wire keeps that field when it states `stored` or `missing` (a plan stored before edition custody, or an unmeasured plan with no state, projects without it so its frozen wire bytes and verification stay unchanged), and the reader draws `/api/editions/<edition>/pictures/<digest>`. The route `GET /v1/editions/{id}/pictures/{digest}` is owner-scoped by the edition, verifies the stored digest before serving, replies with a strong ETag, immutable private cache and 304, and turns a foreign, missing or corrupt picture into the same 404 without refetching the source. A missing state or failed stored load (an `<img>` or a ground CSS background) draws the stated missing plate and credit (`data-missing`, `data-stored-missing`) with no source request. The manifest describes stored renditions as optional non-reference picture assets with digest, size, media type and state/credit/source-digest annotations; the portable bundle carries those verified bytes under `assets/pictures/` and its reading copy publishes them, and the offline verifier requires every reading-copy picture reference to be a declared local picture entry present in the zip. Measured storage sizes and any later pinned-byte CAS remain owner-gated.

## Cut-outs and the matte

The matte runs in a child process: `matte_of` spawns `python -m app.core.matte_worker` (`core/matte_process.py`, `core/matte_worker.py`); the forward's 13.6 GB leaves with the child, a hung child or one over the row's stated peak plus 3 072 MB headroom is killed by process group and reaped (no orphan), and the parent's RSS never holds the model.
