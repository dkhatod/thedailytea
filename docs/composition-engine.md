# The composition engine as built

**TL;DR:** the curated composition engine as built: the run, the writer, the reader wire and its contracts.

| | |
|---|---|
| **Status** | Current (2 December 2026). Describes the code on this branch, not the plan. |
| **Audience** | Contributors, reviewers, designers, and anyone who reads the paper and asks why it looks the way it does. |
| **Source of truth for** | The stages the curated engine runs, in order; what each stage decides and refuses; the contracts between the stages; the style as data; the `PagePlan` and the reader that draws it. |

The design lives in [`curated-edition-design.md`](curated-edition-design.md) and the page rules in
[`curated-edition-page-kit.md`](curated-edition-page-kit.md). The style author's guide is
[`style-authoring.md`](style-authoring.md). This file answers a different question: **what does the
code do now**.

One engine composes a paper. `backend/app/curated/` composes it as **one page plan per frame**, drawn
by the reader. The older `backend/app/composition/` pipeline and the legacy engine are deleted
together with their stored editions; there is no second engine and no stored edition the reader
cannot render.

## The one law

> The material offers; the layout asks; one negotiation chooses by measured fit. When nothing fits,
> the layout changes, never the material by force. Every choice states `{kind, code, params}` and
> names its parameter.

Three consequences hold everywhere below:

- **Choices are data.** A number a designer would tune is a style row (the `styles/magazine/*.json`
  fragments), not a Python constant. The contact sheet's row floor is `WallSpec.row_floor_share`
  (`contracts/wall_spec.py::WallSpec`, default 0.62); the reader's 700 px frame breakpoint is still
  code until the frame-selection contract lands.
- **Every choice states its reason.** `Reason` is `{kind, code, params}`
  (`backend/app/curated/contracts/common.py:116`); the sentence a reader sees is a style label.
- **The page plan is measured.** Every line is broken by the composer, so the reader draws what the
  plan states and measures nothing (`backend/app/curated/contracts/page_plan.py:1`).

## The words this file uses

| Word | What it means here |
|---|---|
| **edition** | One day's paper. The paper numbers and dates it; the engine does not. |
| **frame** | One device's page geometry: A4 (794 × 1123 px, two columns) and phone (346 × 844 px, one column). One plan per frame. |
| **style** | The JSON fragments in `styles/__init__.py::STYLE_PARTS` (15 fragments plus one token sheet here) the engine obeys. A designer writes it, and the engine follows it wherever a row exists. |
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
| 2 | Editorial plan | `backend/app/curated/editor/__init__.py::edit`, `editor/edition_plan.py::make_plan` | The lead, the features with their mode, the pairings, the rundown, what is still to come, the extent, the ledger. |
| 3 | Plan set | `backend/app/curated/editor/edition_plan.py::make_plan` | The incumbent plan and every admissible form and lead of the day, as variants. |
| 4 | Scale walk | `flow.book.compose` (`flow/book.py::compose`) | At every `style.fit.scale_steps` value: which arrangement of each desk prints, which form owns which page, and the scale the edition keeps. |
| 5 | Sections | `flow.edition_sections.build` (`flow/edition_sections.py::build`) | A section's heads, its stream of items, its notices and notes. |
| 6 | Pour | `flow/pour/pour.py::pour` | Which column and page every part lands on; the page's slack. |
| 7 | Desks | `flow.deskflow.build_desks` (`flow/deskflow.py::build_desks`) | Which desks this day prints, in the reader's order, each printed once. |
| 8 | Desk forms and recipes | `flow.desk_forms.desk_forms` (`flow/desk_forms.py::desk_forms`), `flow.desk_compositions.chosen_compositions` (`flow/desk_compositions.py::chosen_compositions`) | Which of a desk's candidate page compositions prints, how many pages it takes, and why the others did not. |
| 9 | Exhibits | `flow.section_exhibits.stage_exhibits` (`flow/section_exhibits.py::stage_exhibits`) | Which suite (three pictured items by one creator or series) is staged as one plate inside its desk. |
| 10 | Front | `furniture.cover.cover_page` (`flow/furniture/cover.py::cover_page`), `furniture.contents.contents_pages` (`flow/furniture/contents.py::contents_pages`) | The cover's family and casting, the contents' rows, numbers, minutes and weight band. |
| 11 | Body forms | `flow.composition.render_composition` (`flow/composition.py::render_composition`), `flow.form_compose.RecipePass` (`flow/form_compose.py`), `flow.compile_form_marks.apply_form_marks` (`flow/compile_form_marks.py`) | A routed form's pages, its marks and its look, over the pages the incumbent already owns. |
| 12 | Continuation | `flow.continuation.with_continuation` (`flow/continuation.py::with_continuation`) | The "continued on page N" rows and the reads that carry over. |
| 13 | Page end | `flow/pages/page_end_mark.py::mark_cut_stories`, `flow/pages/page_end.py::fill_last_page` | The end mark a cut story closes on, and the one offer that fills the hole below it. |
| 14 | More and the close | `flow.more_entries.collect_more` (`flow/more_entries.py::collect_more`), `furniture.more.more_pages` (`flow/furniture/more.py::more_pages`), `furniture.closing.close` | What the back page names, what it refuses with a reason, and how the edition ends. |
| 15 | Colophon | `flow.book._with_colophon` (`flow/book_furniture.py::_with_colophon`), `furniture/colophon.py` | The paper's making-of page: the numbers it printed, the accents, the inks, the charts. |
| 16 | Ground, folios, ledger | `flow/ground.py::printed_paper`, `flow/pages/page_names.py::align_folios`, `flow/plan_assemble.py::page_plan` | Each page's stock and palette, every folio number, the final `PagePlan`. |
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
(`editor/edition_plan.py:595`). The book then composes each candidate at every scale step:

