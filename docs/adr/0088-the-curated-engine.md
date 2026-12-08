# ADR-0088: the curated engine sets the pages, and the reader draws them

- **Status:** accepted (the owner, 15 November 2026)
- **Date:** 2026-11-15
- **Deciders:** the owner (proposal by the implementer, `TASK-DK0367`)
- **Related:** `docs/curated-edition-implementation-plan.md` §2.1–§2.10,
  `docs/curated-edition-page-kit.md`, `docs/curated-edition-design.md` §13,
  ADR-0087 (expired, superseded for this direction), `TASK-DK0363`, `TASK-DK0366`

## Context

The mockup places every block by hand. The product must do it with no person, on
material it has never seen. Four facts force this decision.

1. The page is composed on the server, so the browser is not there to break lines.
   An engine that estimates text and lets the browser re-break it clips pages and
   opens holes. The earlier engine's history is that mismatch.
2. A valid page is not a beautiful one. Beauty needs a measure the engine can
   optimise, and the reader's eye stays the judge.
3. A free layout language becomes a worse CSS. A fixed set of templates leaves
   most pages half empty: on hard material 63 of 90 template pages had holes.
4. Every fact has two authors unless the engine prevents it. If the server
   measures a block one way and the reader draws it another way, the two drift.

The two-column flow in `docs/mockups/curated-edition/flow.js` answered (3): one
procedure lays out seven very different editions with no hand placement. The
owner approved it by eye. Step 0 fixes the contracts that procedure needs.

## Decision

**We will make the composer the typesetter and the reader the press.**

1. **The server typesets.** The composer breaks every line of text itself and
   stores the lines in the page plan. The reader draws the stored lines and never
   re-breaks them. Fonts ship as fixed static cuts, and a width table is made from
   exactly those files. A cut the style names with no table is refused when the
   style loads. The reader sets no optical sizing and no variation settings.
2. **The page plan is a display list.** For each page it holds positioned
   primitives: text runs with their lines, picture boxes, rules, labels, marks.
   Each carries its role and the item it belongs to. The reader measures nothing
   and knows no block. Print and the phone are page plans too, not rescalings.
3. **The procedure is code. Its numbers and blocks are data.** The pour, the
   notice arrangement, the fit moves and the end panel belong to one shared
   engine. A style supplies the frames, the column widths, the blocks, the
   sections, the limits of each move, the type roles and the labels. No geometry
   is invented: every width and limit comes from the style, so a second style is
   data. The frame declares its column widths and gutter; a section declares its
   span; nothing hard-codes two columns.
4. **Four contracts, one per part.** Facts, editorial plan, style and page plan are
   separate versioned schemas in `backend/app/curated/contracts/`. Each part is
   tested alone. The reader choices and the favourites are inputs recorded in the
   editorial plan; a favourite is never a fact. Pairings are the editor's. A block
   states what it needs, and a style maps every body block kind it may meet.
5. **Reasons and fit records stay structured.** A reason is `{kind, code, params}`.
   A fit record is `{step, code, params}` with the page's slack, numbered by page
   kit §7.5. The style holds each reason's sentence and its control. No prose is
   stored.
6. **The page plan carries resolved values and its own bookkeeping.** Sizes, cuts
   and colours are resolved, so the reader never loads a style. Page numbers, note
   numbers, contents references and continuation references are stored for each
   frame. A page plan records its provenance: the engine, its version, the style
   and each contract's version.
7. **The page plan is accessible text.** It is drawn as positioned HTML, in reading
   order, with heading elements. It is never an image, a canvas or a snapshot.
8. **The engine is a new package.** Code lives in `backend/app/curated/`, one
   module per job, each under the size ceiling:

   | module | job | may import |
   |---|---|---|
   | `curated.contracts` | the four schemas and their rules | nothing in `curated` |
   | `curated.facts` | build facts from an item version | `contracts` |
   | `curated.editor` | selection, order, pairings, rundown, reasons | `contracts` |
   | `curated.typeset` | width tables, line breaking, stored lines | `contracts` |
   | `curated.flow` | pour, notices, fit moves, end panel | `contracts`, `typeset` |
   | `curated.critic` | the checker's rules and badness | `contracts` |
   | `curated.styles` | style data as JSON fragments, and `load_style` | `contracts` |

   import-linter enforces the boundary. `curated.contracts` imports nothing else in
   `curated`. `curated` never imports the legacy `app.composition` or
   `app.rankers`. The editor never imports the typesetter or the flow. The flow
   reads the editorial plan only through `contracts`.
9. **A change to a curated contract is gated.** `backend/app/curated/` joins the
   gated doc triggers in `harness/harness.toml`, as `app/composition/` does today.
   Until step 5 stores a page plan with an edition, an additive optional field needs no
   version bump. From step 5 on, every shape change raises `schema_version`.

The reader's text size is a zoom of the composed page, and a small screen gets its
own frame and its own page plan; the article reader view keeps a real text-size
setting. Old editions are dropped at the cut-over. The owner decided both (plan §8.0).

## Consequences

### Positive
- A small font difference can only make a line a pixel longer or shorter. It cannot
  change the line count, so it cannot clip a page or open a hole.
- An edition looks the same on every device and on every later day, which is what
  a frozen edition means.
