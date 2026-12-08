> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# Composer extensibility: what the reader can change, and in what order

> **Accepted 2026-11-01.** Source of truth for: the composer's capability
> roadmap, the reader's composer settings, density, and the measurement registry.
> It is the design deliverable of TASK-DK0075. §5 (holdovers) and §6 (filler) are
> **not planned** — they are kept as the record of a rejected design (ADR-0060).
>
> Item looks, block width and the solver are owned by
> `docs/looks-and-arrangement-design.md`. This document refers to them and does
> not repeat them.
>
> ADRs: ADR-0038 (authoring vocabulary and the layout editor), ADR-0039 (looks
> and facets), ADR-0040 (the measurement registry), ADR-0041 (spare space:
> holdovers and filler), ADR-0042 (density is a look choice). All accepted
> 2026-11-01.

## Contents

1. Intent
2. Findings
3. Decisions
4. Capability 1 — density and the digest section
5. Capability 2 — holdover promotion (not planned)
6. Capability 3 — filler and the soft bottom (dropped)
7. Capability 4 — the measurement registry
8. Capability 5 — arranged layouts
9. The settings surface
10. The programme: tasks and order
11. Proof
12. Risks

## 1. Intent

Make the composer extensible and configurable without making it fragile. A
reader can shape the paper; a reader who changes nothing still gets a good
paper. Ranked principles (`docs/ARCHITECTURE.md` §1) settle each choice, not
taste. Every setting passes the rule in `AGENTS.md`: it changes a perceivable
outcome, has a good default, and can be explained in one sentence. Everything
else stays internal or *Advanced*.

## 2. Findings

Read from the code on 2026-11-01, not from the documents.

1. **Two layout vocabularies.** `docs/layout-and-rendering.md` §1–§4 describe
   schema 2: modules with a fixed position, a `span` 1–12, a 13-name `style`
   enum, and "the page must be full". `docs/composer-design.md` §3 and §13
   describe schema 3: sections → blocks, "no span, no style". The code is a
   third thing: schema 3 with block `style` as a role (`lead`, `story`,
   `brief`, `rail`, `panel`; `measure.BLOCK_STYLES`) and flat section keys
   (`feed`, `types`, `window`, `rank`, `cap`, `repeat`, `empty`), not the
   nested `selection` of §13. ADR-0013, which would settle the first conflict,
   is still *Proposed*.
2. **No reader can change a layout.** Every paper gets `LAYOUT_PRESETS
   ["front_page"]` at creation (`services/papers.py`, `services/onboarding.py`).
   There is no layout save path, no validator, and Paper settings is the
   schedule only.
3. **Section matching is broken two ways** (capture b75c22a0, proven by a
   direct `_feed_match` call):
   - `_feed_match` (now `app.composition.feed.matches`, ADR-0054) reads `types`
     only at the section's top level. The preset
     writes `feed.types: ["article"]`, so the front page admits every type.
   - `editions.Source` has no `tags`, so `set(source.name) & tags` compares
     tags with the *letters* of the source name. A real tag never matches; a
     one-letter tag matches by accident.

   A reader cannot route a source to a section by tag until this is fixed.
4. **Two hidden couplings** (from the DK0075 design round):
   - `services/compose.py` assumes every placement came from a selected
     `(section, block)` pair (`pending_by_version[...]`; selection and recovery
     both write that map, ADR-0054). An item placed
     without selection — a promoted holdover, a filler — has no row path.
   - `_enforce_contract` derives the role from `display.unit`, and
     `ROLE_TYPE_PX` falls back to `"story"`. A new reading unit prints at the
     wrong size, silently.
5. **An unknown body kind reserves zero rows.** The renderer then overflows a
   page the contract cannot see.
6. **`role_name()` compares roles by identity**, so a constructed role silently
   becomes `"story"`. (Fixed by TASK-DK0091: `ROLES` becomes name-keyed.)

## 3. Decisions

The owner delegated these on 2026-11-01 ("you decide, with reasoning").
Each one is recorded in an ADR, which a human accepts.

### E1 — `composer-design.md` owns the authoring vocabulary (ADR-0038)

This reverses the DK0075 draft recommendation, for these reasons:

- The code implements schema 3, which `composer-design.md` describes.
  `layout-and-rendering.md` §1–§4 describe schema 2, which no code reads
  except as a migration input.
- `composer-design.md` already declares that it supersedes
  `layout-and-rendering.md` §1–§4 and §9 when ADR-0013 is accepted. Accepting
  that finishes a move already made; the reverse would rewrite two documents.
- "The page must be full" (schema 2) contradicts the enforced page contract,
  where a short page is the advisory `page_fill`.

**What changes:**