- `compose` walks `style.fit.scale_steps` (`flow/book.py:71-96`), composes one candidate at one step
  through `_compose_at` (`flow/book.py:324`), and keeps the cheapest edition by `_cost`
  (`flow/settle/arrangement_cost.py:25`): the paper's own change, its pages, the room it leaves and the room
  the end panel needs, weighted by the style. A strictly cheaper step has to beat the incumbent;
  `scale_step` records the winner on the plan.
- Per desk the walk asks `arrange.walked` (`flow/settle/arrange.py:129`) for its arrangement and
  `flow.candidate_walk.rank` (`flow/candidate_walk.py:315`) for the ranked candidates. The judge is the critic's
  rhythm score plus the art-direction findings; without a judge the cheapest arrangement wins.
- **The template family composes only where it can change the page.** `flow/template_offers.py::template_offers`
  probes desks with `filler_for`/`opens` (0–90 % body band) and offers names other than the first fit;
  `arrange.walked` calls `candidate_walk.templates` only for a non-empty map. `templates_for(seed)` counts
  once in `layout.candidate_budget` (axis trials stay 10/issue); desks state `page.template`
  (ADR-0088 amendment 38, reopened 19 December 2026).
- `settle_winner` (`flow/compose_settle.py:36`) settles the ledger of the winning arrangement and
  recomposes it **pinned** at the step it was drawn at (`flow/book.py:214`). The search's reasons ride
  along, so a settling pass never prints a paper without its record.

A frame is composed on its own: the phone is a second plan, not a scale of the sheet
(`services/curated_compose.py:285-300`). The **first frame decides the words**: it prints each cut
story's end, and every later frame lays those same words out over the pages they take
(`compose_plans`, `cut_ends`; rulings D128/D134).

## 4. The pour

`pour` is the port of `flow.js`'s `place()` (`flow/pour/pour.py:1-9`): a section's head stays whole except
an oversized lead; its stream fills the first column to the foot, then the second, then the first
column of the next page; where a stream ends its columns are made level; a rule separates two sections
on one page. The page kit §7.2 gives the procedure and §7.5 the five moves that close a short page;
the numbers come from the style. The pour chooses no size.

`build` turns the plan into sections in reading order (`flow/edition_sections.py:1-12`): notices are arranged
before they are placed, notes are numbered through the edition in page order, and a paired item prints
as one line after the feature it belongs to.

## 5. Desks

`build_desks` walks the paper's desks (`flow/deskflow.py:1-14`). A desk prints once, in the reader's
order, every day. A busy day gives a desk more room; it never moves the desk. A desk with nothing new
prints one line in the contents and no page.

`desk_page` (`flow/desk_format.py:98`) answers the page a desk starts on — the first page any of its items
prints on — and `flow/book.desk_pages` (`flow/book.py:610`) reads it, so the contents, the cover's
digest and the desk's own front cannot disagree.

No module names a desk. A desk's format is data: the block that prints its row, the block that prints
its group head, the words it prints (`styles/magazine/desks.json`; ADR-0088 amendment 35).

## 6. Desk forms and page compositions

A desk row states **candidate page compositions** (`contracts/desk_records.py` `DeskComposition`):
each names the procedure that draws it, the typed facts it needs, the count band it holds and a
preference. `offers_of` reads what the night holds (`flow/desk_offers.py:45`);
`chosen_compositions` (`flow/desk_compositions.py:95`) picks the highest-preference candidate whose needs hold and whose shape
fits, and states why every other candidate did not (`chosen`, `needs_unmet`, `recent` — ADR-0114 §2).

