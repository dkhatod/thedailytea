---
governs: backend/app/curated/editor/ backend/app/curated/contracts/breaks.py backend/app/curated/facts/body_text.py backend/app/services/curated_compose.py
verified: 2026-12-30
---

# Composition decisions: inputs, stories, cuts and pictures

Boundaries of the live engine; start with [composition-engine.md](composition-engine.md). An accepted ADR records a decision; a caller in code proves current behaviour. Paths are relative to `backend/app/`.

## What reaches the editor

`repositories/editions.py` loads stored versions and applies availability rules, including the whole-body/paywall verdict and past events. `services/curated_compose.py` builds facts and calls `services/source_cap.py::cap_source_pool` to keep each source's newest versions, recording overflow as `pool.source_cap` before facts are built; an item that cannot produce facts is left out with a reason. The editor cannot select an item excluded before its pool. These checks establish availability and printability, not source credibility or factual accuracy.

The production service supplies the default preset, no favourites, the paper's chosen desk rooms/hidden/order from `paper_sections`, source desks and treatments, and featured/opened history; the editor's wider inputs are not all wired to this caller. A `list_only` source remains eligible for rows but not features; `always_feature` prioritizes eligible candidates without overriding gates or budget (`curated/editor/treatment.py`, `select.py`). The service passes the worker's `trigger`, `slot` and pinned schedule zone to `services/edition_header.py::edition_header`, whose `services/edition_day.py::local_date` decides the stored paper-local day ([Time and the press clock](composition-engine.md#time-and-the-press-clock)).

## Signals, stories, desks, pairing