- `composer-design.md` §3 and §13 are corrected to the shape the code reads:
  flat section keys, block `style` as a role, and the optional `look` and
  `width` keys (looks design D2). The canonical write form is the shape the
  preset writes: `feed: {aliases, tags, types}` on a section or in a block's
  `selection`. The reader stays tolerant of the older top-level `tags` and
  `types`.
- `layout-and-rendering.md` keeps rendering, chrome, print, accessibility,
  customization and sharing. Its §1–§4 shrink to a pointer and a "schema 2 as
  a migration input" note.
- `extension-seams.md` "Layout `style` values" is corrected: the closed sets
  are the block roles and the look names.

### E2 — A structured layout editor is a prerequisite task (ADR-0038)

- No save path exists (finding 2). Every reader control — look and width
  (TASK-DK0094), spare-space settings, section routing — needs one validated,
  user-scoped save path. Build it once, first.
- Raw JSON in the settings UI fails the goal of an intuitive paper. JSON stays
  in export and import (`layout-and-rendering.md` §10), which this task does
  not build.
- **Slice 1 scope:** a `PUT` for the layout through SvelteKit (FastAPI stays
  internal) with save-time validation (unknown keys refused, closed sets,
  last-section-only dynamic, `EDITION_PAGES_MAX`); a section list (add from a
  preset, rename, reorder, page budget, remove); a source chooser per section
  (sources and types by name, never tag syntax); blocks (reorder, `max`); and
  "Reset to the preset". A change applies to the next edition; printed
  editions keep their frozen layout.

### E3 — Density is a look choice, not a global weight (ADR-0042)

- A count weight has **no effect**: the solve key sorts by `len(dropped)`
  first, so equal drops mean equal placed items.
- An entry-count target conflicts with `ENTRY_MAX_PER_PAGE = 24` and with a
  lead page, which has one entry.
- With looks, density is already the reader's choice per block: `brief` and
  `line` are dense, `story` is airy. A second, global knob would fight it.
- **The digest section** is a *preset section* whose blocks use `brief` or
  `line` at full width. It needs no new role and no new style.
- **The dominance rule** applies only to `lead` and `story` blocks: penalise a
  page where one placement covers more than a threshold of the rows. The
  threshold is measured on the ADR-0033 benchmark fixtures before it is set.
  It is not a guess.
- A paper-level *Dense · Balanced · Airy* setting is deferred until the solver
  exists (it would bias Automatic looks).

### E4 — Holdovers fill spare space only; no extra pages (ADR-0041)

- `extend` (add pages for older stories) breaks ADR-0033 — the budget is a cap
  the composer honours — and the *finite, calm* principle: a paper must not
  grow with yesterday's leftovers.
- One reader setting: **Fill spare space with unread stories from earlier
  editions** (on by default). *Advanced:* the maximum age (7 days) and the most
  per edition (4). A minimum age is dropped: it has no perceivable use.
- A holdover never displaces a fresh item and never adds a page.

### E5 — Filler is whole units and pull-quotes; no clipping (ADR-0041)

- `composer-design.md` §12: text is never rewritten. The page contract
  truncates only the line units that state an ellipsis.
- Pull-quotes use the deterministic rule in `composer-design.md` §10 (a
  `quote` body block, else the first 40–140-character sentence, else none).
  They do not use the `Summarizer` seam, which is reserved
  (`docs/extension-seams.md` §2.8).
- Clipping is revisited only if measured gaps remain after whole units and
  pull-quotes on the benchmark fixtures.
- One reader setting: **Close short pages with briefs and quotes** (on by
  default).

### E6 — No separate template mechanism (ADR-0042)

- Arrangement is the looks design: a block's look and width (TASK-DK0094) and
  the solver (TASK-DK0076). A `template` key would be a second way to say
  width.
- Curated starting points are **layout presets**, which already exist
  (`LAYOUT_PRESETS`). The editor's "Add a section" and "Reset" draw from them.
  New presets: *Digest*, *Listening*, *What's on*.
- Drawn page areas stay a nice-to-have (looks design §16.9) with their own ADR,
  because they reopen ADR-0032.

## 4. Capability 1 — density and the digest section

| Option | How | Pros | Costs |
|---|---|---|---|
| Count items | `W_DENSITY * (max − placed)` | trivial | no effect (E3) |
| Dominance penalty | Penalise one placement covering > threshold of a page's rows | targets "one enormous story fills the page" | threshold must be measured; must not fight a digest page |
| Entry-count target | Reward 3–6 entry points per page | newspaper practice | conflicts with `ENTRY_MAX_PER_PAGE` and a lead page |
| Digest section | Many short entries per page | skimmable; reuses `brief`/`line` | new role and component, unless it is a look (E3) |

