# The composition engine as built

| | |
|---|---|
| **Status** | Current (2 December 2026). Describes the code on this branch, not the plan. |
| **Audience** | Contributors, reviewers, designers, and anyone who reads the paper and asks why it looks the way it does. |
| **Source of truth for** | The stages the curated engine runs, in order; what each stage decides and refuses; the contracts between the stages; the style as data; the `PagePlan` and the reader that draws it. |

The design lives in [`curated-edition-design.md`](curated-edition-design.md) and the page rules in
[`curated-edition-page-kit.md`](curated-edition-page-kit.md). The style author's guide is
[`style-authoring.md`](style-authoring.md). This file answers a different question: **what does the
code do now**.

Two engines exist. `backend/app/curated/` composes a paper as **one page plan per frame**, drawn by
the reader ([ADR-0088](adr/0088-the-curated-engine.md), [ADR-0089](adr/0089-a-curated-edition-stores-its-page-plans.md)).
`backend/app/composition/` is the older pipeline. It still has live callers for legacy editions and
[`composition.md`](composition.md) partly documents it; nothing here should be read as saying it is
dead.

## The one law

> The material offers; the layout asks; one negotiation chooses by measured fit. When nothing fits,
> the layout changes, never the material by force. Every choice states `{kind, code, params}` and
> names its parameter.
> — [ADR-0121](adr/0121-the-page-negotiates-with-its-material.md)

Three consequences hold everywhere below:

- **Choices are data.** A number a designer would tune is a style row (the `styles/magazine/*.json`
  fragments), not a Python constant. Two are still not; they are named in
  [`composition-engine-gaps.md`](composition-engine-gaps.md) GAP-04.
- **Every choice states its reason.** `Reason` is `{kind, code, params}`
  (`backend/app/curated/contracts/common.py:116`); the sentence a reader sees is a style label.
- **The page plan is measured.** Every line is broken by the composer, so the reader draws what the
  plan states and measures nothing (`backend/app/curated/contracts/page_plan.py:1`).

## The words this file uses

| Word | What it means here |
|---|---|
| **edition** | One day's paper. The paper numbers and dates it; the engine does not. |
| **frame** | One device's page geometry: A4 (794 × 1123 px, two columns) and phone (346 × 844 px, one column). One plan per frame. |
| **style** | The fourteen JSON fragments plus one token sheet the engine obeys. A designer writes it, and the engine follows it wherever a row exists. |
| **row** | One entry in a style fragment: a block, a desk, a form rung, a picture treatment, a word, a number. "It is a row" means "it is data". |
| **editorial plan** | The document that says what prints, in what order, and why. It knows no pixels. |
| **page plan** (`PagePlan`) | The frozen display list the reader draws: pages, primitives with resolved boxes and lines, the palette, the reading order and the reasons. |
| **pour** | Placing a section's parts into columns and pages until the section ends or the paper does. |
| **desk** | The reader's arrangement of the paper (News, Local, Watching, Listening, Long reads, More). A desk is a row; the engine names none. |
| **form / recipe** | A style-owned procedure that owns pages and draws them from named blocks; a route's rungs choose which form prints. |
| **shot** | One crop a picture offers, asked for by a box. A crop that loses a subject is refused. |
| **cut-out** | A picture's alpha plate (a matte), stated with the model and the print size its edge holds. |
| **reason** | `{kind, code, params}`, never prose. The style owns the sentence a reader sees. |

## The pipeline in one table

