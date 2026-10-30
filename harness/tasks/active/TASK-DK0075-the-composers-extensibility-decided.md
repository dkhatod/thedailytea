---
id: TASK-DK0075
title: "The composer's extensibility, decided before code"
owner: "Dhruv Khatod"
branch: ""
base: "02d5a31cef507690c97790f4f3e690bbfa2de9f8"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-30"
updated: "2026-10-30"
---

## Goal

Decide how the composer becomes extensible and configurable **before any code**:
which five capabilities land, in what order, what settings each exposes to the
reader, and which document owns the authoring vocabulary. The deliverable is
accepted ADRs plus one task per capability. This task writes no implementation.

## Non-goals

- No implementation. Each of the five capabilities becomes its own task.
- No new reason codes, no layout schema 4, no settings UI here.
- Not the grid solver: that is TASK-DK0076, blocked on this decision.
- Does not reopen ADR-0032 (the page cursor) or ADR-0033 (the page budget).

## Definition

- **Beyond the ask:** reconcile the two layout documents before designing
  settings on top of them. `docs/layout-and-rendering.md` specifies authored
  modules with `span` 1–12, a closed style enum (`brief-list`, `pointer`,
  `weather`, `left-out`…), page templates and declared fillers.
  `docs/composer-design.md` and the code implement sections → blocks → six
  candidate recipes, with no filler. Settings cannot be designed onto two
  vocabularies that disagree.
- **Raw material:** `docs/composer-design.md` §3.3, §5, §6, §9, §10, §15, §17–19;
  `docs/layout-and-rendering.md` §3; `docs/ARCHITECTURE.md` §1 (ranked
  principles); `docs/extension-seams.md`. Code: `arrange.candidates` / `score` /
  `honours_roles`, `measure.ROLES` / `_TEXT_BLOCKS` / `PANEL_MEDIA`,
  `layout._fit_section` / `_walk_section` / `_enforce_contract`,
  `pipeline.select`, `services/compose.py` (the write path),
  `page_contract.page_fill`.
- **Method and tools:** options with tradeoffs per capability, each settled by
  the ranked principles rather than taste. Anything performance-sensitive is
  measured on the benchmark shapes used by ADR-0033, not asserted.
- **Independent proof:** a human accepts the ADRs; every step has a task with its
  test names written before code; the settings table is checked against
  AGENTS.md "give the user power, not only permission".
- **Rewritten ask:** produce an accepted design — ADRs, a settings surface and a
  task breakdown — for five composer capabilities, with the authoring vocabulary
  reconciled between the two layout documents, and build nothing.

## Plan

1. Write `docs/composer-extensibility.md`: the five capabilities, their
   tradeoffs, the settings surface, the sequencing, the two-document
   reconciliation.
2. Draft the ADRs: density and the digest section, holdover promotion, filler and
   the soft bottom, the measurement registry, arranged layouts.
3. Break each into a task with its test names and non-goals named before code.
4. Amend `docs/composer-design.md` and `docs/layout-and-rendering.md` so exactly
   one owns the authoring vocabulary and the other references it.
5. Put the six open decisions below to the owner, then gate each ADR.

## Design and alternatives

### The finding

- **Two layout models.** `layout-and-rendering.md`: fixed module positions,
  authored `span`, page templates, "the page must be full" with declared fillers.
  `composer-design.md` + code: sections → blocks → six candidate recipes, band
  walk, fillers unbuilt (`STRIP_ROWS` exists only as a constant and a scoring
  term).
- **A thin settings surface.** Paper settings is schedule only
  (`frontend/src/routes/papers/[slug]/settings`); sections, blocks, `pages`,
  windows and caps are authored JSON.
- **Two hidden couplings.** (1) `services/compose.py` assumes every placement
  came from a selected `(section, block)` pair — `pending_by_version[...]` — so
  any item placed without selection has no row path. (2) `_enforce_contract`
  derives the role from `display.unit` and `ROLE_TYPE_PX` falls back to
  `"story"`, so a new reading unit prints at the wrong size silently.

### 1. Density, and the digest section