`desk_forms` (`flow/desk_forms.py:1-30`) then:

1. asks the book which compositions the desk's pages print;
2. counts the pages they ask for against the desk's `page_cap` — a composition the budget cannot reach
   is not placed and states `desk.form_unplaced`;
3. gives every page to a composition, renumbering everything after it so `PagePlan`'s rule (numbers
   run 1..N) holds;
4. draws the composition in page space, over the desk's own folio and running head, with the desk's
   own form marks; a procedure that draws nothing (a plate with no form direction states
   `plate.unavailable`) keeps the desk's own page and states its reasons, an inserted blank page with
   no content is dropped, and no desk page prints as letterhead only.

Form routes state the same law for a route's **bands**: `contracts/form_route.py` `RungSpec`, and
`flow/composition.py` is its chooser.

A section row may also state **page parts** (`contracts/page_parts.py`, `flow/desk_parts.py`):
boxes of style primitives any section, subsection or custom section declares with data alone.
After the pour and the desk forms, `flow/desk_parts.py::apply` draws each part on the pages
that section owns, bound to the page's own items whose typed facts resolve every slot the part
names (distinct answers in print order, so repeated episodes of one show print one spine); a
printed part states `page.part` and an unmatched part stays silent. No line names a desk.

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
(`flow/pages/page_end_mark.py:47`).

`fill_last_page` then fills the hole the paper leaves, in the owner's order (`flow/pages/page_end.py:213`):
**a hole is a page whose run has ended, whether or not it printed an end mark**. `flow/pages/page_end_hole.py`
owns that predicate so the ladder is not written twice:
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
(`flow/pages/page_air.py`, `page.slack_max_share` of the sheet, `unstated_air`) — never silence.
The order: balance the read's last spread; close it (the mark, then the
coda); the article's own picture when the page still keeps too much air; the "From More" band within
the edition's ration, offered from the paper's real More rows and that desk's own remainders
(`flow/band_rows.py`, `unprinted_pool`); designed air, stated as the choice it is
(`mark: none` on a page whose run ended without one). Only “From More” gap bands are allowed as
body previews in this PR (ADR-0101 amendment 01; ADR-0102 amendment 01). A promoted band is body
placement, not a second home: taking a story strips its More row from More's primitives, `rids` and
`refs` (a remaining reference repoints to the band's page), and More's counts, cue and ending
reconcile on the post-promotion residual. Every offer or refusal leaves a `page_end.*` reason
naming the fact that decided it.

## 11. More and the close

Governing contract for #129
(owner final ballot, 20 December 2026). In each frame every eligible new item has exactly one
primary home — the selected body, including a promoted band, or More. More is the unbounded,
measured residual, not a duplicate-all index or a cap-limited choice; continuations,
cross-references, indexes and continuation rows are typed references and explicit labelled
pointers, not second homes or extra selections, and no cross-source story/event synthesis is in
this PR.

`collect_more` (`flow/more_entries.py::collect_more`) reads the plan and the ids the body actually
printed, makes one immutable residual set (desk in edition order, then source, then stably), and
continues by measured capacity until the residual is exhausted; a finite page continues onto
another, no eligible row is dropped for a count cap, and no empty tail page is left. Old terminal
caps and `more.curated_out` causes are retired as omission rules and are not retained for
decoding older editions or reasons. Source headings organise rows but never replace them
with a count; every residual item is an individually identifiable, openable row, and same-series
episodes/versions carry a visible discriminator from supported facts (never deduplicated by title).
More's counts, headings, foot cue and one ending are reconciled after band promotions, and the back
is uncharged in the sitting (ADR-0101 §6).

`more_pages` draws that set. When the back page exists, the ending (the mark and the goodbye) travels
to its last page (`furniture.more.move_close`, `:641`); otherwise `furniture.closing.close` closes the
last body page. The colophon is appended once, after the arrangement search has chosen its paper
(`flow/book_furniture.py::_with_colophon`).

One row is one list line, so its title takes at most `more.row.title_max_lines` (4) lines. A title
that needs more prints the most words that keep the cap, then an ellipsis, reported by the critic
as `fitted.ellipsis` and printed by the colophon as **TITLES CUT**. This retained measured cap is
a layout constraint on a row, not an omission rule; implementation is in `flow/more_entries.py`
and `flow/furniture/more.py`, with evidence obligations in amendment 01.

## 12. The ledger, the reasons and the critic

The editorial plan owns a ledger of every number the paper prints (`contracts/editorial.py`). The book
adds the figures its own pages measured (`ledger_with`), the colophon's figures join it additively, and
`flow/plan_assemble.py` stamps the numbers a page's text actually prints back into the plan. A page's count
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
| The sheet | `frontend/src/lib/reader/Sheet.svelte` | Every stored edition draws its plan page through `CuratedPage`; a local sample fixture without a plan falls back to `PlacedSheet`. |
| The state | `frontend/src/lib/reader/state.svelte.ts` | Which frame, which page, the camera, and the plan read. |
| The overlay | `frontend/src/lib/reader/ReaderModalArticle.svelte` → `ArticleReader.svelte` | The article a reader opens from the page. |

**The frame split.** The reader asks for one frame from one url: `width < 700` asks for `phone`, else
`a4` (`frontend/src/lib/reader/state.svelte.ts:843`). The plan is not inlined; the edition payload
carries only its url (`frontend/src/lib/server/editions.ts:162`), which is
`/api/editions/<id>/plan/a4`. A phone request that answers 404 falls back to the A4 plan with a stated
notice, and the A4 plan is also read for print (`state.svelte.ts:860-880`). The 700 px breakpoint is a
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
  (`backend/app/api/v1/edition_plan.py::get_edition_plan`). A plan stored before a field was removed still carries
  that field; re-validating it through today's model would turn a readable edition into a 500 (the
  route's comment cites the dev paper's No. 5: a removed `hard_edge` on 477 primitives). The reader
  draws what it knows and ignores the rest.