- The server needs no browser. It needs the font files and their metrics.
- A new block, style or source needs no change in the reader.
- One procedure serves every style, and a second style is data. Steps 7 and 8 test it:
  the phone is the second style (plan §8.0).

### Negative
- The composer must reproduce the browser closely enough. Step 1 measures the
  drift and stops if more than one line in two hundred is off by more than a pixel.
- Static cuts differ a little from the variable optical sizes the owner approved.
  The owner judges that on the step-1 contact sheet.
- The page plan is larger than a block tree and is stored once per frame.

### Neutral
- The legacy composers stay until step 9. This engine runs beside them.
- Penalty weights are declared in the style but unread until step 2.
- `flow.js` is the reference, not the port: its fit-move numbers and its prose
  records are corrected here to the page kit's steps and to structured reasons.

## Alternatives considered

- **Let the browser lay out the page.** Rejected: no headless browser in the
  composing path (design §13), and the server's measure and the reader's drawing
  would drift (plan §2.1).
- **Fixed templates for each page.** Rejected by test: on hard material 63 of 90
  pages had large holes, because a fixed shape fits only the material it was drawn
  for (page kit §10.17).
- **Full-width strips with a fill ladder.** Rejected by test: most strips cannot
  break, so two builds could not make the pages fill (page kit §10.18).
- **Extend the legacy composer.** Rejected: its page model is one item per page,
  its settings are structural, and its contracts were shaped by a direction the
  owner expired (design §13, ADR-0087).

## References

- `docs/curated-edition-implementation-plan.md` §2.1–§2.10, steps 0–2
- `docs/curated-edition-page-kit.md` §5, §7, §10
- `docs/curated-edition-design.md` §7, §13
- `docs/mockups/curated-edition/flow.js` (the reference procedure)
- `backend/app/curated/contracts/` (the four contracts and their rules)

## What the material changed (TASK-DK0367 part B)

The first draft of the contracts was shaped by `material.js`. Converting five more
days and writing a second style changed nine shapes. Each is a fact the paper needs
and the mockup did not state.

1. **A picture may have no colour and no label.** They were placeholder fields, and
   colour-from-a-picture waits for an image library. A picture states its URL, its
   shape, and — when ingest knows them — its pixel size.
2. **An item may state no length.** A video states its length; an article's is counted
   from its body, so `Length` records `stated` or `counted`, and an item without one
   prints without one.
3. **A date is an instant and what kind of instant it is.** `at` and `kind`
   (`published`, `airs`, `starts`) replace the fixture's words. "Out today" is the
   style's rendering of a date next to the edition's date, not a fact.
4. **A fact names the version it came from** (`version_id`) and a series by id
   (`series_id`), because a favourite names an id.
5. **A section may print a different head per item kind** (`head_blocks`). Page kit
   §7.2's notices section prints an episode and a video from one section.
6. **A section rule carries `max_minutes`.** Page kit §7.2's six-minute rule decides
   whether a full article takes a head or joins the mixed stream.
7. **A style states its column items, its notice arrangement and its picture stretch**
   (page kit §7.3, §7.4, §5a). Without them the engine would carry those numbers.
8. **A style's labels are words, not objects**, and an option lists its values.
9. **Indices are not lengths.** `block_index`, `line_index` and a primitive's address
   use `Index`, so a pixel can never stand in for an ordinal.

A style ships as fragments (`styles/<name>/paper.json`, `blocks.json`, `rules.json`,
`words.json`) because one document passed the file ceiling. The merged document is
what validates.

The paper test of `paged-front.html` shows the front needs a **band**: items side by
side in stated column spans. The schema does not hold that yet. The newspaper is not
built (plan §8.0); a style that needs a band adds it first. The gaps are recorded in
`harness-local/agent-workflow/evidence/dk0367/newspaper-front.json`.

## Amendment 01 — a reason may state a layout choice (accepted, owner, 16 November 2026)

**Context.** The engine now composes a department in more than one named arrangement
(DK0404) and keeps the one the rhythm judge scores best. That choice is an automated
decision a reader must be able to see, and the contract's reasons are the one place the
paper explains itself.

**Decision.**
1. `Reason.kind` gains the value `"layout"`. It names a reason about how the paper is
   arranged, never about what it holds.
2. The arrangement choice is
   `{kind: "layout", code: "arrangement.chosen", params: {name, score, tried}}`:
   `name` is the arrangement that printed (`news:brief_columns+watching:hero_rows`),
   `score` is the share of spreads that passed every rhythm check, and `tried` is the
   comma-joined list of the candidates the engine composed and rejected.
3. The reason is written on `PagePlan.findings`, beside the glyph and fit reasons, so
   every automated layout choice is explainable from the page plan alone.

**Consequences.** A contract reader may now see `layout` in a reason's `kind`; no other
contract changes. A layout reason states only names and numbers the engine measured — it
never states prose, and it never states a choice it did not try.

## Later amendments

Amendments 03 to 10 are separate files beside this one: `0088-amendment-NN-*.md`. Each states its
own status. Amendment 10, the edited paper (proposed, 21 November 2026), sets the rules for
printed numbers, the front and the back, breaks, stories, form, covers and desk fronts.

ADR-0143 proposes contract version 13: item facts may state the source plugin so a style can claim a platform without a platform-specific editor branch.