| # | Stage | Entry point | It decides |
|---|---|---|---|
| 1 | Facts | `facts.build_facts` (`backend/app/curated/facts/build.py::build_facts`) | What one stored item version may print: title, creator, outlet, length, deck, date, body blocks, pictures. |
| 2 | Editorial plan | `editor.edit` = `make_plan` (`backend/app/curated/editor/__init__.py::edit`, `editor/plan.py::make_plan`) | The lead, the features with their mode, the pairings, the rundown, what is still to come, the extent, the ledger. |
| 3 | Plan set | `make_plan_set` (`backend/app/curated/editor/plan_set.py::make_plan_set`) | The incumbent plan and every admissible form and lead of the day, as variants. |
| 4 | Scale walk | `flow.book.compose` (`flow/book.py::compose`) | At every `style.fit.scale_steps` value: which arrangement of each desk prints, which form owns which page, and the scale the edition keeps. |
| 5 | Sections | `flow.sections.build` (`flow/sections.py::build`) | A section's heads, its stream of items, its notices and notes. |
| 6 | Pour | `flow.pour.pour` (`flow/pour.py::pour`) | Which column and page every part lands on; the page's slack. |
| 7 | Desks | `flow.deskflow.build_desks` (`flow/deskflow.py::build_desks`) | Which desks this day prints, in the reader's order, each printed once. |
| 8 | Desk forms and recipes | `flow.desk_forms.desk_forms` (`flow/desk_forms.py::desk_forms`), `flow.desk_compositions.chosen_compositions` (`flow/desk_compositions.py::chosen_compositions`) | Which of a desk's candidate page compositions prints, how many pages it takes, and why the others did not. |
| 9 | Exhibits | `flow.section_exhibits.stage_exhibits` (`flow/section_exhibits.py::stage_exhibits`) | Which suite (three pictured items by one creator or series) is staged as one plate inside its desk. |
| 10 | Front | `furniture.cover.cover_page` (`flow/furniture/cover.py::cover_page`), `furniture.contents.contents_pages` (`flow/furniture/contents.py::contents_pages`) | The cover's family and casting, the contents' rows, numbers, minutes and weight band. |
| 11 | Body forms | `flow.composition.render_composition` (`flow/composition.py::render_composition`), `flow.form_compose.RecipePass` (`flow/form_compose.py`), `flow.form_marks.apply_form_marks` (`flow/form_marks.py`) | A routed form's pages, its marks and its look, over the pages the incumbent already owns. |
| 12 | Continuation | `flow.continuation.with_continuation` (`flow/continuation.py::with_continuation`) | The "continued on page N" rows and the reads that carry over. |
| 13 | Page end | `flow.page_end_mark.mark_cut_stories` (`flow/page_end_mark.py::mark_cut_stories`), `flow.page_end.fill_last_page` (`flow/page_end.py::fill_last_page`) | The end mark a cut story closes on, and the one offer that fills the hole below it. |
| 14 | More and the close | `flow.more_entries.collect_more` (`flow/more_entries.py::collect_more`), `furniture.more.more_pages` (`flow/furniture/more.py::more_pages`), `furniture.closing.close` | What the back page names, what it refuses with a reason, and how the edition ends. |
| 15 | Colophon | `flow.book_furniture._with_colophon` (`flow/book_furniture.py::_with_colophon`), `furniture/colophon.py` | The paper's making-of page: the numbers it printed, the accents, the inks, the charts. |
| 16 | Ground, folios, ledger | `flow.ground.printed_paper` (`flow/ground.py::printed_paper`), `flow.page_names.align_folios` (`flow/page_names.py::align_folios`), `flow.plan.page_plan` (`flow/plan.py::page_plan`) | Each page's stock and palette, every folio number, the final `PagePlan`. |
| 17 | Critic | `critic.critique` (`critic/report.py::critique`) | The structured findings and one badness number per page and per edition. |
| 18 | Reader | `frontend/src/lib/curated/Page.svelte`, `frontend/src/lib/reader/Sheet.svelte` | Nothing. It draws the plan's primitives at the plan's own pixels. |

One call site runs the whole chain for a paper: `CuratedComposeService.run`
(`backend/app/services/curated_compose.py::run`) → `compose_plans` (`curated_compose.py::compose_plans`) → `flow.book.compose`.

## 1. Facts

