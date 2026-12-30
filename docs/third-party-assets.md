# Third-party assets

This inventory records the sources and open questions for assets distributed
with, downloaded by, or shown in The Daily Tea. It is not a legal opinion.
A project or converter's code license does not by itself prove that every model
weight or training dataset is licensed on the same terms.

## Picture models

The Docker build downloads the three core weights at the revisions and SHA-256
hashes in [`scripts/fetch_core_models.py`](../scripts/fetch_core_models.py).
Optional matting models are listed in
[`backend/app/core/models/tools.json`](../backend/app/core/models/tools.json).

| Model | Source evidence | Status |
|---|---|---|
| U-2-Net small (`u2netp`) | [U-2-Net code license](https://github.com/xuebinqin/U-2-Net/blob/master/LICENSE); [ONNX mirror](https://huggingface.co/tomjackson2023/rembg) | Upstream code is Apache-2.0. The ONNX mirror does not declare a license in its model metadata. Confirm terms for the exact weights and conversion. |
| Real-ESRGAN general | [Upstream BSD-3-Clause license](https://github.com/xinntao/Real-ESRGAN/blob/master/LICENSE); [ONNX mirror](https://huggingface.co/Samo629/real-esrgan-onnx) | The upstream code is BSD-3-Clause. The ONNX mirror does not declare a license in its model metadata. Confirm rights for the exact weights and conversion. |
| PP-OCRv4 detector | [PaddleOCR license](https://github.com/PaddlePaddle/PaddleOCR/blob/main/LICENSE); [RapidOCR model repository](https://huggingface.co/SWHL/RapidOCR) | PaddleOCR uses Apache-2.0; the RapidOCR model repository declares Apache-2.0. Confirm the terms cover the exact detector and include required notices in distributions. |
| BiRefNet portrait | [BiRefNet license](https://github.com/ZhengPeng7/BiRefNet/blob/main/LICENSE); [rembg releases](https://github.com/danielgatis/rembg/releases) | The upstream code and model repository declare MIT. Confirm the license and provenance of the exact rembg portrait conversion. |
| IS-Net general | [DIS project](https://github.com/xuebinqin/DIS); [rembg releases](https://github.com/danielgatis/rembg/releases) | The DIS project states that its code and evaluation metric use Apache-2.0 and separately names dataset terms. Confirm terms for the exact weights and conversion. |
| IS-Net anime | [DIS project](https://github.com/xuebinqin/DIS); [rembg releases](https://github.com/danielgatis/rembg/releases) | Confirm the specific anime model's origin, training data terms, weight license and conversion license. Do not assume the general model's terms apply. |

## Source artwork

The product reads AniList metadata and, through `plugins/taizen`, the Taizen catalogue record keyed by AniList id. Both return addresses of artwork whose rights stay with the shows' owners; neither service licenses that artwork to the product. The product keeps URLs and measured facts (pixel size, palette, content digest), not art bitmaps in packs or a media library.

Taizen's terms of use (<https://taizen.moe/terms>, updated 25 November 2026) say the API is open with no key and rate limited per IP (120 requests/minute for `/api/v1`, separately for GraphQL), ask callers to cache what they can, allow commercial use, forbid presenting the data as one's own original work and forbid building or powering a rival anime/manga tracker. Anyone using the API must credit Taizen at the bottom of every page, screen or view where the data is shown, with a footer credit such as "Data from Taizen" linking to <https://taizen.moe>; that is the only credit to show, and do not add other source credits. If only part of the data is used, the credit may name that part (for example "Artwork from Taizen"); the word "Taizen" alone is not enough. Missing credit may limit or disable access. Titles, descriptions, artwork and episode data come from third parties and stay their owners'; takedowns go through Taizen's contact/Discord page. The API's `ageRating.attribution` field is informational and must not be displayed.

The Taizen plugin writes the exact credit "Data from Taizen" into `source_name` and every picture's `credit`, and each item's URL is its Taizen page. The plugin also declares `[credit]` with text "Data from Taizen" and URL <https://taizen.moe>; the host's generic credit seam renders that safe footer link default-ON on every surface where the data is shown (reader footer and article overlay, colophon, print footer) and hides it only for an acknowledged private self-host opt-out ([reader](reader.md#credits-and-attribution)). Per-picture credit stays text-only; a per-picture credit URL is deferred. The plugin never fetches image bytes itself, never rehosts art in packs, never generates or traces fan art and never treats Taizen's supplied transparent `clearArt` PNG as a computed cutout.

## Fonts

`frontend/static/fonts/licenses/` contains upstream SIL Open Font License notices
for Caveat, Inter, Playfair Display, Source Serif 4, UnifrakturMaguntia,
Fraunces and Newsreader. Archivo Narrow and Shippori Mincho have notices beside
their font files. Shippori Mincho's source font also has a notice in
`backend/app/curated/typeset/sources/`.

These files include subsets or conversions. The modified Playfair Display and
UnifrakturMaguntia subsets carry the replacement names TDT Playfair and TDT
Maguntia in their font-name fields, keep their upstream copyright and licence
metadata, and are checked by `backend/tests/test_subset_font_licences.py`.
Confirm the source, license and font-name requirements for every other exact
file against the SIL OFL before publication.

`frontend/static/fonts/curated/shipped-assets-pins.json` is generated by
`scripts/export_faces.py` from the style faces rows and the exact shipped font,
licence and font-CSS bytes. It pins those bytes for provenance and drift
detection; it is not a new legal conclusion or an all-fonts-compliance claim,
and the deferred Source Serif 4 RFN work still gates any claim that every
shipped font is compliant.

## Optional fetch engine

Scrapling (`D4Vinci/Scrapling`, PyPI `scrapling 0.5.4`, git tag `v0.5.4` commit
`47eb841fe5c8873d629f9dc5b5a09dddedc0f259`) is BSD-3-Clause (Copyright (c) 2024,
Karim shoair). Its base package parses recipe selectors; the optional `stealth`
extra installs `scrapling[fetchers]` (curl_cffi, playwright, patchright,
browserforge, apify-fingerprint-datapoints, protego, playwright-blocker) and is
installed by default in the runtime image because stealth fetch is the account
default. The `dev` dependency group keeps `playwright` installed for the
tracked browser probe (`scripts/probes/open_edition_probe.py`); runtime images
install with `--no-dev` and install the stealth extra unless the operator opts
out to a lean image.
The project is not vendored or copied; the package's own license and notices
ship with the installed distribution. The worker imports
it lazily behind the host transport seam (`backend/app/fetch/stealth.py`); no
`magic-scraper` or legacy anti-bot package is used. Browser binaries are an
operator step and are never downloaded by package install: natively
`uv sync --extra stealth && uv run python -m playwright install chromium`, or
Docker `INSTALL_STEALTH=1 docker compose --profile app up -d --build` (the
image default is `INSTALL_STEALTH=1`; opt out to a lean image with
`INSTALL_STEALTH=0`). Availability requires the full fetcher dependency set to
resolve, and Cloudflare challenge solving runs on stealth render paths, never
under the safe opt-out. Verify the license text against the exact resolved
wheel when upgrading.

## Source content

Source plugins show third-party facts and link out; they do not bundle provider
media.

- **Ticketmaster Discovery (`plugins/concerts`):** Event Content belongs to its
  organizers and/or Ticketmaster. The plugin stores minimal facts (title, start,
  venue/place, price, event URL), credits Ticketmaster, stores no images or
  descriptions, and links to the Ticketmaster event page. Ticketmaster's
  [General Terms](https://developer.ticketmaster.com/support/terms-of-use/)
  (last updated 2023-06-27) require removing Event Content within 24 hours of a
  request and caching or storing it only for reasonable periods; append-only
  `item_versions` needs an owner retention/removal decision. The
  [FAQ](https://developer.ticketmaster.com/support/faq/) states 2 requests per
  second and 5,000 per day (the API page states 5 per second).
- **MusicBrainz and ListenBrainz (`plugins/music_releases`, manual follows import):** MusicBrainz core data (artists, release groups, release dates, artist credits) is CC0; supplementary data and search indexes are CC BY-NC-SA 3.0 and only release-group facts/search candidates are used. ListenBrainz listen data is CC0. Both require a contact User-Agent and at most one request per second; the import sends `MUSICBRAINZ_USER_AGENT` (default `TheDailyTea/1.0 (https://github.com/dkhatod/thedailytea)`) and the plugin sends the same contact. Cover art (Cover Art Archive) is not fetched or stored.
- **Venue and festival iCalendar feeds:** the plugin credits `X-WR-CALNAME` or
  the feed host and links to the event URL when one is stated. Each venue's or
  feed's terms and robots policy belong to that venue.

## Static assets

`frontend/static/` ships the curated fonts and their licence notices, the
newspaper texture and `robots.txt`. Demo album art is not shipped; unreferenced
static files were removed, and `scripts/tests/test_static_asset_references.py`
keeps every non-font static file referenced by product code, tests or docs.

## Screenshots and illustrative images

The repository ships no rendered screenshots; the mockup pages under
`docs/mockups/` are fictional HTML with drawn placeholders. Ownership of a layout
does not grant redistribution rights for its source material. Review any image
before committing it; replace or remove material without an appropriate
permission or other basis for publication.

## Publication checklist

- Verify the exact model files and conversion provenance, not only the projects.
- Include the applicable copyright notices, license texts and any required
  attribution in source and container distributions.
- Check modified font names and the rights in every published image.
- Review third-party fixtures, bundled dependencies and agent skills separately;
  this inventory does not certify them.
