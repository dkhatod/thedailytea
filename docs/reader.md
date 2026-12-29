# The reader

How a reader draws and moves through a composed edition. The composer supplies immutable pages and page assignments; the reader never re-paginates. Every sheet is drawn from the edition's page plan (`Sheet` → `CuratedPage`); an edition without one shows the server-rendered reading-order fallback. A reader feature layers over the frozen edition without changing its plan, manifest or wire bytes; see [the reader boundary](extension-seams.md#reader-extension-boundary). Tests under `frontend/src/lib/reader/` and `backend/tests/test_reader_prefs.py` prove the contract.

## Paper and ink

The paper is generated, not photographed: an SVG fractal-noise tile multiplied under the page and wide radial gradients for pulp cloudiness; type sinks into the sheet with a restrained shadow/halo; solids use the token rule colour. Two token-driven paper presets (`newsprint` default, `bright`) change paper, ink, rules, art and grain together; a free tint slider is refused. The article overlay is not paper and keeps its own reading surface palette.

## Modes and opening

Three modes: **Newspaper** (compact row-major shelf of spreads), **Magazine** (open spread, with a front cover leaf before page 1 that is not counted or numbered and shows a miniature of every page), and **Single page** (continuous vertical stack). Newspaper and Single open on page 1; Magazine opens on its first spread; a saved default zoom may enlarge the opening view but page 1 stays anchored. Navigation follows edition order; a lone last page is left-aligned on a shelf and centered when focused; in Magazine it sits in the left half with a blank facing sheet, never repaired with page 1. Left/Right move one page and settle on its top edge; Up/Down scroll freely. A scroll or drag ending near a boundary snaps; a stop mid-page does not. Reduced motion skips eases.

## Camera, zoom and movement

Fitted paper and overview are distinct stops (Magazine has no shelf and stops at fit). Pinch/zoom into an overview or selecting a page frames it at fit, never magnifying a corner in the old desk; a gesture begun at overview ends at fit. Only a fresh zoom-out gesture after release from fit reveals the overview. Zoom and pan are continuous and page-locked within focus; Newspaper pans the whole spread before a deliberate outward gesture advances; Single scrolls vertically like a document. A magnified page change retains apparent scale; a fitted change stays fitted. At a magnified edge, an outward gesture gives resistance, then a fresh outward gesture turns exactly one spread fitted in full; reaching an edge while magnified never turns during the same gesture. Changing pages never resets magnification.

## Chrome, annotations and printing

Magazine needs no all-pages overlay because the cover is its contents; Newspaper and Single offer the all-pages overview. The reader keeps visible chrome minimal over the page, supports keyboard/touch/focus/contrast/reduced-motion, and opens a valid item URL in a new tab only when the item states `open_at: "source"`. Highlights and comments are attached to the reader account, not a tab: a note is identified by its own id and a kept mark pins the exact item version; the article overlay hosts the `Aa` appearance popover (background, serif/sans, text size) and Escape closes the popover before the overlay. A comment cannot be empty.

Printing is a separate output. `PrintEdition` draws the A4 page plan through `CuratedPrint` at 96 dpi, one `.curated-print-sheet` per plan page in the plan's `print_palette`; the reader's JavaScript print and the dedicated static route `/papers/<paper>/editions/<number>/print` share it. The static route loads the edition server-side and reads the A4 plan once from the internal `/plan/wire?frame=a4&encoding=identity`; an edition with no A4 plan shows the unavailable message instead of the reading-order fallback. The normal edition page keeps the print plan off its hot path, and without JavaScript the back page links to the static route. The same route with `?home=1` renders the print-at-home zine through `HomePrint` and the pure `impose(pages)` transform in `frontend/src/lib/curated/imposition.ts`: up to the first eight A4 plan pages fill the eight fold slots of one single-sided A4 landscape sheet (top row booklet pages 5, 4, 3, 2 rotated 180 degrees; bottom row 6, 7, 8, 1 upright), shorter plans pad the remaining panels blank, and fold lines, the centre cut and panel numbers print in the gutters outside the 24 px panel safe area. It reads the same frozen plan, keeps page content in the print palette scaled to A7 panels without full bleed, and changes no stored plan, wire byte or ETag.

## Render receipt stamp