`build_facts(stored_version)` is the whole surface (`backend/app/curated/facts/__init__.py:4`). It is
pure: the database read belongs to a service, which fills one immutable `StoredVersion` row.

The shared rules live in `facts/build.py` and apply to every source alike: the source's own title
with HTML entities decoded and repeated segments removed, a creator with a derived id, the outlet as
the source's name, the length as the source's stated number or minutes counted from the body, the deck
only when the body does not already print it, the publication instant (`facts/build.py:1-22`). A
per-source adapter answers what a payload alone can answer (`facts/adapters`).

An item whose stored version states nothing printable is **left out of the pool, with a reason**;
the paper does not refuse for one unreadable item (`services/curated_compose.py:474`, `_left_out` at
`:364`). A plugin with no adapter of its own still prints, through the generic
envelope adapter.

## 2. The editorial plan

`edit(edition)` accepts facts, a preset, favourites, source desks and treatments, and history. The
production `CuratedComposeService._edition` supplies the default preset, no favourites or desk-room
choices, source desks and treatments, and one week of featured/opened history. The editor can accept
more than this caller supplies (`backend/app/services/curated_compose.py`). It writes one
`EditorialPlan`: the lead, the features with their `mode` (a body, a notice, a piece), the reading
order, the pairings, the rundown groups, the "still to come" notices and the extent
(`backend/app/curated/contracts/editorial.py:1`).

[The decision reference](composition-engine-decisions.md) traces the production inputs, story
grouping, article cuts and picture passes to their owners. It separates editor capabilities from
inputs supplied by the production service.

It knows no pixels. It prints no sentence of its own: every sentence a reason becomes is a style label
in `styles/magazine/words.json` (`editor/__init__.py:1-10`).

The points system is one function per signal in `editor/signals.py`. Its **prices are style rows**:
`styles/magazine/bid_terms.json` names one measured capability per row and what it is worth
(`editor/signals.py:43-67`). The measurements are code; the prices are data. Thresholds that no row
carries (for example the poster-cover margin) are still code constants in `editor/constants.py` and
`editor/direction.py`; see [`composition-engine-gaps.md`](composition-engine-gaps.md).

## 3. The plan set and the walk

`make_plan_set` builds the incumbent and every admissible variant: another form, another lead
(`editor/plan.py:595`). The book then composes each candidate at every scale step:

- `compose` walks `style.fit.scale_steps` (`flow/book.py:71-96`), composes one candidate at one step
  through `_compose_at` (`flow/book.py:324`), and keeps the cheapest edition by `_cost`
  (`flow/arrangement_cost.py:25`): the paper's own change, its pages, the room it leaves and the room
  the end panel needs, weighted by the style. A strictly cheaper step has to beat the incumbent;
  `scale_step` records the winner on the plan.
- Per desk the walk asks `arrange.walked` (`flow/arrange.py::walked`) for its arrangement and
  `flow.search.rank` (`flow/search.py::rank`) for the ranked candidates. The judge is the critic's
  rhythm score plus the art-direction findings; without a judge the cheapest arrangement wins.