| Option | How | Pros | Costs |
|---|---|---|---|
| Count items | `W_DENSITY * (max − placed)` | trivial | **No effect**: the solve key sorts by `len(dropped)` first, so equal drops ⇒ equal placed items |
| Dominance penalty | Penalise a page where one placement covers > ~65% of rows | targets "one enormous story fills the page" | a threshold is taste; fights a deliberate digest page |
| Entry-count target | Reward 3–6 entry points per page | newspaper practice | conflicts with `ENTRY_MAX_PER_PAGE = 24`; a lead page has 1 |
| Digest section | A `brief-list`-style section: 15–30 bounded entries per page, tap to read | diversity and skimmability; reuses the brief unit that filler also needs | new style, new role, frontend component |

**Verdict:** digest section **plus** a dominance penalty that applies only to
`lead`/`story` sections. Density is a property of the authored style, not a
global weight.

### 2. Holdover promotion

| Option | How | Pros | Costs |
|---|---|---|---|
| Pool promotion | Append holdovers to the ranked list before layout | one place, reuses the ranker | the budget shed loop cuts from the tail — promote then discard; takes slots from fresh items |
| Fill pass after the walk | After `_fit_section`, fill each page gap with the best-scoring holdover that fits | matches "if it has space"; no budget interaction; fits are cheap on cached measurements | new stage, write-path entry synthesis, new reason producer |
| Fill the section's last page only | As above, less scope | ~60% less code | misses gaps left by atomic briefs mid-section |
| Reserved fill band | Reserve a strip per section and fill it deliberately | predictable | wastes rows when nothing is promoted |
| Re-solve and pick the better plan | Two plans, choose by objective | holistic | 2× cost; the objective hides "fresh first" |

**Verdict:** fill pass. Admission needs its own age rule **before** the window
filter, because `select()` kills an aged holdover as `cut_window` and the ranker
never sees it. Ordering: holdovers by the section's own ranker (score as
tiebreak, so it survives the ranker work) → today's unplaced short items →
archive filler → pull-quotes. A holdover never displaces a fresh item.

**"How much is too much"** is the settings answer, not a composer guess:

| Setting | Values | Default |
|---|---|---|
| `fill_from_holdovers` | `off` · `spare_only` (gaps, never more pages) · `extend` (up to `max_pages`) | `spare_only` |
| `holdover_min_age` | `0d` · `1d` · `3d` | `0d` |
| `holdover_max_age` | `7d` news, `30d` evergreen, user-lowerable | `7d` |
| `holdover_max_per_edition` | `0`–`8` | `4` |

### 3. Filler and the soft bottom

| Option | How | Pros | Costs |
|---|---|---|---|
| Whole small units | A brief or pointer from the section's own unplaced items | no clipping, reuses the brief role | leaves a gap when nothing is small enough |
| Clipped brief | Shrink a brief to the gap | always fits | clipping must never creep into body text |
| Stretch the last block | Grow a rule, picture or air to the bottom | cheap, always possible | cosmetic: nothing to read |
| Pull-quotes | Lift a quote from a story **on that page** | the classic device | needs the `Summarizer` seam and a deterministic pick |
| Accept the warning | `page_fill` stays advisory | zero risk | every section ends ragged |

**Verdict:** whole units first, pull-quotes next, clipping only if measured gaps
remain. Restraint rules, which are what keep it from feeling forced: fill only
when the gap is ≥ 3 rows; one filler unit per page; the unit must cover ≥ 60% of
the gap; never on the paper's last page; never on page 1 below the lead's deck;
never clip body text. Then `page_fill` becomes a target (within 1 row after
filler) instead of a warning at 4.

### 4. Extensible measurement

| Option | How | Pros | Risks |
|---|---|---|---|
| Kind registry | `kind → rows` measurer in `measure.py`; unknown kind is an error | explicit, testable, one place | every new kind is a composer change |
| Declared box | The item declares `box.rows` | works for types the composer never heard of | a source can under-declare and overflow |
| Strategy object | Inject a `Measurer` into `solve` | testable in isolation | speculative abstraction for one implementation |
| Fail loud only | Refuse items with unknown kinds | smallest change | new types cannot print at all |

**Verdict:** registry **plus** declared box, clamped. Today an unknown body kind
silently reserves zero rows — the renderer then overflows a page the contract
cannot see. Also in scope: `ROLES` becomes name-keyed (`role_name()` compares by
identity today, so any constructed role silently becomes `"story"`), and
`display` gets a typed shape per unit.