**Chosen:** the digest as a preset of `brief`/`line` blocks, plus a dominance
penalty on `lead`/`story` blocks with a measured threshold.

## 5. Capability 2 — holdover promotion (not planned)

> **Not planned (ADR-0060).** No task, no stage, no reason code. Kept because it
> is the better answer for a paper with pages to close and nothing to close them
> with, and because the analysis below is what that work would cost. Reviving it
> needs a new ADR: the write path accepts only placements that came from a
> selected `(section, block)` pair, and admission needs an age rule applied
> before the window filter.

| Option | How | Pros | Costs |
|---|---|---|---|
| Pool promotion | Append holdovers to the ranked list | reuses the ranker | the budget shed cuts from the tail; takes slots from fresh items |
| **Fill pass after the walk** | After `_fit_section`, fill each page gap with the best holdover that fits | matches "if it has space"; no budget interaction; cached measurements | a new stage; write-path entry synthesis; a new reason |
| Last page only | As above, less scope | less code | misses gaps mid-section |
| Reserved band | A strip per section | predictable | wastes rows when nothing is promoted |
| Re-solve, pick better | Two plans | holistic | 2× cost; hides "fresh first" |

**Chosen:** the fill pass.

- **Admission** has its own age rule **before** the window filter, because
  `select()` cuts an aged holdover as `cut_window` and the ranker never sees it.
- **Order:** holdovers by the section's own ranker (`Ranked.score` as a
  tiebreak only, so it survives the ranker rework) → today's unplaced short
  items → archive filler (§6) → pull-quotes (§6).
- **Write path:** a promoted item gets its own entry (finding 4) and a reason
  `{kind: "placement", code: "promoted_holdover", params: {age_days}}`. A new
  reason code needs a contract test and the reason appendix (gated).
- **Internal constants:** gap ≥ 3 rows; at most one promoted item per gap.

## 6. Capability 3 — filler and the soft bottom (dropped)

> **Dropped (ADR-0060).** Nothing here is built or planned. A short page stays
> short: `page_fill` is advisory, and the paper does not invent content to close
> a gap. The case that motivated filler — a module left thin on a slow day — is
> answered by a block's archive fill instead (ADR-0059).

| Option | How | Pros | Costs |
|---|---|---|---|
| **Whole small units** | A brief or line from the section's unplaced items | no clipping; reuses roles | a gap remains when nothing is small enough |
| Clipped brief | Shrink a brief to the gap | always fits | rewrites text (E5) |
| Stretch the last block | Grow a rule or air | cheap | nothing to read |
| **Pull-quotes** | A quote from a story on that page | the classic device | a deterministic pick (E5) |
| Accept the warning | `page_fill` stays advisory | zero risk | every section ends ragged |

**Restraint rules**, which keep filler from feeling forced: fill only when the
gap is ≥ 3 rows; one filler unit per page; the unit covers ≥ 60% of the gap;
never on the paper's last page; never on page 1 below the lead's deck; never
clip body text. After filler, `page_fill` becomes a target (within 1 row)
instead of a warning at 4.

## 7. Capability 4 — the measurement registry

| Option | How | Pros | Risks |
|---|---|---|---|
| Kind registry | `kind → rows` measurer; an unknown kind is an error | explicit, one place | every new kind is a composer change |
| Declared box | The item declares `box.rows` | works for unknown types | a source can under-declare |
| Strategy object | Inject a `Measurer` | testable | a speculative abstraction |
| Fail loud only | Refuse unknown kinds | smallest | new types cannot print |

**Chosen:** a kind registry plus a declared box, clamped to
`[1, rows of one page]`. An unknown kind with no box is measured as a `brief`
and gets a reason `{kind: "measure", code: "unknown_kind", params: {kind}}`;
it never reserves zero rows. `ROLE_TYPE_PX` has no `"story"` fallback: an
unknown unit is an error in tests and the contract gate. `ROLES` name-keying
is done in TASK-DK0091, not here.

**Order:** before any new source type ships (looks design §16.1–§16.5) and
before the new looks (TASK-DK0093), which also edit `measure.py`.

## 8. Capability 5 — arranged layouts

| Option | Verdict |
|---|---|
| Per-block span | Became block **width** (looks design D1). |
| Curated templates | Became **presets** (E6). |
| Authored grid areas | Nice-to-have; looks design §16.9; reopens ADR-0032. |
| Constraint solver | The solver inside authored choices (TASK-DK0076); CP-SAT later (looks design D5). |

## 9. The settings surface

What a reader sees. Everything has a default; a reader can ignore all of it.

What a reader sees. Everything has a default; a reader can ignore all of it.

This table lists what the surface **offers today**, which is not the same as the
plan §10 describes: holdovers (§5) and filler (§6) are not planned (ADR-0060), so
no control for them exists. The `allow_archive` row is the reserved "older items for a
slow-news day" fallback, built at block scope (ADR-0059).

