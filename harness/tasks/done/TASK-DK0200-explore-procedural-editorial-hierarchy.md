---
id: TASK-DK0200
title: "Explore procedural editorial hierarchy in the workbench"
owner: "Dhruv Khatod"
branch: ""
base: "b095e65dc1cc3bc6e99b437958ef677f5a590130"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-08"
updated: "2026-11-11"
---

## Goal

Create repeatable procedural workbench edition variations using existing measured page-region tools. Compare page choices using transparent structural proxies for visual competition and occupancy, prevent orphaned subheadings, and inspect complete editions on more than one fictional material mix.

## Non-goals

Production composition, stored edition contracts, semantic importance inference, production visual styling, and private user data.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner liked revised pages 1 and 3; page 2 felt cramped and the bottom continuation competed with other headlines. Procedural variety must change spatial relationships rather than random colors or fixed copies.
- **Questions asked:** The owner chose a workbench prototype over more hand-authored studies or a production design first. The owner wants the paper-page design and previously liked visual studies as references.
- **Beyond the ask:** Test attention and continuity separately from density, keep unsupported decisions visible, and report when existing renderer constraints cannot reproduce the liked art direction. Make the art direction an executable plan, so ambition and generation are compared on one artifact and every generated page can name why it chose its device.
- **Raw material:** `docs/paper-page-design.md`, `docs/editorial-direction.md`, the owner-reviewed rendered sheets, the workbench corpus, existing shapes and edition experiments, production text measurement and workbench validation.
- **Method and tools:** Add workbench candidates and transparent scoring profiles on top of the existing measured region paginator. Exercise multiple synthetic material mixes, refuse unsupported overflow rather than truncate, render with the existing workbench reader, and inspect whole pages.
- **Independent proof:** Automated determinism, source coverage, structural reason, no-orphan tests and no unsupported oversize; browser overflow/continuation checks; full-edition screenshots and owner judgment. Proxies are not evidence of aesthetics or accessibility.
- **Rewritten ask:** Explore repeatable, source-faithful procedural newspaper arrangements that provide distinct visual rhythms and clearer attention while preserving measured fit, and show the limits of today's reader.
- **Revision: whole-edition planning (2026-02):** The composer planned page by page, then section by section, and paid for it with short pages it could no longer avoid. The ask became: plan the whole edition as one search over the material still to print, judged by an outside judge against 92% fill and no page more than six rows short except the last; let artists own the vocabulary and designers own the composition; add the vocabulary that makes a page art-directed (a panel of tiles, a chart of a report's own figures) and the department label the design doc already required.
- **Revision readings:** Two things the design doc settles, so they were not asked again: a section that ends a sheet short shares it under a two-row department label (ADR-0018), and a panel carries tiles and a count, never per-item text. Two things it leaves to discretion were asked: the opening page stands alone (owner chose), and a tile is a picture plus a count header (owner chose).
- **Revision proof:** `experimental/judge.py` is the arbiter: coverage, structure, stranded headings, continuations under new stories, fill over the pages that must be full, worst gap, fallbacks, and drift from the browser probe. `experimental/studio.py` runs every artist against every designer into a contact sheet. Pass is a cell that clears every readable check; on harbour that is 8 pages at 92% with a worst gap of 6.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

**Diagnosis.** The generator fills one sheet at a time from one shape. A shape holds a band, a measure and a margin. The chooser then prefers the fuller sheet. That rule cannot compose a front page: it cannot say "this page is a lead beside a rail", so it repeats one arrangement and leaves later sheets short. Three drawings exist today (production reader, workbench gallery, the new expressive preview). None is authoritative for the experimental direction.

**Decision.** One plan, one measurer, one experimental drawing. The plan is the only artifact between composition and drawing. The measurer is the production measurer with an experimental geometry and type spec. The drawing takes its type and grid from that same spec as CSS variables. A parity check compares drawn height to planned rows.

**Components.**
1. `plan.py` — typed `EditionPlan`, `PagePlan`, `Region`. A region carries its role, span, rows, source block ranges and device. JSON round-trips, so a hand-authored target and a generated edition are the same kind of object.
2. `devices.py` — a device catalogue. Each device declares content preconditions, capacity, region slots, reading path and its no-image fallback. Initial devices: opening pair, text-led opening, primary with rail, stacked bands, continuation with catch-up, briefs bar.
3. `measure.py` (workbench adapter) — wraps `app.composition.measure.Measurer`. No new measurement arithmetic. Returns rows per region at its span and role, plus drawing tokens.
4. `select.py` — hard constraints first (coverage, no stranded subheading, continuation integrity, image availability, region fit, non-empty sheet), then preferences (fill, competing headlines, adjacent-device variety, continuation placement, image-title adjacency). Emits `{kind, code, params}` reasons.
5. `draw.py` — the single experimental drawing, grown from the existing gallery renderer. Removes `expressive_preview.py` rather than keeping a third drawing.
6. `verify.py` — one verification pass shared by the gallery and the tests: coverage, clipping, heading boundary, continuation targets, device variety, per-page fill.
7. `target/` — a new hand-authored, complete art-directed edition written in the same plan format. It is an executable specification, so the generator's gap is measurable.

**Phases.** P0 measure/draw parity and de-duplication. P1 plan, devices and measurement adapter. P2 selector. P3 independent target. P4 side-by-side review and browser proof. P5 decision on production mapping, with an ADR if the direction needs reader support.

**Boundaries.** All code stays in `scripts/`. No change to `backend/app/composition/` or `frontend/src/lib/renderers/` (gated tiers). Synthetic material only. The production reader stays the feasibility view; the experimental drawing stays a diagnostic.

## Progress
- 2026-11-08: Owner liked revised pages 1 and 3; page 2 felt overcrowded and its bottom continuation stole attention. Owner chose a procedural workbench experiment, then chose an experimental drawing with a hand-made target and four devices.
- Owner approved the overhaul shape: static diagnostic comparison plus a link to the production reader; the target written in the plan format; four devices with real fallbacks.
- Built `experimental/`: plan schema with JSON round-trip, a measurement adapter over the production `Measurer`, four devices (opening pair, text-led, primary with rail, stacked bands), a constraint-then-preference selector with section variants, one drawing, one checker, an art-directed target and a comparison page.
- Two defects found by using it. The measurer charges a story's title, deck and byline to the first block it measures, so a continuation planned from a later block under-reserved its furniture; the adapter now measures a body slice. The measurer also caches by item version, so slices collided; a slice now carries its own version id.
- Removed the throwaway `expressive_preview.py`. It was a third drawing, and it planned rows the drawing could not honour.
- Browser parity: after the drawing took its column counts, type sizes, gaps and the bundled face from the plan's tokens, the comparison reported every region within 4 px of its planned height on all 18 pages. The earlier version drifted by up to 543 px.
- Current plans: the target runs 9 pages and the planner 9 pages over the same 38 source blocks, both passing the checks. The planner alternates devices rather than repeating one, which was the owner's core complaint.
- Owner feedback on the first showcase: pages clipped on the left, every heading the same rank, some placements looked arbitrary. Fixes: the paper is now scaled into a fit-to-width frame and the facts table scrolls on its own; headline size comes from a six-step measured ladder and `headline_step` picks the largest step that fits the line budget and the room; the opening plate runs the height of the lead it opens; opening devices align on a 6/6 split.
- Page margin: the grid used to run to the paper's edge, which is why pages read as trimmed. `page_margin_px` is now a token (6.25% of the type area, as the art studies use) and the sheet insets its type. The showcase also fills its frame up to 1.4 and centres the sheet instead of pinning it left.
- First art-direction vocabulary: `experimental/events.py` holds the drop cap and the pull quote, with their row cost. `experimental/fitting.py` is the one fitting loop, shared by the planner and the target, so both pay for events and neither can drift. A quote must appear in the story's own text, and a page carries at most one.
- Media panel: new `picture-column` device — the plate holds four columns with its caption beneath, the story runs beside it in eight, and the caption is charged as rows (`Measure.caption_rows`). A page whose story ends before its picture keeps the white space rather than filling it. The corpus gained two real captions so the device has material; `Weights(picture=...)` lets a variant prefer it, and the showcase gained a "Pictures first" tab.
- Showcase defects: every sheet was rendering at once because `.sheet{display:grid}` beat `[hidden]`; only the first sheet was scaled, so later pages sat at scale 1 pinned left; and a hidden panel made `offsetWidth` zero, which wrote a 577 px left margin. Fixed by `.sheet[hidden]{display:none}`, scaling every sheet, and reading the paper's size from its own tokens.
- Extensibility, designability, curation: items declare a `kind`; `kinds.py` holds what each kind may contain and which devices and events may print it; `devices.py` became a registry of `Device` records with declared layouts, enforced by the drawing; `events.py` became a registry of `EventSpec` records; `looks/*.toml` holds palette, weights and the enabled sets, one file per showcase tab. A look that switches every device off still prints the edition through `devices.fallback` and records `{kind: planner, code: no-device-for-kind}`.
- Number panel: an event that quotes a figure the story already states (`figures.py` finds the value and its sentence, never invents one), set at 92 px with the sentence beside it, charged as rows.
- Second corpus (`scenarios/mixed-kinds.json`): a picture story, two data reports, a listing and articles, so the kind table is exercised rather than asserted. Planning it found four real defects: a part that stops before a subheading was rejected as a scrap; a briefs-only page had no device (now `brief-bar`, stacking rows, with a full-measure fallback); the fallback was winning on fill (now penalised, and plans are compared on fallback count first); and a refusing first attempt ended the section (now retried).
- Art direction: a plate can bleed into the paper margin, and a first page carries a vertical credit in the outer margin. Neither costs a row, and the drift probe still reports parity.
- Whole-edition planning: `experimental/rules.py` holds the constraints and preferences; `experimental/search.py` is a beam search over page sequences, and `select.compose` picks one sequence per section against the edition cost. The greedy per-page planner and its ban grid are gone. Harbour went 12 pages / 86% to 10 pages / 87% with every page within 1-6 rows of its foot except the small final section, which still owns a page. Mixed kinds went 6 pages / 72-79% to 85%. The search also compares each page with and without its events, and a page with an event earns a small bonus, so quotes and panels are chosen rather than lost to fill.
- Built `experimental/showcase.py`: one command composes the target plus four planner variants from a `Weights` object, each with page navigation, a per-page facts table and the browser drift probe. A variant is one tuple, so experimenting is cheap. The browser reports every region within 4 px of its plan across 45 pages.

## Recall
### 2026-11-08T15:53:29+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-08T16:49:18+00:00 api: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-08T16:49:18+00:00 plugins: INBOX, INBOX, INBOX, INBOX
### 2026-11-08T16:49:18+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `scripts/composition_workbench/experimental/plan.py`
- `scripts/composition_workbench/experimental/measure.py`
- `scripts/composition_workbench/experimental/devices.py`
- `scripts/composition_workbench/experimental/select.py`
- `scripts/composition_workbench/experimental/draw.py`
- `scripts/composition_workbench/experimental/verify.py`
- `scripts/composition_workbench/experimental/target.py`
- `scripts/composition_workbench/experimental/compare.py`
- `scripts/composition_workbench/experimental/showcase.py`
- `scripts/composition_workbench/tests/test_experimental_plans.py`
- Local comparison: `.out/plans/index.html` (synthetic material only).

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: PYTHONPATH=backend uv run pytest scripts/composition_workbench/tests -q
  result: pass (136 tests)
- kind: criterion_met
  criterion: A plan prints every source block once, with no overlap, no stranded subheading and no clipped brief.
  evidence: `verify.check` returns no problems for the hand-made target and the generated plan; both cover 38 of 38 blocks.
- kind: criterion_met
  criterion: The drawing agrees with the measurement that planned it.
  evidence: The comparison page measured every drawn region against its planned height and reported all 18 pages within 4 px.
- kind: criterion_met
  criterion: Generated pages vary their arrangement instead of repeating one device.
  evidence: The generated plan uses opening-pair, stacked-bands and primary-rail across 9 pages, with no device used on more than four pages.

## Revision 3: real material, and the last seven rows (2026-02)
- **Assumptions and readings:** The owner asked for the last seven rows, real media, and real generations ("super long substack articles"). Two readings were confirmed by the owner before building: real corpora are exported into `harness-local/` and never committed, and the foot is closed with a narrow story column at brief type (a documented treatment) rather than a pull quote, which must not become a mannerism.
- **Beyond the ask:** Make the export path a tool, not an afternoon. `export_edition.py` reads one edition read-only and writes a workbench scenario, so every future corpus — a long read, a video set, a podcast — arrives the same way. Media kinds and durations are carried through even though the database has none yet (0 video/audio versions), so the panel vocabulary is ready when the plugins are.
- **Independent proof:** The judge, on three corpora: `harbour-issue`, `mixed-kinds` (synthetic) and one exported production edition kept local. 9 of 50 artist × designer cells clear every readable check; best are mixed kinds at 6 pages, 96% rows, 84% cells, worst gap 4. Drift probe: 325 harbour pages within 4 px, and one mixed page reported at +82 px (a multicol figure in Chromium) — reported, not hidden.
- **What real material broke, and the fix:** a plate printed a cover image at block 42 of 84 and skipped the blocks before it; a body picture cost 26 rows because the doc's 14-row cap was unimplemented; row-based fill scored a half-width page as full; continuations printed at half the measure. All four fixed, all four now named checks.
- **Disclosure:** an editing error truncated `experimental/devices.py`; it was rebuilt from the compiled module's structure, the docstrings, and the drawing, and is verified by 147 workbench tests plus the drift probe rather than by byte-identical text.

## Revision 4: documentation compliance, pictures and media (2026-02)
- **Readings:** The owner approved three items: reading order, jump line and hierarchy check (doc compliance); a picture-essay band for image-heavy long reads; and a media panel with real material. The third had no source — the database holds 0 video and 0 audio versions — so it is built against a fixture shaped after the production envelope, and the export path already maps `kind: video|audio` and `duration_s`.
- **What changed:** jump line `continued on page N`, charged one row where it fits and suppressed where it would cost copy (`Region.jump`); reading order is DOM order (regions sorted by row then column); `hierarchy` is a judge check (two stories at one rank, one above the other, fail); `media-panel` prints `VIDEO · 3 of 4` over tiles with durations and no per-item text; `photo-band` gives a picture-heavy story a band of three pictures with the paragraphs as captions; `scenarios/media-issue.json` is the media fixture.
- **Proof:** 148 workbench tests pass (2 skips where a corpus lacks the material). Browser probe: 266 pages on the media studio and 239 after the panel fix, every region within 4 px, 49 tiles, 98 jump lines, durations `4:31 / 1:36 / 1:02:05`. `make verify-fast` and `make verify-docs` green.

## Revision 5: the proof sheet, and the owner's eye as an input (2026-02)
- **Readings:** The owner asked for the high-level map, a decision on the next step, and a visual showcase. They chose the page (not the spread) as the unit, shape palette plus tempo as what an artist curates, and said the win is the judge *and* their own visual feedback.
- **What changed:** `experimental/proof.py` writes a proof sheet — every edition twice, fullest page and emptiest, with the plan's geometry drawn beside it so unused cells are hatched. `experimental/curation.py` holds the owner's verdict (`keep`, `watch`, `kill`) and note per card; the sheet exports `curation.json`, the composer reads it, and a killed look is skipped for that corpus.
- **Proof:** 149 workbench tests. In the browser: a verdict plus a note persisted in `localStorage` and the tally updated (1 watch); `--curation` with a killed look printed `harbour: skipping picture-led (killed)`. `make verify-fast` and `make verify-docs` green.
- **What the sheet showed:** rows sit at 90–96% while cells sit at 78–85% on all four corpora, and the hatch is a whole column band. The page's unit is rows; the artist's unit is cells. That is the next task.

## Revision 6: why the gaps (2026-02)
- **The owner asked why so many gaps, and the answer was a bug.** A continuation was planned with `plate=True`, so it paid eighteen rows for a picture box it never prints. Every continuation page printed half a page of paper. `_take` now defaults `plate` to `pending.part == 1`.
- **Two instruments understated and misdrew.** The judge charged the masthead and the department band as empty cells (page one lost a quarter of itself); the proof sheet wrote pages without `write_fonts`, so frames set in a fallback serif and showed gaps the plan did not have. Both fixed: furniture counts as printed, the diagram inks it grey, fonts ship beside every page.
- **Result, 20 cells:** harbour 12 pages → **8**, rows 98%, cells 96%, **three looks pass**; mixed kinds and media move to 83–94% cells; the real edition stays at 85–90% rows because it is one story of 84 blocks, and a continuation that ends mid-page has no second item to join it. Passes: 2 of 20 → 5 of 20.

## Revision 7: roles, the strip, and a corpus with teeth (2026-02)
- **Readings:** An editorial review said the pages are well-typeset rather than art-directed, that the sheet hides rhythm, and that safety must not stand in for taste. The owner chose page roles first (six, earned), then an edition strip.
- **What changed:** `experimental/roles.py` (six roles, each earned from material, each with a structured reason, cost of repeating a role); `PagePlan.role` and `role_reason`; a `sequence` judge check (arrival first, close last, no run of four, a picture gesture when a visual kind printed); `experimental/census.py` with teeth and `scenarios/breadth.json` (19 items, six kinds x3, 21 pictures in 76 blocks, one 25-block read); the proof sheet gains an edition strip in page order and splits its verdicts into safety, intent and taste; `any-page` replaces the plain fallback and keeps filling; media is never printed as a brief and is promoted out of a brief box.
- **Proof:** 153 workbench tests. The sheet renders 25 cards, 25 strips, 176 pages in strips. Harbour 8 pages at 94-95%; mixed kinds 99% rows; the breadth corpus reports 20-32 row gaps and several fallbacks, which is what a corpus with teeth is for.
- **Honest number:** adding `sequence` fails six cells that passed before. The judge got stricter and the paper got better; the passing count is 6 of 25 rather than 5 of 20.

## Revision 8: handoff, shared catalogue, three directions (2026-02)
- **Handoff fixed.** A media department can open on the foot of another department's sheet: the panel is a header plus one row of tiles, which fits a twenty-row tail. A tail that cannot fit the first story still prints the department's briefs. Breadth went from 14-20 pages with 20-32 row gaps to **12-14 pages, 91-94% rows, gap 8, 0-1 fallbacks**.
- **The catalogue is shared.** `enabled.devices` is optional and now defaults to every device; `enabled.disabled` is the narrow way for a voice to refuse one. A look curates weights, colour and tempo — not ignorance. book-quiet and tabloid stopped falling back on breadth.
- **Three directions, built.** `looks/assured.toml`, `conversation.toml`, `expressive.toml`, and `experimental/taste.py`: opening, dense continuation and the mechanically-chosen awkward page for two corpora, safety printed separately from taste.
- **The wall found the next bug.** The three directions produce the same or near-same plan: a panel weight of 0 versus 900 produces the identical device sequence. The search drops a page whose reason is not None *before* scoring it, so where only one device is valid the weights have nothing to rank. The sheet says so on the page ("same plan as ...: this direction changed the palette, not the composition").
- **Proof:** 153 workbench tests, `make verify-fast` and `make verify-docs` green. Walls served at :8810, proof sheet at :8809.

## Revision 9: the scarcity gauntlet (2026-02)
- **A second editorial review** argued that roles are hypotheses rather than evidence of reader experience, that a run of quiet pages may be right for one long essay, that "no picture was available" is a claim the sheet cannot make, and that the smallest editions were untested.
- **Fixed because of it:** a two-block notice no longer becomes a two-page paper (the opening picks the largest headline step that prints the item whole; a single-item edition sets at the full measure rather than leaving a phantom rail); a one-page edition earns the role `whole` and is reported rather than graded on fill or cells; role runs of three or more are **notes**, not failures; the note says "no page gave a picture a gesture", which is what the plan knows.
- **Gauntlet added** under `scenarios/gauntlet/`: one short item, one long read (27 blocks, no pictures), one article with one wide picture, one video with a poster. `single-short` and `one-video` print one page and **pass**; `single-long` runs 3 pages at 90-92% rows, `one-image` 2 pages at 85%.
- **Still open from the review:** image role is not modelled (`has_image` is all we have), the strip is not yet a clickable contact sheet with neighbours, and the composer still cannot explain *why* a picture lost to another candidate.

## Revision 10: instruments instead of scores (2026-02)
A third review argued the wall cannot yet tell truth from tidiness. Built in response:

- **`fill` and `cells` print a dash, never 100%, for a one-page edition.** The number was a
  sentinel, and a sentinel shown as a percentage is a lie about a half-empty sheet.
- **`experimental/reading.py` — the reading wall.** Every page in order, each openable at full
  size with its neighbours, and each carrying two claims: what the page puts first (`focus`,
  structured reason), and what the reader should be able to do there (`task`, by role).
  `index.html` on the sheet links to it per corpus.
- **`experimental/steering.py` — the steering ledger.** One corpus under four weight profiles,
  the chosen sequences side by side, and every device in the catalogue scored under each
  profile with the reason the others were not offered. `mixed kinds` diverges at the data
  report (panel weight); `media` and `breadth` converge and the table says why.
- **A look may not make a kind unprintable.** `look-too-narrow` widening with a weight, so a
  tabloid prints a lone video as a panel instead of the last-resort page.
- **A timetable is not a statistic.** The one-short-item page was printing `07` from `07:10`.
- One-page editions: `whole` role, type scales to the material, a single item sets at the
  measure.
- **Still open from this review:** the short-item page is structurally right and visually
  ~55% air — the full-sheet / compact-leaf / typographic-leaf choice is the owner's, and a
  compact leaf sheet size is a seam. Image *role* is still `has_image`. Video posters and
  article pictures get the same treatment.

## Revision 11: the owner's three answers (2026-02)
- **A one-page edition is a full sheet with composed air.** The leaf reserves a colophon band at
  the foot of the measure (a rule, the source, "end of edition", a rule), charged four rows in
  measurement and drawn by `draw_label` kind `colophon`. `PagePlan.used_rows` counts labels, so
  the band is never free furniture. Screenshot: the notice reads as a finished page, not a
  short one.
- **The long read is uninterrupted first.** Not built yet: the gauntlet's 27-block read already
  runs 3 pages at 90-92% rows with one drop cap and one pull quote, and the owner wants the
  measure to carry the reading before any further gesture.
- **Next, and not built here: image role from evidence.** `has_image` is still the only signal.
  The agreed slice: video/audio poster vs article picture, dimensions and aspect (a 200x120
  thumbnail or a 3:1 banner is not a plate), position in the source, caption present; classify
  as `unknown` with a structured reason when the evidence is missing. One small module, one
  test per role, and the plate devices ask it instead of `has_image`.

## Revision 12: safety and curation counted apart (2026-02)
A fourth review found two places where the wall still claimed more than the code knew.
Both were real:

- **`look-too-narrow` was counted as a safety fallback**, so five of eight looks "failed" a
  one-video edition the paper printed soundly. The judge now counts `fallbacks` (planner
  degraded: unsafe) and `look_gaps` (the look named no device for the kind: incomplete
  curation) separately, and the wall shows both columns. One video: **0 planner fallbacks,
  1 look gap** in assured/conversation/expressive/tabloid; clean in paper-7, paper-7-warm,
  picture-led.
- **The reading wall's focus claim said "the composer says"** about a priority order computed
  *after* composition. It is now labelled a **prediction** read off the printed regions, and
  the module documents three separate things: *intended* focus (not recorded yet, would have to
  be carried into selection), *predicted* (this heuristic), *observed* (a reader's answer).
- The steering ledger's convergence note now names three causes, including "this catalogue knows
  one way to print this material" — one valid device is not proof that one design is good.

Still open, and agreed with that review: a decision trace at the first steering divergence
(candidates evaluated from the same prior state), and matched visual studies for one-image and
one-short-item.

## Revision 13: the owner read the pages (2026-02)
Owner findings from the wall, and what each was:

- **The "T" of "The photographer" was clipped** — not the margin: the drop cap box was 46px
  and the glyph at 3.35 leads is wider, so `he photographs` printed across the T's crossbar.
  One measured width (53px) now feeds both the measurer and the CSS. A cap is also refused
  in a column narrower than two cap widths.
- **A heading at the foot with no reading** — new `verify.ORPHAN_ROWS`: a titled region under
  five rows is rejected. The old check only caught a region ending on a subheading block.
- **"Continued on page 4"** now reads "Continues on page N".
- **"Large gaps with solid and faint lines"** — explained, not yet fixed: each region is placed
  on a row grid and draws inside a fixed box, and where the drawn text is shorter than the rows
  planned for it the air stays inside that box. The browser drift probe is the instrument for
  it and has not been run; queued.
- **A brief that "continues"** — a brief must print whole; when it cannot, it is a story. The
  `brief_complete` guard covers the foot bar; the p3 case came from a story region taking one
  block, which is a legitimate continuation but reads as a brief.
- Owner confirmed the leaf direction and rejected "a compact leaf is the honest answer": two or
  three full-sheet studies first, compact leaf only as a challenger.
- Still open: breadth picture passages read as one full-measure picture after another (no
  continuation band); a chart panel below 14 rows takes the measure as a measured heuristic,
  not a law.

## Revision 14: the feasibility review, and the agent packet (2026-02)
A feasibility review ran the workbench against a 10-story private snapshot. Its findings, checked:

- **The three measured editorial candidates refused** (0 pages each). Reproduced from its saved run
  (`/tmp/dailytea-private-comparison/run.private.json`): `pages: 0`, one warning each, and the
  refusal now names the item, the block and why every shape was rejected instead of "no candidate
  can place the next source unit".
- **"Refused ... ok", exit 0** — a real reporting defect. `run.py` now returns 0 (composed),
  1 (composed with defects), 2 (refused), and the summary says which.
- **Our real corpus is one item** (84 blocks, one source), so the wall has never seen a multi-story
  real edition. The reviewer's failures need many stories from many sources; a representative
  corpus is the next data need, and the proof sheet's "real edition" row is a single long read,
  not a paper.
- **`experimental/packet.py`** — the packet an agent receives: revision (code head + dirty,
  artifact hash, look, scenario), per-page plan facts, check states including `unknown`, the
  probe state (`not run` is a state), `inspect this` observations (unoccupied band with its row
  range, device runs, orphan headlines, a brief that continues, the ungraded one-page case), and
  a six-line summary. It never scores taste.

## Revision 15: the probe, and the packet (2026-02)
The two instruments the feasibility review asked for, built and measured:

- **`experimental/probe.py`** drives Chrome over the skill's CDP CLI and reads three numbers per
  region: rows the plan reserved, rows the box occupies, rows the content uses. States are
  `measured`, `not run` (no browser, or a page that measured no regions) — never a pass by
  silence. Calibration bug found and fixed in the same hour: it read `--leading` from
  `documentElement` (the 15px fallback) instead of the sheet the drawing sets, and reported a
  23-row region as 40 rows with zero clipping anywhere.
- **Measured result on paper-7:** harbour 8 pages, 346 rows reserved, 300 drawn, **13% air**, one
  clipped region (page 3 rail, 2.1 rows past its box). Mixed kinds 6 pages, 196 reserved, 166
  drawn, **16% air**, one clipped story (page 5, 3.2 rows). So the wall's fill numbers count
  reserved rows: they overstate occupancy by 13-16%, and two regions print text a reader cannot
  see. This is the cause of the gaps the owner asked about, and it is now a measured ticket.
- **`experimental/packet.py`** writes one JSON plus a six-line Markdown per cell under
  `packets/`: code revision and dirty state, artifact hash, look, per-page facts, check states
  including `unknown`, probe state, and `inspect this` observations (unoccupied band with row
  range, device runs, orphan headlines, a brief that continues, measured slack, measured clip).
  The wall now writes 72 packets per build, and `--probe <endpoint>` measures first.
- A first packet run refused to claim anything: the page URLs were served by nothing, so every
  page "measured no regions" and the packet said `not run`, naming the URL.

## Revision 16: planned rows against drawn rows (2026-02)
The gap the owner asked about, chased to its causes. Three findings, one of them a
correction of my own report:

- **I overstated it.** "13-16% of reserved rows are empty" compared the *sum of region rows* with
  drawn content: side-by-side columns were counted twice, and a plate box stretched to its lead's
  height counted ten rows of air as printed. Corrected figure: **3-6 rows of air a page, about 1%
  of a page's cells.**
- **The plate box was the real hoard.** `opening-pair` gave the plate the lead's height (24 rows)
  while the picture is capped at 14. The box now runs its own picture plus caption (16 rows), and
  the tests assert the picture, not the pairing.
- **The drawing stopped a row early.** The measurer charges a closing paragraph gap because the
  reader prints one; this drawing did not, so every region held a row of air the plan counted as
  printed. A `.body>*:last-child` bottom margin makes the page print the gap the plan charges — no
  plan reflowed, no threshold loosened. Air per region fell by about a row.
- **Two probe bugs, mine.** It read `--leading` from `documentElement` (the 15px fallback) and it
  added the closing margin to the text height, reporting a gap the page does print as clipped
  words. It now reports three numbers per region: text rows, closing-gap rows, air.
- **Still open:** two regions clip (harbour page 3 rail 2.1 rows, mixed kinds page 5 story 3.2
  rows). Both carry a kicker and a multi-line headline, so the head furniture charge is the
  suspect; the ticket says do not loosen the checks.

## Blockers
- The experimental drawings are structural and readable, but I have not yet had the owner's judgement on whether any page reaches the artistic newspaper they described. The target's first four pages are hand-made; later pages are planned for completeness. The drawing now has drop caps, pull quotes, number panels, a tile panel and a chart panel; it has no section numbers, chapter folios or a full-bleed spread.
- Two of the brief's numbers are met by some cells and not others, and the studio says which. On harbour, 4 of 25 artist × designer cells clear fill 92% and gap 6 (picture-led at 8 pages, 92%, worst gap 6); the other 21 miss one of the two, mostly on the gap. On mixed kinds, 13 of 25 pass. The remaining waste is a page whose story ends seven rows above the foot with no brief, picture or panel left to close it — a vocabulary limit, not a search limit.
- The frontend's own renderer still cannot draw the opening pair or the rail devices. Mapping the direction to production needs a design decision and an ADR, because `backend/app/composition/` and `frontend/src/lib/renderers/` are gated tiers.
- Section tails can still end short (one page closes at 16 of 39 rows). That is reported, not hidden, but it is not solved.

## Terminal Status
- **Current state:** Ready for review. The edition is planned as one search over the material still to print, judged by `experimental/judge.py`; artists (look files) supply the vocabulary and designers (stances) compose with it; `experimental/studio.py` renders the contact sheet. Whole-edition planning, the department label, the tile panel and the chart panel are in, with 148 workbench tests and both gates green.
- **Next action:** The owner judges the contact sheet, then decides what maps to production: the department-sharing rule and the panel vocabulary both change the reader, so they need an ADR before any mapping into `backend/app/composition/` or `frontend/src/lib/renderers/`.
- **PR:** None.
- **Merge commit:** None.

## Verification

``` bash
make verify-fast                       # green: ruff, pyrefly, import-linter 5/5, fast tests, svelte-check 0/0
make verify-docs                       # green: seam gate, scrub clean, harness 109 tests
PYTHONPATH=backend uv run pytest scripts/composition_workbench/tests -q   # 148 passed
```

Drift probe, two studios in a real browser: 253 pages (harbour) and 148 pages
(mixed kinds), every region drawn within 4 px of its plan.
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