- **Seven bid measures** (`curated/styles/magazine/bid_terms.json`, `curated/editor/signals.py`): favourite, continuity, rarity, freshness, fit, art and breadth. Style rows price them; a signal without the fact needed for its reason cannot claim it. Lead rank is editorial weight alone (`curated/editor/lead.py`); a plate chooses a form and never admits or demotes a candidate. Source/kind penalties encourage variety, not guarantee it.
- **Duplicate** (`curated/editor/dedup.py`): merge matching records under title/summary, title/source wrapper, catalogue, event or address rules.
- **Story** (`curated/editor/stories.py`, `story_assembly.py`): group cross-source coverage around a principal with lexical overlap and time/identity guards; each member keeps its own headline. It is not an embedding model and can miss paraphrases. No cross-source story synthesis: under the one-home rule (#129) a story is not a second home; continuations are typed labelled pointers.
- **Desk** (`curated/editor/desks.py`): route material by source, shape and style claims. A shared desk does not establish a shared event.
- **Pairing** (`curated/editor/order.py`): place eligible related items with a feature, preferring creator/series then same-kind/day. An exhibit (`curated/flow/section_exhibits.py`) stages a pictured suite and is not the story matcher.

## How an article ends

1. `curated/facts/body_text.py` identifies body start; `curated/editor/cut.py` checks text and length facts before offering an editorial cut.
2. `curated/contracts/breaks.py` states legal paragraph-end boundaries and signals (rejects a colon ending; requires a later word-bearing paragraph; topic shift uses lexical overlap).
3. `cut.py` applies style floors, limits and good-ending signals, latest first; if none qualifies it may refuse with a reason.
4. `curated/flow/main_article.py` estimates fit among offered endings; `compose_settle.py` can lower a cut to a legal paragraph end outside the editor's list when settling page constraints.
5. `cut_trace.py` records printed body and reasons. The first frame supplies ending decisions to later frames; each frame has its own layout. The active style owns policy values (`styles/magazine/rules.json`); the settle code is the fallback authority.

## Pictures

Picture handling is not one required sequence: adapters state pictures/renditions (`facts/picture_sizes.py`, `flow/picture_width.py`); `core/subject_mask.py` measures subjects while `core/matte.py` handles cut-outs; `contracts/windows.py` and `facts/picture_crop.py` choose crop windows (`flow/pick_and_crop.py`); `core/upscale.py` is a budgeted 4× path. Model availability, budgets and source facts decide which passes run; a plan or ADR is not proof a derived picture was produced. Refusals use a structured closed-code reason and the [picture facts](picture-facts.md) owners.

## Accepted coverage, boards and placement conservation

Item-based composition replacement consumes negotiated accepted cells only when every required leaf emits (`ShapeResult.accepted` / `coverage_refused`), never the occurrence of a picture primitive. An unavailable or incomplete required cell abandons the whole desk replacement with `board.unplaced`; malformed, foreign, duplicate or non-progress accepted steps state `shape.unplaced`. This closes the accepted-coverage gap recorded in the archived gaps register; the archive remains history.

One accepted placement authority (the `flow/printed.py` projection) governs body, competing band and More: each item has one logical placement with class, form, page and continuation in emitted reading order; cover, contents, notes, counts and air references are excluded. Band transfers state `once.moved` for accepted More-to-band moves and `once.already_placed` for competing-band refusals, and remove displaced items from More source counts and ids; losing settle permutations spend nothing. `critic/rules/membership.py` checks occurrences and continuation links, and publication membership follows the accepted placement projection.

## What confirms the result

The composer stores a frame-specific `PagePlan` with measured primitives, reading order, provenance and reasons. Publish also stores the strict v1 `artifact_manifest` (JCS digest, OCI-shaped plan/wire descriptors, pinned shipped font/CSS/licence descriptors, embedded native-face digests, picture locators and optional stored-rendition descriptors, compact inclusion anchors and the retention promise). Publish verifies it inside the publication transaction and fails closed; reopen verifies owned artifacts and answers typed 503 on corruption while foreign editions stay 404. The reader draws the projected wire (`services/reader_plan.py`); the critic reads the stored plan and style and reports findings. A plan test, stored-plan API check and authenticated reader check prove different boundaries; [operating](composition-engine-operating.md) names the commands and their limits.

## Page end, crown and style rulings

- **From More band (owner D183):** a reading page prints the accepted "From More" band, rationed at 2 (`band_max_per_edition` in `curated/styles/magazine/rules.json` and `curated/contracts/edition_shape.py`); page-end offers are `flow/pages/page_offers.py` and `backend/app/curated/flow/pages/page_end.py::fill_last_page` (D221: balance, own material, band); More repeats an item only as a cut story's one continuation (`flow/more_cuts.py`, D128/D130), never an uncut feature, pairing or rundown row. Provisional until a tracked owner record exists; a one-print ruling fixes the one placer, not pairing tests.
- **Walk and crown floor:** the walk reuses the crown step and declines tie arrangements; a type front sets the display step; the crown floor keeps a crown only when the judged cast clears, cast charge does not rise and pass share does not fall (owner ruling in `backend/tests/test_curated_crown.py`); a hole is a page whose run ended (`flow/pages/page_end_hole.py`). Changes on a new owner ruling or counterexample.
- **Followup 2 page-fit rulings:** a page the pour opens by overflow carries its section id and desk (running head, folio, page-end holes and colophon counts read the same ids); a page-end hole whose own desk has no unprinted story left draws its From More band from the edition's unprinted pool; a bottom column hole (30%+ of the page with the other column deeper by 120 px+) is offered the band in that column; a feature page whose tape strip would repeat already-drawn pictures centres its band with the item's own standfirst; a short last ledger page shares its excess height between rows; the cover uses the lead's brief as its cover line when that lead also prints inside, so the headline/photo print once; the contents prints a More row and the quiet line only when More prints no rows.
- **Colophon foot air:** `COLOPHON_FOOT_AIR_PX` is 12 px (`curated/flow/furniture/colophon.py`), not 26, so the owners row fits above the folio. Provisional until a rendered 100 % review; a back-page red needing more air moves the owners row, not the constant.
- **Watching/Anime visual rulings:** Watching owns numbered episodes while Anime keeps show cards (`styles/magazine/desks.json`); `watch_grid` with episode cover art prints a card grid; undirected Anime falls back to a cover wall; a composition drawing nothing keeps desk content; a composed desk folio names its owning desk. Provisional until art review of rendered pages; a judged rule changes the style row, never a desk branch.
