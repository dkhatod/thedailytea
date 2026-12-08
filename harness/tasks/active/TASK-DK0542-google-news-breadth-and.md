---
id: TASK-DK0542
title: "Google News breadth and the procedure page: two sources join the composition as facts, not branches"
owner: "Dhruv Khatod"
branch: ""
base: "b1817f78115883273442871ffd0460df9557d3bc"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-03"
updated: "2026-12-03"
---

## Goal

Two sources that already reach the engine (`google_news`, `web_recipe`) get a form, a section and a
reason instead of a brief: a stated **topic** claims a section, measured **breadth** prices a story,
and a stated **method** earns a page. Done means the ADR is accepted, one real procedure page and one
real wire page are drawn in the real reader at 100 %, and no engine file names a source.

## Non-goals

- No change to the seven News primitives (ADR-0112) or to the News shapes already landed.
- No Google News link resolution / read-through.
- No classifier, no model call, no `DecisionProvider` implementation.
- No new composition stage, no ranker, no migration of a stored `PagePlan`.
- No art direction for the two pages beyond the form: the ink is drawn and judged with the merge,
  not decided in this ADR (art-direction §10).
- Edition 1's scope (`curated-edition-implementation-plan.md` §0) is not reordered.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** "Integrate web recipes" means the *adapter* that reads a page by
  declared selectors, not food: it states `shape: procedure`, which is one of ADR-0097's seven
  shapes, and the same form must print a repair guide. "Integrate Google News topics" means the
  topic the source states, never a classifier (design §14.1 rejected topics-as-axis *for want of a
  classifier*; Google News is one). "Styles based on data" means a form route's rungs keyed by
  facts, not a style per source. "A default newspaper setting that auto adds everything" means a
  claim ladder whose last rung claims every fact — not sections generated at compose time.
- **Questions asked:** Four, answered by the owner on 3 December. (1) Deliverable: ADR plus one
  proof page, not engine code first. (2) Google News: the owner offered "a topic the user chooses as
  a subsection of News, or breadth+wire page?" — answered both, split by who chose it. (3) Recipes:
  "web recipes can be anything we scrape, change the name, it sounds like food" — the rename is
  §1.6. (4) Breadth: a capped term, the editor's weight still wins.
