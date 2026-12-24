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

`of(picture).capacity.baked_text` states detected lettering boxes (PP-OCRv4 detector in `core/models/`; boxes, not OCR text); `quiet_region` states luma and worst-case WCAG contrast ratios; `BodyPicture.credit_label` is a closed set of source-stated medium words (a stated photograph uses `credit_label in ("photo", "photograph")`, not pixel inference); `ItemFacts.native_title` and `ItemFacts.studio` come from source payloads (AniList main studio, never a byline creator). Cut-out delivery is item-scoped and server-verified.

## Source photographs and generated paper art

`contracts/picture_provenance.py::picture_class` separates a source photograph (`http/https` address), trusted generated paper art (exactly `data:image/svg+xml;charset=utf-8,`) and other primitives. Generated paper art is ground furniture: `generated_art_problem` enforces role `ground`, no `item_id`/`picture_item_id`/`open_item_id`, non-empty `alt`, and no photographic clip or filter; `contracts/page_plan.py::Primitive` validates it, and arbitrary `data:` addresses are refused.

`picture_item_id` binds a source picture to the item, entry or series band whose facts prove its exact address (`proves_source`, `source_picture_of`); an item or series also owns the entry pictures nested in its facts and the series cover inherited within its own `series_id`. `flow/picture_binding.py::require_proven_pictures` runs in `flow/plan_assemble.py::page_plan` with the run's facts, so a source picture with no owner, an unproven address, an invented credit or a digest different from the measured `PictureFacts.content_hash` is refused (`picture.source.owner_missing`, `picture.source.unproven`, `picture.source.credit_mismatch`, `picture.source.digest_mismatch`). A picture carries the stated `credit` (`None` when the source states none; an alt never supplies one) and the measured `picture_digest`; neither is invented for older or unmeasured pictures. Generated SVG ground stays separate and names no owner, credit or digest.

A style picture row's `picture_placeholder` policy is data: `"omit"` (default) drops an unavailable bound source and lets the layout change; `"plate"` emits a labelled placeholder primitive (`picture_placeholder: true`, `src: null`, the source's own label and credit) that the reader draws as a stated missing plate (`data-placeholder`).

## Clips and the reel tally

A requested clip with no picture or offer states `clip.unavailable {by, cause, need_px}`; a mask or cut-out that exists but cannot hold the requested width states `clip.mask_too_small {holds_px, need_px, clip}`. The reel tally (`scripts/edition_reel/pictures.mjs`, `scripts/tests/test_picture_tally.py`) reports sources, masks and generated art separately (required, printed, broken) and counts stated masks as required; generated art is outside the remote-photo total. The reader preloads a stated mask and, when it fails, drops the mask CSS so the picture prints uncut and emits `data-mask-missing="mask|cutout"` (see [reader](reader.md)).

## Serving measured pictures

A measured picture serves its first view with the origin down: `_remember_facts` keeps the original bytes it already read in the disposable `DERIVED_PICTURE_DIR/picture-bytes` store (`PictureBytesStore`, keyed by address sha256 with a sha256 sidecar, capped by `PICTURE_BYTES_MAX_BYTES`, default 512 MB, oldest-first eviction). `served` reads, verifies and resizes stored bytes off the event loop before it asks the source host, and stores bytes it fetches on a cold miss; the item scope check still runs first, and a measurement disk failure only costs a refetch. The digest proves the on-disk file, not upstream freshness.

The resized-picture cache is keyed by address, width and the known content digest from the stored origin sidecar or measured facts, so changed bytes at the same URL produce a new rendition instead of reusing the old file. The frozen plan binds the source bytes it drew with `picture_digest` (the `PictureFacts.content_hash` at compose time): the reader sends it as the optional `digest` query, and the route serves only bytes matching that digest, refusing a changed source (404) instead of silently substituting a new picture; an unversioned request keeps the legacy rendition behaviour. This separates frozen layout (the stored plan and wire bytes never change) from pixel custody (the disposable origin/cache may hold or lose the source bytes): a cold restore serves matching source bytes or states the picture missing. The picture route answers with `Cache-Control: private, no-cache` and a strong `ETag`, and returns 304 on a matching `If-None-Match` after the item scope passes. The SvelteKit picture proxy forwards the backend cache header, ETag, conditional request and 304 unchanged; digest-addressed cut-outs stay `private, max-age=31536000, immutable`.

## Cut-outs and the matte

The matte runs in a child process: `matte_of` spawns `python -m app.core.matte_worker` (`core/matte_process.py`, `core/matte_worker.py`); the forward's 13.6 GB leaves with the child, a hung child or one over the row's stated peak plus 3 072 MB headroom is killed by process group and reaped (no orphan), and the parent's RSS never holds the model.