| Where | Setting | Key | Values | Default |
|---|---|---|---|---|
| Paper | Name | `name` | free text | the preset's |
| Paper | Sections | `sections` | add (from a preset), rename, reorder, remove | the preset |
| Paper | What a full section does | `overflow` | `strict` · `continue` (ADR-0047) | `continue` |
| Paper | Page size, margins | `type.page`, `type.margin_mm` | the closed page set; 5–25 mm per edge | Letter, 12 mm |
| Section | Sources | `feed.aliases` | chosen by name | the preset's |
| Section | Tags | `feed.tags` | free text, one word each | the preset's |
| Section | Pages | `pages` | 1–24; the last section may be *As needed* | the preset |
| Section | Look back | `window` | 24 hours · 3 days · 7 days | 7 days |
| Section | Order | `rank` | newest first · starting soonest · source order (`docs/composition.md` §3) | newest first |
| Section | When quiet | `empty` | one sentence, 120 characters at most | "Nothing new today." |
| Block | Order | `blocks` order | drag handle or arrows | the preset |
| Block | Items / Pointers | `max` | 1–30 | the preset |
| Block | Look | `look` | looks design §2 | `auto` |
| Block | Width | `width` | `narrow` · `half` · `wide` · `full` | `auto` |
| Block | Size | `height` | `quarter` · `half` · `page` (ADR-0044) | as needed |
| Block | Also use the archive | `allow_archive` | on · off (ADR-0059) | off |
| Block | Contents targets | `from`, `tags` | the sections it points at, and the tags it keeps (contents look only) | — |

**Author-only keys.** These validate and compose, and the surface deliberately
does not offer them: they are the preset's shape, not a reader's choice. A form
that does not send them keeps the stored value (`layout.ts`).

| Key | What it decides |
|---|---|
| section `cap` | the most items one section may take |
| section `repeat` | reprint the same items every edition |
| section `span`, block `style` | a section's grid span and a block's role |
| block `selection` | the block's own source/tag/media filter |
| `type.family`, `type.weight`, `type.size_px`, `type.leading_px`, `type.column_px` | the paper's frozen typography |

Not settings (internal): the dominance threshold, gap minimums, scoring
weights, budgets.

## 10. The programme: tasks and order

| Order | Task | What | Depends on |
|---|---|---|---|
| 1 | TASK-DK0096 | Fix section matching by tag and type | — |
| 2 | TASK-DK0091 | Facets and the look registry (looks T1) | ADR-0038, ADR-0039 |
| 3 | TASK-DK0092 | Frontend reads facets (looks T2) | DK0091 |
| 4 | TASK-DK0097 | Measurement registry (§7) | DK0091 |
| 5 | TASK-DK0093 | New looks (looks T3) | DK0092, DK0097 |
| 6 | TASK-DK0098 | Layout editor, slice 1 (E2) | DK0096 |
| 7 | TASK-DK0094 | Look and width on a block (looks T4) | DK0093, DK0098 |
| 8 | TASK-DK0095 | "Why here?" (looks T5) | DK0093 |
| 9 | TASK-DK0099 | Digest preset and the dominance rule (§4) | DK0093, DK0098 |
| 10 | TASK-DK0076 | The solver (looks T6) | DK0093, DK0095 |

Tracks 2–5 (looks, backend) and 6 (editor, frontend and API) can run in
parallel after task 1.

**Withdrawn:** TASK-DK0100 (holdovers fill spare space) and TASK-DK0101 (filler
and pull-quotes) are not planned; ADR-0060 records why, and §5/§6 above stand as
the rejected design.

## 11. Proof

Each task lists its test names before code. Programme-level proof:

- The golden `test_deterministic_compose` changes only in the tasks that raise
  `COMPOSER_VERSION`, and each change is reviewed.
- The ADR-0033 benchmark runs in every composition task; the +50% / 1.5 s limit
  (looks design §13) holds across the programme.
- `make verify-full` is the only e2e proof (CI runs no Playwright); every task
  with a frontend change runs it.

## 12. Risks

- **Doc drift again.** E1 corrects three documents; a later change to the
  layout shape must change `composer-design.md` §13 in the same diff. The
  `docs/` doc trigger is gated.
- **Editor scope creep.** Slice 1 has no free positioning, no JSON, no live
  preview. Anything else is a later slice.
- **Holdovers feel stale.** Not applicable: not planned (ADR-0060). If they are
  ever built, the age limit, the per-edition cap and the reason line
  ("From 3 days ago") are the mitigations.
- **Filler feels forced.** This risk is why filler was dropped rather than
  built (ADR-0060): every mitigation was a rule about not looking fake.