- **Beyond the ask:** The paper has never had an importance signal that reads no picture
  (ADR-0123's recorded defect), and it has never shown a reader *why* a section was empty. This task
  adds both, from facts the sources already state, and retires two source-named routing tables while
  it does.
- **Raw material:** `plugins/google_news/google_news/__init__.py` (what the feed really states: a
  cluster, a topic, an order the plugin currently discards) and `plugins/web_recipe/` +
  `app/curated/facts/adapters/web_recipe.py` (what a scraped page really states); the payloads in
  `backend/tests/test_curated_new_plugin_desks.py` and `test_plugin_web_recipe.py`; the style as
  shipped (`styles/magazine/desks.json`, `forms.json`); ADR-0097 §4, ADR-0100 §1–§2, ADR-0112 §6b,
  ADR-0123. Not a summary of any of them.
- **Method and tools:** `build_facts` + `desk_for` + `resolve_fact` probes to prove each claim on
  this tip before it is written down (the §0.2 table); the ADR template; `scripts/page_png.py` and
  the real reader at 100 % for the two proofs; `harness capture` for every failure and lesson.
- **Independent proof:** the composer and the critic, on a real day, with the routing changed **by
  data only** (falsifiers 1–3); the composed plan of a held day compared before and after the two
  tables retire (falsifier 8); a second person's eye on the two pages at 100 % beside a world-class
  reference.
- **Rewritten ask:** "Write the ADR that lets a source's own stated facts route and form its items —
  topic claims a section, distinct-outlet breadth prices a story inside a cap, a method earns the
  procedure page — and prove it with one real procedure page and one real wire page drawn at
  PRINT, with the routing changed in style data only. Name the rename. Leave Edition 1 alone."

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** the composer routes a real scraped method to `practical` and a real
  Google News story to a wire page **with style data only**; the settings surface derives its claim
  chips from `ItemFacts.model_fields`; the reader sees a reason when their word matched nothing.
- **Plausible failure:** `op: "in"` is a substring test (`str(wanted) in str(one)`), so a topic
  claim would silently over-match (`art` ⊂ `earth`) — which looks correct on the days a lane tries
  and fails at the boundary word. Also plausible: More's grouping is hardcoded to kind
  (`flow/more_entries.py`), so "group by the losing claim" looks done while grouping by kind.
- **Falsifier:** §4 1–8 of the ADR. The valid case that must keep passing: the dev paper's desks and
  every item's desk are unchanged across the retirement of `desk_rules` and `subject_claim`.

## Plan
1. ADR-0134 drafted (this task) — the form, the facts, the rename, the retirement, the falsifiers.
2. One real procedure page and one real wire page, drawn at PRINT through the real reader.
3. Judge both at 100 % beside a world-class reference; fix and re-render with no round limit.
4. Only then: facts (`topics`, `coverage`), the `has` op, the preset rows, the `method.*` route.
5. Record the gate level and every block in Artifacts; `READY_FOR_REVIEW` only when the proofs exist.

## Progress
- 2026-12-03: **the reader's Look chooses the shelf** (ADR-0134 §1.5.1 closed). `Look.board_preset`
  is a row, the page carries it in the block context, and `style.board_row` resolves the cascade:
  the block's own preset, then the Look's, then the house row. A Look that names a preset the style
  does not state is refused at load. `grid` prints a wall, `cover` prints a shelf. Two falsifiers.
- 2026-12-03: **breadth prices a story** (ADR-0134 §1.4, salience half). `breadth` is a measured
  capability beside the other six, priced by a `bid_terms` row that states its own `cap`, so
  `min(sqrt(outlets), cap)` is data and not a Python constant. Reason `signal.breadth
  {outlets, term, cap}`. Three falsifiers: the sqrt shape, the row as the knob, and no coverage
  bidding nothing. The ledger half is recorded as not built in the ADR.
- 2026-12-03: **the board's route is built and prints.** `flow/board.py` (the exact band filling) now
  has its consumer: `{"type": "board"}` is a block-language primitive beside `repeat`, so the same
  cell children print as a uniform wall or a negotiated shelf by one word. `flow/board_cells.py`
  measures the words with the renderer that draws them, asks `picture_width` for the picture's
  ceiling so the packer and the drawer agree on "no upscale", and places each cell block in exactly
  the box the negotiation answered with. Style data: `forms.json` `board` + `board_presets` (`shelf`,
  `wall`), a `procedure.board` recipe and route, and `blocks.json` `procedure.board` (a page shape of
  one region holding one board). Ten route tests: exact fill in the *drawn* boxes, one vs seven
  printing from data alone, no upscale, the preset knob, a refused preset, the shipped composition,
  and the reader's room being what prints the section.
- 2026-12-03: **debloat landed** (`2dc94ab4`): the two source-named tables (`desk_rules`,
  `subject_claim`) are gone, a section's reason now names the rung that fired, specificity decides
  the match, and nineteen dead module-level functions are deleted. Four stale tests corrected.
- 2026-12-03: **the owner's second pass.** Recipes are a *board*: picture, title, blurb, and every
  picture and title opens the reader — not a card with steps on it. Google News gets a **showroom**:
  a followed topic owns a ground of its own (a Look as a style row) so the page is immersive before a
  word is read. Both are drawn. Four proof pages in `docs/mockups/curated-edition/method-and-wire.html`,
  each measured: board 0 over, plate 0, wire +2, showroom +2 px.
- 2026-12-03: **owner approved ADR-0134** and granted DB restructuring (the dev database may be
  reshaped). Two proof pages drawn at 794 × 1123 in the studio (`docs/mockups/curated-edition/method-and-wire.html`):
  `method.plate` (a real Guardian method, a real CC BY 2.0 photograph) and the wire page (the live
  Google News WORLD feed of the same morning). Both measured with `scrollHeight` against the body's
  963 px: page 1 exact, page 2 two px, no clipping.
- 2026-12-03: **the proof refused `method.spread`.** The same method needs 2 100 px against a
  spread's 1 926, and no honest page break exists (§1.5 of the ADR carries the table). Owner's
  instruction — the page prints the plate and the name, the method prints in the reader — is now the
  ADR's decision, with the measurement behind it. The `method.spread` rung is deleted before it was
  ever built.
- 2026-12-03: task created. ADR-0134 written from the probes in its §0.2. `make verify-fast` is
  known red before this task (five Ruff findings, recalled domain `composition`; GAP-09 lists five
  red tests), so no lane gates on a green suite.

## Recall
### 2026-12-03T18:10:29+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/curated/flow/board_cells.py` — the board's route: measured material, packed page, drawn cells
- `backend/tests/test_curated_board_route.py` — ten falsifiers for the route
- `docs/adr/0134-a-stated-topic-claims-a-section-and-breadth-prices-a-story.md` — the ADR, §1.5 revised by the proof
- `docs/mockups/curated-edition/method-and-wire.html` — four proof pages at 100 %: the board, the plate, the wire, the showroom
- Evidence: `scrollHeight` against the 963 px body on both pages; the Google News World feed of 3 Dec 2026 (6 clusters, 26 filings)

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| A board's band fills the measure exactly, in the parts that print | `uv run pytest backend/tests/test_curated_board_route.py -k fills_the_measure` | 1 passed: `sum(widths) + frames + gutters == box.w` for every band | not at 100 % in the reader: no screenshot yet |
| A board of one and a board of seven print from data alone | `uv run pytest backend/tests/test_curated_board_route.py -k board_of_one` | 1 passed: 1 cell vs 6 cells in 3 bands, no branch states a count | the seven-item page's own look is unjudged |
| A picture is never upscaled past its own pixels | `uv run pytest backend/tests/test_curated_board.py backend/tests/test_curated_board_route.py` | 22 passed | a real small-file day is not in a corpus test |
| A preset is a knob: one word, a different page | `uv run pytest backend/tests/test_curated_board_route.py -k preset` | 2 passed; a preset the style never states is refused at load | no Look can choose it yet (ADR-0134 §1.5.1) |
| A method routes to the board from facts, not from a source name | `uv run pytest backend/tests/test_curated_board_route.py -k route_fires` | 1 passed: 3 procedures pick rung 1 | **the page does not draw it**: the composition path admits entries only (GAP-10) |
| No style row routes by a source or plugin name | `uv run pytest backend/tests/test_curated_desk_records.py -k names_a_source` | 1 passed | the `web_recipe` id is still the adapter's name (ADR-0134 §1.7) |
| The reader's Look chooses the shelf, and a block still wins | `uv run pytest backend/tests/test_curated_board_route.py -k look` | 3 passed; a ghost preset is refused at load | no page has been printed with two Looks side by side |
| Breadth is `min(sqrt(outlets), cap)` priced by its row | `uv run pytest backend/tests/test_curated_stated_topics_and_breadth.py -k breadth` | 3 passed (shape, knob, absence) | the ledger is not printed (ADR-0134 §1.4) |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