### 5. Arranged layouts

| Option | How | Libraries | Reasoning |
|---|---|---|---|
| Per-block span | `blocks[].span`, validated | none | cheap unlock; cannot express position |
| Curated templates | `template: "front-page" \| "two-up" \| "magazine"` | none | safest, feels like choice |
| Authored grid areas | Pages authored as CSS `grid-template-areas` strings, compiled to rectangles | ours (~150 lines of rectangle validation); `tinycss2` optional | best freedom-per-risk; familiar vocabulary; needs a `Rect` cursor — the walk is band-based |
| Constraint solver | Rectangles + items + aesthetic constraints | OR-Tools CP-SAT (practical), z3 (expressive, slower), rectpack (packs, does not compose) | maximal; determinism needs a node budget, not a clock |

**Verdict:** curated templates → grid areas → the solver as the *engine inside*
grid areas (TASK-DK0076), never as a replacement for the greedy planner.

### The settings surface

| Group | Knobs | Defaults |
|---|---|---|
| Paper | `max_pages` (≤ 24), per-section `pages`, dynamic last section | 8, last dynamic |
| Content | section `window`, `cap`, `repeat`; `digest` with `entries_per_page` | 7d, cap 20 |
| Density | `dense` · `balanced` · `airy` | `balanced` |
| Freshness | the four promotion knobs above | `spare_only`, 0d, 7d, 4 |
| Filler | `off` · `subtle` · `rich`; `pull_quotes` | `subtle`, on |
| Layout | `template` name, later grid areas | `front-page` |

### Ordering

1 Density and the digest section → 2 promotion → 3 filler → 4 measurement
registry (before any new item type ships) → 5 arranged layouts. The layout editor
and settings UI is its own prerequisite slice. Process: `backend/app/composition/`
and `backend/app/rankers/` are **gated** — a new reason code or ranker needs a
contract test and an ADR.

## Open decisions

1. **Authoring vocabulary:** does `docs/layout-and-rendering.md` own it (modules,
   spans, templates) with `composer-design.md` describing the engine — my
   recommendation — or the reverse?
2. **Layout editor:** an explicit prerequisite task, or do the first settings
   ship as JSON in the settings UI?
3. **Density:** dominance penalty keyed to section style (recommended), or an
   entry-count target?
4. **Promotion:** is `extend` (adding pages up to `max_pages`) allowed at all, or
   is `spare_only` the only mode worth building?
5. **Filler:** whole units only, or may a brief be clipped to close a gap?
6. **Arrangements:** curated templates first (recommended), or straight to
   authored grid areas?

## Progress

- 2026-10-30: design round held with the owner. Decisions taken: everything the
  reader could reasonably want differently becomes a paper setting; a digest /
  snippet section rather than a bare density weight; promotion bounded by a
  per-edition cap and age gates, never displacing fresh content; filler only when
  it reads native (restraint rules above); the grid solver is a later task
  (TASK-DK0076). Rankers are being reworked in a later task, so promotion is
  defined against "the section's own ranker order", with `Ranked.score` as a
  tiebreak only.

## Artifacts

- This task file (the design round).
- `docs/composer-extensibility.md` — to be written.
- ADRs to be drafted: density and the digest section, holdover promotion, filler
  and the soft bottom, the measurement registry, arranged layouts.
- TASK-DK0076 (grid solver, backlog, blocked on this task).

## Claims

- kind: criterion_met
  criterion: The five capabilities, their options and tradeoffs are recorded
    before any code.
  evidence: "## Design and alternatives" above; the owner answered the design
    questions in the 2026-10-30 session.
- kind: file_exists
  path: harness/tasks/active/TASK-DK0076-compose-a-page-with.md

## Blockers

- Six open decisions above. Each ADR waits on its answer.

## Terminal Status

- **Current state:** NOT_STARTED. The design round is captured here; no ADR, no
  `docs/composer-extensibility.md`, and no implementation exists yet.
- **Next action:** the owner answers the six open decisions, then the ADRs and
  the task breakdown are written and gated (docs-only).
- **PR:**
- **Merge commit:**
