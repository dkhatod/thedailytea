---
id: TASK-DK0075
title: "The composer's extensibility, decided before code"
owner: "Dhruv Khatod"
branch: ""
base: "02d5a31cef507690c97790f4f3e690bbfa2de9f8"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-30"
updated: "2026-11-01"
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

1. Write `docs/composer-extensibility.md`: the findings, the six decisions, the
   five capabilities with their tradeoffs, the settings surface and the
   programme. **Done 2026-11-01.**
2. Draft the ADRs: ADR-0038 (authoring vocabulary and the layout editor),
   ADR-0039 (looks and facets), ADR-0040 (the measurement registry), ADR-0041
   (spare space: holdovers and filler), ADR-0042 (density is a look choice).
3. Create one task per capability, with test names and non-goals before code:
   TASK-DK0096 (matching fix), TASK-DK0097 (measurement registry),
   TASK-DK0098 (layout editor), TASK-DK0099 (digest and dominance),
   TASK-DK0100 (holdovers), TASK-DK0101 (filler). Capability 5 (arranged
   layouts) is the looks track: TASK-DK0091–0095 and TASK-DK0076.
4. Reconcile the vocabulary (E1): correct `docs/composer-design.md` §3.3 and
   §13 to the shape the code reads; shrink `docs/layout-and-rendering.md`
   §1–§4 to a pointer; correct `docs/extension-seams.md` "Layout `style`
   values".
5. Gate docs-only; a human accepts the ADRs.

## Design and alternatives

Moved to `docs/composer-extensibility.md` §2 (findings) and §4–§8 (options
per capability), so the design has one owner. The 2026-10-30 design round is
summarised under Progress.

## Open decisions

None. On 2026-11-01 the owner delegated the six decisions ("you decide, with
reasoning"). They are E1–E6 in `docs/composer-extensibility.md` §3:

1. **Authoring vocabulary:** `docs/composer-design.md` owns it (E1). This
   reverses the draft recommendation: the code implements schema 3, and
   `layout-and-rendering.md` §1–§4 describe schema 2.
2. **Layout editor:** a structured editor is a prerequisite task,
   TASK-DK0098; no raw JSON in the settings UI (E2).
3. **Density:** a look choice, plus a dominance penalty on `lead`/`story`
   blocks with a measured threshold; the digest is a preset (E3).
4. **Promotion:** spare space only; `extend` is not built (E4).
5. **Filler:** whole units and deterministic pull-quotes; no clipping (E5).
6. **Arrangements:** no template mechanism; looks, width, the solver and
   presets (E6).

## Progress

- 2026-10-30: design round held with the owner. Decisions taken: everything the
  reader could reasonably want differently becomes a paper setting; a digest /
  snippet section rather than a bare density weight; promotion bounded by a
  per-edition cap and age gates, never displacing fresh content; filler only when
  it reads native (restraint rules above); the grid solver is a later task
  (TASK-DK0076). Rankers are being reworked in a later task, so promotion is
  defined against "the section's own ranker order", with `Ranked.score` as a
  tiebreak only.
- 2026-11-01: planning finished in one pass. `docs/composer-extensibility.md`
  written; the six open decisions answered (E1–E6); ADR-0038 to ADR-0042
  drafted; the layout vocabulary reconciled across `composer-design.md`,
  `layout-and-rendering.md` and `extension-seams.md`; six capability tasks and
  the five looks tasks created. Two real bugs found while reading the code
  (capture b75c22a0): `feed.types` is ignored and `feed.tags` compares tags
  with the letters of a source name.
- 2026-11-01: the owner accepted ADR-0038 to ADR-0042 and both design
  documents. `docs/looks-and-arrangement-design.md` is accepted too.

## Artifacts

- `docs/composer-extensibility.md` — the design: findings, decisions E1–E6, the
  five capabilities with tradeoffs, the settings surface, the programme.
- `docs/adr/0038-authoring-vocabulary-and-layout-editor.md` (Proposed)
- `docs/adr/0039-looks-and-facets.md` (Proposed)
- `docs/adr/0040-measurement-registry.md` (Proposed)
- `docs/adr/0041-spare-space-holdovers-and-filler.md` (Proposed)
- `docs/adr/0042-density-and-arrangement-are-looks.md` (Proposed)
- Vocabulary corrected: `docs/composer-design.md` (header, §3.2, §3.3, §13),
  `docs/layout-and-rendering.md` (§1–§4), `docs/extension-seams.md` ("Layout
  `style` values").
- Tasks: TASK-DK0096 (matching), TASK-DK0097 (measurement registry),
  TASK-DK0098 (layout editor), TASK-DK0099 (digest and dominance),
  TASK-DK0100 (holdovers), TASK-DK0101 (filler). Looks track:
  TASK-DK0091–TASK-DK0095 and TASK-DK0076.
- Capture b75c22a0 — section matching is broken two ways (probe included).

## Claims

- kind: file_exists
  path: docs/composer-extensibility.md
- kind: file_exists
  path: docs/adr/0041-spare-space-holdovers-and-filler.md
- kind: criterion_met
  criterion: The five capabilities, their options and tradeoffs are recorded
    before any code.
  evidence: `docs/composer-extensibility.md` §4–§8, with a verdict per option.
- kind: criterion_met
  criterion: Every step has a task with its test names written before code.
  evidence: TASK-DK0096–TASK-DK0101 each list their test names under Definition
    or Plan; so do TASK-DK0091–TASK-DK0095 and TASK-DK0076.
- kind: criterion_met
  criterion: The six open decisions are answered, with a reason each.
  evidence: `docs/composer-extensibility.md` §3 (E1–E6) and this file's
    "## Open decisions".
- kind: gate_passed
  gate: docs-only
  command: make verify-docs
  result: pass

## Blockers

- none. A human must accept ADR-0038 to ADR-0042; the code tasks cite them.

## Terminal Status

- **Current state:** READY_FOR_REVIEW. The design, the five ADRs, the
  vocabulary correction and the task breakdown are written. No implementation.
- **Next action:** a human accepts the ADRs, then TASK-DK0096 starts the
  programme.
- **PR:**
- **Merge commit:**
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