- **The read is scoped.** The plan read takes `user_id`; another reader's edition has no plan and
  answers 404, exactly as an unknown frame does (`services/edition_plans.py:17`).
- **The browser never calls FastAPI.** The SvelteKit route reads the internal API as the signed-in
  reader and returns the plan gzipped (`frontend/src/routes/api/editions/[id]/plan/[frame]/+server.ts`).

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
- **Wall rows.** A desk's `wall` row (`contracts/wall_spec.py::WallSpec`) owns the wall's typed numbers.
  `flow/wall.py::wall` passes `row_floor_share` through both `_board` passes into `flow/contact_sheet.py::_sheet`,
  where a squeezed row below the share goes to the band at the foot; `size_floor` remains the separate
  dominance floor.
- **Forms and recipes.** A form route names predicates, rungs and a `FormRecipe` that states page
  ownership, bounds, predicates and the crop rule's target (`contracts/form_recipe.py:1-8`). Effects
  are recipes too: a closed stamp vocabulary and constant field writes, and a block that names an
  effect no recipe ships refuses to load (`contracts/effect_recipe.py:1-16`; `effects.json`).
- **Page parts.** A section row states `page_parts`: boxes of style primitives drawn on the
  pages it owns (Watching's two-margin native spine; any custom section or subsection with data
  alone). The mechanism lives in `flow/desk_parts.py`; its slots are the block slots
  (`{entry.native}`, `{entry.series}`, `{route.desk}`, …).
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

## Time and the press clock

The scheduler and worker take one UTC instant from `app.services.clock` per tick,
with `app.core.scheduler_policy` owning the configurable lead (15 minutes by default)
and grace floor (5 minutes; on-time is `now - slot <= max(lead, floor)`, one second
past is catch-up). One ingest+compose pair serves a slot, missed slots catch up once,
`next_compose_at` is strictly after `max(slot, now)`, and a manual compose never moves
it. The paper schedule's timezone snapshot is authoritative: a scheduled or catch-up
edition stores the intended slot's paper-local day as `local_date`, a manual edition
stores the paper-local compose day, and `composed_at` remains the actual print
instant. Retry by publication key never rewrites those facts; a malformed stored zone
is typed unavailable rather than UTC. The wire and observation fields are owned by
`docs/data-model.md` §5 and `docs/auth-and-api.md` §4.

## How to check this document

Every claim above is a `path:line` in the tree. The claims with a measurement behind them are
reproducible:

| Claim | Probe |
|---|---|
| The two land-gate test names | `grep -n 'parameter\|second_' harness-local/agent-workflow/land.sh` (lines 47-54) |
| A real night's `once` findings | `harness-local/cache/compose/*/day-2026-12-02*.json` → `critic.frames.a4.by_rule.once` |
| The shipped floors | `python -c "import json;print(json.load(open('backend/app/curated/styles/magazine/tokens.json'))['space'])"` |
| The plan route serves the row unchanged | `backend/app/api/v1/edition_plan.py::get_edition_plan` |
| The frame split | `frontend/src/lib/reader/state.svelte.ts:843` |

The engine's known gaps, its deliberate omissions and the red tests on this tip are in
[`composition-engine-gaps.md`](composition-engine-gaps.md). The commands a person runs to see a paper
are in [`composition-engine-operating.md`](composition-engine-operating.md).