The reader shows a quiet edition check over the server-bound render receipt (`GET /v1/editions/{id}/replay?level=render`): on the no-JavaScript back page under About this edition, as a compact stamp on the static print route and the reader's print output, and in a native disclosure in the JS reader chrome. SvelteKit reads the receipt with the session cookie on the internal network, binds it to the resolved edition, and the reader stamp never reads the recipe level. The artifact fact and the recipe fact stay separate: a render match means the stored page plan, wire, manifest and assets verified, and recipe status is "Recorded" or "Not recorded" from `recipe_recorded`, or "Not checked" when the local replay side read failed. An older edition with no recorded recipe shows the stored pages verified with recipe not recorded and reason `recipe_unrecorded`; it is never labelled a recipe match. Reason words are a code-keyed table in `frontend/src/lib/layout/editionStamp.ts`; an unknown code renders as its raw code chip and reason params stay scalar. A failed or malformed replay side read becomes the explicit local `receipt_unavailable` stamp (recipe not checked) while the edition page still renders, and a 401 still redirects to login. The stamp has no animation or transition, so reduced motion and print show its final state at 0s; stored plan, wire and manifest bytes and ETags are unchanged.

## Replay lab

The owner-scoped route `/papers/<paper>/editions/<number>/replay` is a server-rendered lab over the same replay route: by default it shows only the stored-pages render receipt and a native GET form. Submitting the form (`?check=recipe`) runs recipe recomposition once and shows both receipts side by side with a comparison table over the fixed 17 checks and 5 stages. The page sets `private, no-store` and carries no receipt ETag, sends no anchor to a recipe URL (so hover preload cannot run compose), never runs the recipe in the background or on default load, and never writes, refetches live sources or stores receipts. Both levels stay bound to the edition resolved by the owner-scoped lookup; a foreign or unknown paper/edition is 404, a 401 redirects to login, and a failed or malformed side read becomes the local `receipt_unavailable` card for that level only while the other card still renders. Wording is level-specific ("Stored pages verified", "Recomposed pages matched/differed/unavailable"); an older edition with no recorded recipe shows stored pages verified with recipe not recorded and recipe unavailable on request. Reason words reuse the same code table, unknown codes render raw and params stay scalar. The lab is linked quietly from the no-JS back page and the chrome stamp disclosure, works without JavaScript, hides the run control in print while keeping receipt facts, extends the page with no animation or transition, and states its limits: recipe replay is editorial-only, a section recipe answers unavailable, a picture-bearing match reconstructs picture bindings from the frozen recipe and verifies them against the edition's stored picture rows (never refetching sources), and an unset `ENGINE_REVISION` remains `engine_revision_unrecorded`.

## Returning to a kept passage

Notebook returns a kept mark to its exact version, block and UTF-16 range in the session reading context (`frontend/src/lib/notes/readingContext.ts`; no quote or note content). Each printed body group (`body:N`) names the block's index in the stored item-version payload body, the same index a kept mark's `block_index` stores, so page chrome the facts builder removes never shifts a passage to another block. On the paper route `frontend/src/lib/reader/printedPassage.ts` resolves the current frame's frozen wire plan against that exact version body: the printed lines plus a drop cap's carved `initial_text` must reconstruct the block text exactly, and only then does the reader land on that page, highlight the exact range (including the drop cap letter when the range covers it) and move keyboard focus there. An omitted frame, a substituted non-BMP glyph, changed whitespace or any other unverifiable mapping opens the exact article with an explicit unavailable-location notice and focuses the passage there; it never guesses a page or asks for a newer version. Frame and page are presentation, not identity, and the plan, manifest, wire bytes and ETags stay unchanged; editions frozen before the stored-index mapping keep their bytes and fall back to the exact article when their group cannot be verified. The adapter is read-time only with no storage, table, anchor id or runtime; removing it restores the prior article return. Without JavaScript the reading-order fallback remains.

## Credits and attribution