- **The template family is not composed.** Study `curated-prune-2026-12-16` (re-run at base
  `8c4d8e04f`) measured 16 template candidates / 80 composes per issue over five warm issues with
  **0 wins in 5/5**, every template compose printing the incumbent arrangement paper byte-for-byte
  (400/400), at 17.8 s/issue = 45.1 % of compose (the study's own base: 22.9 s = 48.2 %). The walk
  therefore runs arrangements, crowns and the style-declared axes only; the template offer still
  counts in the candidate-budget denominator so `layout.candidate_budget` keeps its bound and the
  editorial axis trials stay at 10/issue (**ADR-0088 amendment 38**). A department still prints the
  first-fit template its material opens on (`flow/deskflow.py::_composer`) and states `page.template`.
- **Crowns reuse the composed incumbent step, and the tie arrangements are declined.** Re-measured on
  the templates-pruned tree (five warm 16-source issues, compose p50 9.72 s): `search.crowns` walked
  the winning candidate's scale again through `best_at` (4/5 issues, 20/20 exact `(frame, candidate,
  step)` duplicates, 439 ms/issue) and now reads `composed.scale_step` (`flow/book.py:567`);
  `search.candidates` composes each printed desk's first `score.desk_options` name only, because
  `Built.arrangements` has no reader - `news:brief_columns` won 0/10 warm candidates (0/12 with
  the cold issue 0), tied `default`'s rank 10/10 and printed its paper 50/50. Both declined offers (the arrangement options and the
  template family) and the crown's reused step still count in the candidate-budget denominator, so
  `layout.candidate_budget` keeps its bound and the trials stay at 10/issue (**ADR-0088 amendment
  39**). Paired before/after: compose p50 12.61 → 10.49 s, composes 72 → 57 per issue,
  `edition_items` identical, the only non-derived finding diff is `arrangement.chosen`'s `tried`.
  The `+0.5`/`+1.0` scale steps were never chosen (0/30 unpinned `best_at`, 1 010 ms/issue) but
  pruning them drops the ladder 5 → 3 and the allowance denominator with it (bound 5 → 3, trials
  10 → 6/issue), so the prune waits on the budget-as-input design.
- **Axis trials that would print the incumbent are declined before composing.** Re-measured on the
  levers-2 tree: the declared axes (cover, score, lead) emitted 10 trials/issue, **0 won in 50**,
  and **46/50 printed the incumbent paper byte-for-byte** (cover 10/10, score 36/36) and tied its
  rank tuple; the 4 lead trials printed different papers and lost. `arrange.walked` checks
  `flow/paper_shape.py::prints_alike` (plan, templates, crowns, resolved cover,
  `recipe`/`immersive_plate` treatments, reasons; the arrangement map, other treatment domains and
  the score record are unread by `book._compose_at`) and skips `search.rank` for a matching trial,
  still listing it in `arrangement.chosen.tried` and in `layout.candidate_budget` (6 `tried` names
  per frame, bound unchanged). Paired before/after: compose p50 5.00 → 4.33 s, composes 30 → 20 and
  ranks 22 → 12 per issue; `edition_items` identical, page plans identical apart from
  `edition_id`-derived leaves, findings equal modulo the `edition_id`-derived candidate `binding`
  hashes (**ADR-0088 amendment 40**). A trial whose shape differs is still composed and can win.
- `settle_winner` (`flow/compose_settle.py:36`) settles the ledger of the winning arrangement and
  recomposes it **pinned** at the step it was drawn at (`flow/book.py:214`). The search's reasons ride
  along, so a settling pass never prints a paper without its record.

A frame is composed on its own: the phone is a second plan, not a scale of the sheet
(`services/curated_compose.py:285-300`). The **first frame decides the words**: it prints each cut
story's end, and every later frame lays those same words out over the pages they take
(`compose_plans`, `cut_ends`; rulings D128/D134).

## 4. The pour

`pour` is the port of `flow.js`'s `place()` (`flow/pour.py:1-9`): a section's head stays whole except
an oversized lead; its stream fills the first column to the foot, then the second, then the first
column of the next page; where a stream ends its columns are made level; a rule separates two sections
on one page. The page kit §7.2 gives the procedure and §7.5 the five moves that close a short page;
the numbers come from the style. The pour chooses no size.

`build` turns the plan into sections in reading order (`flow/sections.py:1-12`): notices are arranged
before they are placed, notes are numbered through the edition in page order, and a paired item prints
as one line after the feature it belongs to.

## 5. Desks

`build_desks` walks the paper's desks (`flow/deskflow.py:1-14`). A desk prints once, in the reader's
order, every day. A busy day gives a desk more room; it never moves the desk. A desk with nothing new
prints one line in the contents and no page.

`desk_page` (`flow/desks.py:98`) answers the page a desk starts on — the first page any of its items
prints on — and `flow/book_navigation.desk_pages` (`flow/book_navigation.py::desk_pages`) reads it, so the contents, the cover's
digest and the desk's own front cannot disagree.

No module names a desk. A desk's format is data: the block that prints its row, the block that prints
its group head, the words it prints (`styles/magazine/desks.json`; ADR-0088 amendment 35).

## 6. Desk forms and page compositions

A desk row states **candidate page compositions** (`contracts/desk_records.py` `DeskComposition`):
each names the procedure that draws it, the typed facts it needs, the count band it holds and a
preference. `offers_of` reads what the night holds (`flow/desk_compositions.py:60`);
`chosen_compositions` (`:111`) picks the highest-preference candidate whose needs hold and whose shape
fits, and states why every other candidate did not (`chosen`, `needs_unmet`, `recent` — ADR-0114 §2).

`desk_forms` (`flow/desk_forms.py:1-30`) then:

1. asks the book which compositions the desk's pages print;
2. counts the pages they ask for against the desk's `page_cap` — a composition the budget cannot reach
   is not placed and states `desk.form_unplaced`;
3. gives every page to a composition, renumbering everything after it so `PagePlan`'s rule (numbers
   run 1..N) holds;
4. draws the composition in page space, over the desk's own folio and running head, with the desk's
   own form marks.

Form routes state the same law for a route's **bands**: `contracts/form_route.py` `RungSpec`, and
`flow/composition.py` is its chooser.

## 7. Exhibits

A suite — three pictured items one desk holds that share a creator id or a series id — is staged as
one plate at the desk's own reading order (`flow/section_exhibits.py:22`, `flow/exhibit.py`). The three
items leave the desk's pages; their titles and lengths print in the keyed index under the plate. A
suite that names a feature is left alone: a feature's own section belongs to the desk flow.

The pictures a plate draws are recorded in the edition's registry (`pieces.src_key`), so the body they
came from does not print one of them a second time (`flow/exhibit.py:17-19`).

## 8. The front

The cover prints on page one and is composed **last**, because it needs every page number
(`flow/book.py:366`). Its still is reserved before the body is built (`_cover_claim`,
`flow/book.py:531`), so the one file appears once and it appears on page one. The cover's family comes
from the style's cover records (`flow/furniture/covers.py:62`); the choice states a reason.

The contents prints the desks that print, their numbers, their minutes and the day's weight band
(`flow/furniture/contents.py`; ADR-0088 amendment 10). A quiet day folds the front into the cover and
the body begins on page 2 (`flow/book.py:356`).

## 9. The body: forms, marks, continuation

The incumbent's recipe lays the body's pages (`RecipePass`). A routed form then draws its own pages
from its named blocks on top of the pages the incumbent already owns: one department's shape never
replaces the paper (`flow/composition.py:1`, `flow/form_compose.py`). A paper no recipe owns has the
edition's form stamped over the plan it settled on, desk by desk.

`with_continuation` adds the rows that tell the reader where a read continues (`flow/continuation.py`).
`ground.grounded` resolves each page's stock and palette from its desk's Look, **last**, after the
recipes, the composition and the colophon have rebuilt their pages (`flow/ground.py:1-11`).

## 10. The page's end

`mark_cut_stories` runs after the pour, on the composed pages, so no later pass can lose a cut story's
end mark. The authority is the printed body (`PrintedBody`), not the builder's request
(`flow/page_end_mark.py:47`).

`fill_last_page` then fills the hole the paper leaves, in the owner's order (`flow/page_end.py:216`):
**a hole is a page whose run has ended, whether or not it printed an end mark**. `flow/page_end_hole.py`
owns that predicate so the ladder is not written twice ([ADR 0121](adr/0121-the-page-negotiates-with-its-material.md)):
a page is a hole when one desk owns it, it may not breathe, no later page continues its words in a
flowing family (`body`, `tail` — a breather's quote or a rundown row re-uses a story without continuing
its run), and it keeps at least the shape's `band_min_share` of its foot; its ink is measured including
the closing rule it leaves. `run_ended` is that answer's complement of `continues`, one backward pass
returning the nearest later page that carries each run on, so the predicate and the page number a
reader is given cannot come from two walks of the paper (`make page-end` prints it per page).
`page_end_hole.unserved` names the holes the ladder may **not** serve — a page two desks share owns
no material it could be offered — so a rundown page that closes with 637 px of foot and no body
word is stated as the ladder's refusal and, as a page nobody owns, is the critic's finding
(`room.unexplained`, by page and by slack px) and the air law's page
(`flow/page_air.py`, `page.slack_max_share` of the sheet, `unstated_air`) — never silence.
The order: balance the read's last spread; close it (the mark, then the
coda); the article's own picture when the page still keeps too much air; the "From More" band within
the edition's ration, spent from that page's own desk only; designed air, stated as the choice it is
(`mark: none` on a page whose run ended without one). Every offer or refusal leaves a `page_end.*`
reason naming the fact that decided it.

## 11. More and the close

`collect_more` (`flow/more_entries.py:105`) reads the front's cap, the fitter's room and the plan's
reading order, and makes one immutable set: the strongest leftovers that fit the back page, a few per
source, grouped by desk in edition order. Nothing disappears without a reason: a selected item states
`more.to_more`, an item the back did not take states `more.curated_out` and the rule that left it out.

`more_pages` draws that set. When the back page exists, the ending (the mark and the goodbye) travels
to its last page (`furniture.more.move_close`, `:641`); otherwise `furniture.closing.close` closes the
last body page. The colophon is appended once, after the arrangement search has chosen its paper
(`flow/book_furniture.py::_with_colophon`).

One row is one list line, so its title takes at most `more.row.title_max_lines` (4) lines. A title
that needs more prints the most words that keep the cap, then an ellipsis, which the critic reports
as `fitted.ellipsis` and the colophon prints as **TITLES CUT**. The cap is the tallest line count a
captured title needs (10 of 10,177 titles take four lines; none takes five), so no captured row is
shortened. It stops a title that no paper sets as a list line — an 80-word one is 27 lines — instead
of pouring the row past the foot of its column.

## 12. The ledger, the reasons and the critic

The editorial plan owns a ledger of every number the paper prints (`contracts/editorial.py`). The book
adds the figures its own pages measured (`ledger_with`), the colophon's figures join it additively, and
`flow/plan.py` stamps the numbers a page's text actually prints back into the plan. A page's count
reads the ledger, never its own words (ADR-0088 amendment 10 §1).

The critic is an outside judge: it reads a `PagePlan` and the style, and states structured findings,
one badness number per page and per edition (`critic/__init__.py:1-8`). It never imports `flow` — the
composer can never be what explains the judge. A finding is a `Reason`; the judge's own weights are
`critic/badness.py`.

## 13. The `PagePlan` contract

`PagePlan` is the frozen display list the reader draws (`contracts/page_plan.py:615`):

- `schema_version` (currently `12`, `contracts/common.py:20`), `edition_id`, `frame_id`;
- `provenance` — the engine, its version, the style name and version, one entry per contract version;
- `palette` and `print_palette` — resolved hexes, so a name never needs the style;
- `pages`, each with its role, section, desk, shape signature, slack, primitives, fit codes,
  `feats`, `rids`, `refs` and its own reasons;
- `reading_order` for a screen reader; `ledger`; `printed_bodies`; `findings`; `scale_step`;
  `score` (the flatplan record) and `native_face` when the edition prints one.

A primitive is one positioned thing: `type` (`text`, `line`, `picture`, `rule`, `marks`, `rows`,
`shape`), its box in px, its `role`, and the resolved values it needs — cut, size, line, tracking,
lines already broken, colour, its clip/transform/filter, its group and its item owner
(`contracts/page_plan.py:161`). The reader measures nothing.

## 14. The reader

The reader is the only surface that draws a curated paper. Its split:

| Surface | File | Job |
|---|---|---|
| The page | `frontend/src/lib/curated/Page.svelte` (`CuratedPage`) | One plan page: its stock, palette, primitives and drawing order. |
| The primitives | `frontend/src/lib/curated/primitives/*.svelte` | Text, picture, rule, marks, rows, shape; the drawing vocabulary of ADR-0122. |
| Drawing helpers | `frontend/src/lib/curated/drawing.ts`, `picture-src.ts`, `page-plan.ts`, `reader.ts` | CSS from a primitive's clip/transform/filter; picture and cut-out addresses; the plan's own lookups. |
| The sheet | `frontend/src/lib/reader/Sheet.svelte` | The one place the two engines meet: a curated edition draws the plan's page, a legacy edition draws `PlacedSheet`. |
| The state | `frontend/src/lib/reader/state.svelte.ts` | Which frame, which page, the camera, and the plan read. |
| The overlay | `frontend/src/lib/reader/ReaderModalArticle.svelte` → `ArticleReader.svelte` | The article a reader opens from the page. |

**The frame split.** The reader asks for one frame from one url: `width < 700` asks for `phone`, else
`a4` (`frontend/src/lib/reader/state.svelte.ts:831`). The plan is not inlined; the edition payload
carries only its url (`frontend/src/lib/server/editions.ts:164`), which is
`/api/editions/<id>/plan/a4`. A phone request that answers 404 falls back to the A4 plan with a stated
notice, and the A4 plan is also read for print (`state.svelte.ts:845-865`). The 700 px breakpoint is a
code constant today; see [`composition-engine-gaps.md`](composition-engine-gaps.md).

**The title is a button.** A title-level text primitive whose item is known draws as a real `<button>`
when the sheet is interactive (`frontend/src/lib/curated/primitives/Text.svelte:213-215`). The click —
or Enter/Space, including an assistive-technology click — is caught once
(`frontend/src/lib/reader/input.ts:453-461`), resolved to the edition's item, and opens the article
overlay. A second button, "Not this one", is the reader's veto (`Text.svelte:216-226`).

## Contracts: what gates the writer, and what the reader trusts

The two are different, and the difference is a decision, not drift.

- **The writer is gated by the contract.** A plan is stored as the validated model's own JSON
  (`services/curated_record.py:24`), with the schema version and the four contract versions in its
  `provenance`. A plan that does not validate is not stored.
- **The reader trusts the stored artifact.** `GET /api/editions/{id}/plan?frame=<frame>` serves the
  stored row **as it was written**, with no re-validation
  (`backend/app/api/v1/editions.py:460-489`). A plan stored before a field was removed still carries
  that field; re-validating it through today's model would turn a readable edition into a 500 (the
  route's comment cites the dev paper's No. 5: a removed `hard_edge` on 477 primitives). The reader
  draws what it knows and ignores the rest.
- **The read is scoped.** The plan read takes `user_id`; another reader's edition has no plan and
  answers 404, exactly as an unknown frame does (`services/edition_plans.py:17`).
- **The browser never calls FastAPI.** The SvelteKit route reads the internal API as the signed-in
  reader and returns the plan gzipped (`frontend/src/routes/api/editions/[id]/plan/[frame]/+server.ts`).
  The composed frame is immutable, so the route names a weak ETag (`W/"…"`) over its plan
  JSON — one tag for the gzip and identity codings, since a strong validator must name the exact
  bytes sent (RFC 9110 §8.8.3.3) — answers a matching `If-None-Match` (tag, list or `*`) with a
  bodiless 304, and caches `private, max-age=31536000, immutable`; the internal API does the same
  weak conditional read and gzips the JSON on that hop (read-path-1).

## The style as data

A style is a directory of fragments, one per concern, merged in a written order and then resolved
against one token sheet (`backend/app/curated/styles/__init__.py:43-58,115`):

`faces` → `paper` → `looks` → `blocks` → `effects` → `covers` → `rules` → `desks` → `forms` →
`bid_terms` → `words` → `mood` → `art` → `pictures`, plus `tokens.json`.

- **The token sheet** is the one place a house value lives: colours, the grid for every frame, the type
  roles per device, the rule tones, the spacing scale and two floors — `read_floor_px` (nothing a
  reader reads is smaller) and `furniture_floor_px` (nothing used to find a page is smaller)
  (`contracts/tokens.py:178-185`; `styles/magazine/tokens.json:505-508`: 11 px and 10.5 px,
  ADR-0107). A fragment states a role name or a reference; a reference that names nothing raises with
  its path, never a default (`contracts/tokens.py:1-16`).
- **Frames and page shapes.** The A4 frame is 794 × 1123 px with two 306 px columns, a 34 px gutter
  and 74/107/104 px margins; the phone frame is one 346 px column at 844 px. A page's **shape** is a
  signature, `primitive|columns|opener|detail` (`contracts/page_signature.py`), stated on every
  placed page so the flatplan can prefer a different fitting shape and the judge can find a page
  printed twice in a row (ADR-0113 §4).
- **Blocks** are the style's trees of primitives (`styles/magazine/blocks.json`); a block prints only
  text the source wrote (page kit §1).
- **Forms and recipes.** A form route names predicates, rungs and a `FormRecipe` that states page
  ownership, bounds, predicates and the crop rule's target (`contracts/form_recipe.py:1-8`). Effects
  are recipes too: a closed stamp vocabulary and constant field writes, and a block that names an
  effect no recipe ships refuses to load (`contracts/effect_recipe.py:1-16`; `effects.json`).
- **Shots.** A crop is a shot the picture offers (ADR-0116). `ShotRules` states the camera operator's
  numbers and the measurement each came from (`contracts/picture_crop_rules.py:52-96`): `eye_line`
  0.33, the foot and side air that separate a `close` from a `medium`, and `keep_share` 0.99 — the
  measure's own rounding, which is why a crop may not amputate a subject.
- **Cut-outs.** A picture may offer a matte plate (ADR-0094 amendment 07): the plan states
  `/cutouts/<digest>.webp` with the model and the print size the edge holds
  (`contracts/page_draw.py:160-200`). The reader asks its own item-scoped route
  (`/api/cutouts/<item>?url=…`, `frontend/src/lib/curated/picture-src.ts:41-49`); the server serves
  the plate only when it can prove which original it cut (`backend/app/services/cutouts.py:1-20`,
  ADR-0125). A plate cut from a rendition the item never stored is refused, and the page prints its
  picture uncut.
- **Pictures** state their kind, their true frame, their subjects, their renditions and the print size
  each rendition honestly holds (`contracts/picture_facts.py`). The size ladder and the sharpness
  floors are style rows (`contracts/picture_floors.py:1-6`; `styles/magazine/rules.json`).

## How to check this document

Every claim above is a `path:line` in the tree. The claims with a measurement behind them are
reproducible:

| Claim | Probe |
|---|---|
| The two land-gate test names | `grep -n 'parameter\|second_' harness-local/agent-workflow/land.sh` (lines 47-54) |
| A real night's `once` findings | `harness-local/cache/compose/*/day-2026-12-02*.json` → `critic.frames.a4.by_rule.once` |
| The shipped floors | `python -c "import json;print(json.load(open('backend/app/curated/styles/magazine/tokens.json'))['space'])"` |
| The plan route serves the row unchanged | `backend/app/api/v1/editions.py:460-489` |
| The frame split | `frontend/src/lib/reader/state.svelte.ts:831` |

The engine's known gaps, its deliberate omissions and the red tests on this tip are in
[`composition-engine-gaps.md`](composition-engine-gaps.md). The commands a person runs to see a paper
are in [`composition-engine-operating.md`](composition-engine-operating.md).