A source plugin may state optional attribution metadata in its manifest (`[credit] text` and an
optional absolute http(s) `url`; opt-in, default-off; see [plugins](plugins.md#manifest)). When a
new edition freezes its source snapshot, each such source entry carries `credit: {text, url?}`.
This slice leaves the frozen page plan/wire and the picture primitive's text `credit` untouched, so
existing editions and wire slices keep byte-identical output and ETags; a per-picture credit URL
through plan/wire remains an owner/ADR approval surface (evidence patch in the lane).

Credits render **default-ON** in the reader (surface footer and article overlay), the colophon
and the edition footer/print footer: text is escaped, a stated URL is validated again before
rendering as `<a target="_blank" rel="noopener noreferrer">`, an absent or unsafe URL falls back
to text alone, and repeated equal credits are shown once per surface. `CREDIT_PLACEMENT=all`
(default) also shows a source's credit in its article overlay; `CREDIT_PLACEMENT=footer` keeps
the persistent footers and colophon only.

Operator configuration is env-only (`backend/app/config_credit.py`; `CREDIT_DISPLAY`,
`CREDIT_PLACEMENT`, `CREDIT_OPTOUT_ACKNOWLEDGED`). Credits are never hidden by default: a
self-hosted operator may set `CREDIT_DISPLAY=hide` **only for private/personal use**, and must
also set `CREDIT_OPTOUT_ACKNOWLEDGED=true`; an unacknowledged hide fails startup with
`credit_optout_unacknowledged`, and the web server treats it as `show`. Hiding credits means the
operator assumes responsibility for the source's terms; public or shared deployments should keep
the compliant default (`show`). The API and worker still freeze stated credit metadata in new
editions, so the rendering choice stays reversible and does not rewrite stored bytes.

## Why this story

`GET /v1/editions/{id}/why` explains a printed story from its stored reasons and frozen edition metadata without composing or writing: the style-owned sentence and control, the source facts separated by who stated them, and a typed gap wherever the record is missing. The preview response carries the same read-only ledger as `why`. Contracts, gap codes and limits live in [the decision ledger](decision-ledger.md).

## Pictures and masks

A picture that did not arrive stays the reader's own state, never a lit empty box: the plan's own words (alt, else the stated credit) stand on a quiet plate with `data-missing`, and a plan placeholder also states `data-placeholder`. A picture bound to a frozen `picture_digest` requests that digest through the proxy; changed source bytes are refused rather than drawn under the old plan. The composer names a missing or undersized requested clip in plan reasons (`clip.unavailable`, `clip.mask_too_small`; [picture facts](picture-facts.md)), and the reel tally counts sources, masks and generated art separately. An edition-bound picture states its stored recompressed rendition in `picture_rendition` (`state: stored`, digest, source digest, transform and stored pixels); the reader draws it through `/api/editions/<edition>/pictures/<digest>`, never the remote source, and publishes an immutable ETag. A `missing` state or a failed stored load (an `<img>` or a ground background) shows the stated missing plate with `data-missing="true"` and `data-stored-missing="true"` plus the plan's alt/credit, without refetching the source. Plans stored before edition custody keep their source route and their frozen reader wire bytes (no `picture_rendition` key). A failed CSS mask or cut-out preload emits `data-mask-missing` (`mask` or `cutout`), drops the mask so the picture prints uncut, and never reports success as a drawn figure. A `picture_scale.fit` of `whole` draws the picture with `contain` inside its plan box on the page's mat tone; the required-asset pin policy remains an explicit follow-up.

## Preferences: what is stored where

- **Server** (`GET/PUT /v1/reader/prefs`, `backend/app/schemas/reader.py`): `pace` (`paper|magazine`), `pages` (1|2), `text_size_px`, `turn` (`none|slide`), `motion` (`auto|reduce`). This is the full `ReaderPrefsPayload`.
- **Browser-local** (`frontend/src/lib/reader/settings.ts`, `VIEW_STORAGE_KEY`): reading mode, default zoom, article font and article theme, and the paper tone. They persist on the device, not the account; server persistence for these has not shipped.
- **Account** (`/v1/me/appearance`, `/v1/notebook/prefs`, `/v1/me/weather`): time preference, notebook appearance fields and optional weather preferences; see [auth and API](auth-and-api.md) and [notebook](notebook.md). Pane visibility and margin width stay local keyed by account id.

Accessibility boundaries: pages and articles stay reachable without JavaScript or by keyboard; motion can be reduced; overlays never cover article text; changing pages keeps magnification; historical editions never reflow. A drop cap's carved initial is exposed to assistive technology once before its carved lines, whether or not the passage is marked. A separate linear EPUB 3 twin (`GET /v1/editions/{id}/epub`, [data model](data-model.md#5-editions-and-publication-evidence)) exports the same frozen edition's editorial reading order and facts for screen readers and offline reading without reflowing or reading the printed page plan.
