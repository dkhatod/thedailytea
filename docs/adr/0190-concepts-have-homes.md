# 0190 — Concepts have homes: the app is organised by concept, found by index

- **Status:** Proposed (staged; stage 0 is additive and lands with PR #126)
- **Date:** 2026-12-13
- **Extends:** ADR 0088's "choices are data, procedures are code"; ADR 0121's one-negotiation rule;
  [ADR-0189](0189-the-harness-is-a-package-discovered-by-data.md), which applies this ADR to the
  harness itself (the harness is a consumer, not an exception).
- **Owner:** architecture

## Context, measured on 13 Dec

Every number below was counted, not remembered.

| measurement | value | what it means |
|---|---|---|
| `frontend/src/lib/ui/` | **0 files** | there is no home for a visual primitive |
| component families by suffix | `Card` **5**, `Menu` **3**, `List` **3**, `Sheet` **2** (same filename, two directories), `Tabs` **2**, `Panel` **2**, `Row` **2** | the same concept is rebuilt per feature, under a name that pretends it is generic |
| `frontend/src/lib/` top level | 20+ directories, all features (`paper`, `reader`, `settings`, `studies`, `atlas`, …) | a new agent cannot tell a concept from a feature from a page |
| backend `app/services/*.py` | **76** modules, one with **22** verbs | "service" names a place, not an operation |
| a lane asked for a card | rebuilt one | because nothing in the repo says one exists |

A lane that has never seen this repo and is asked for "a card in settings" fails in a predictable
way: it greps, finds three cards, assumes they are local, writes a fourth. That is not a lane
failure. The structure gave it no concept to find and no name to guess.

## Decision

**1. Three kinds of code, three homes, and one direction of import.**

```
frontend/src/lib/
  ui/            visual primitives: Card, Sheet, Menu, Badge, Pill, Field, Tabs
                 presentational only: props in, events out, no fetch, no store, no domain noun
  concepts/      domain-presentational: ReasonBadge, SourceRow, DeskWarning, PageStatus
                 may import ui/ and lib/api types; may not import a feature
  <feature>/     paper/, reader/, settings/, studies/, atlas/ …
                 composes concepts; may not import another feature
backend/app/
  core/          pure domain vocabulary and math (reason, matte, plan, negotiation)
  services/      one verb per module: save_source.py, not sources.py
  repositories/ compositions/ api/   unchanged; import only downward
```

`import-linter` enforces the direction in both trees. A feature importing a feature is a gate
failure, not a review note — it is the only thing that stops the next `Sheet.svelte` from existing
twice.

**2. A concept file has a contract, and it is short.**

One concept per file; the filename **is** the concept name; the docstring's first line says what it
is for in one sentence; the public surface (props / signature) is the whole API; it takes **data**,
never a callback that fetches; it holds no ambient state; it stays under the size ceiling. A concept
that needs a second responsibility is two concepts.

**3. Promotion and deletion by count. No speculative abstraction.**

- **≥2 copies, or ≥2 consumers** → it is a concept: it gets a home, a name, a purpose line.
- **1 consumer** → keep it inline. Premature generalisation is the expensive failure mode, and the
  count is the guard, not taste.
- **0 consumers, 0 copies** → delete it. `check_dead_names.py` already finds the symbol; this adds
  the file.

The detector reports the counts; a human names the concept. The gate refuses a **new** family (a
suffix shared by two files) with no shared home and no stated reason.

**4. One index, generated, and a one-call question.**

`docs/concepts.md` is generated from the AST, the Svelte parse and the import graph — precedent
`scripts/gen_schema_doc.py` — and a test fails when it is stale. One row per concept:
`name · path::symbol · purpose · consumers · owner area · size`.

`tdt-find <term>` answers what a lane actually asks — *"is there already a thing for this?"* — ranked
by consumers, in one call. A lane's KICKOFF names the concepts it reuses, or the reason none exist;
that sentence is the difference between scaffolding and rebuilding.

**5. Dynamic extension happens at declared seams, as data.**

The product stays extensible without patching core because every seam declares a spec that data
fills: style rows (designer-tuned values), report specs (the harness), providers, reason kinds, and
the plugin SDK — which already forbids plugins from importing internals. **Adding a capability is a
spec instance, never a branch in a core module.** The two proofs from AGENTS.md apply here word for
word: change data alone and the output changes; a second desk or source uses it with data alone.

**6. Lean operations are verbs, not places.** A service module owns one operation with a pure
function at its centre and a thin I/O edge. `services/sources.py` with 13 verbs becomes the verbs it
actually implements. Split by responsibility, never by line count.

## Adoption boundary: standards now, unification later

This ADR is a **standard**, not a work order. What binds the moment it merges, with no file moved:

1. **Names.** A file is named for its concept. A generic suffix (`Card`, `Sheet`, `Menu`) may only be
   used by a component that is genuinely generic; a feature-specific one carries its feature in the
   name (`ReaderSheet`, not `Sheet`). New code obeys this; existing files keep their names until
   their stage.
2. **Purpose line.** The first line of a module docstring, `README` or component header says what the
   thing is for, in one sentence, in the reader's language.
3. **Direction of import.** New code imports downward only: feature → concepts → ui/core. Nobody
   adds a feature→feature import, and no new file lives outside the three kinds.
4. **The ≥2 rule.** Nothing is promoted to a shared concept with one consumer, and nothing dead is
   kept "for later". New code is written inline until the second consumer exists.
5. **One verb per new service module**, and data over branches at every seam.

What explicitly **does not** happen here, and belongs to a separate PR per stage: creating `ui/` or
`concepts/`, moving files, deleting duplicates, splitting existing service modules, renaming
`Sheet.svelte`, or adding import contracts for existing edges. The detector (stage 0) may land and
report; it may not block a merge on unifications nobody has agreed to do yet.

## Working list: what we keep, what waits, what goes

Counts are by name reference across `.svelte`/`.ts` (approximate by construction; the stage-0
detector replaces them with import-graph numbers). Dispositions are proposals to review, not
commitments.

| family | files | refs | disposition | reason |
|---|---|---|---|---|
| `Card` | 5 | 16 | **promote (stage 1)** | the clearest contract: a bordered surface holding one unit; variants are data |
| `Sheet` | 2 same-named + `PlacedSheet` | wide | **resolve the name, then promote (stage 2)** | two files with one name is the defect this ADR exists for; behaviour differences need the render proof |
| `Menu` | 3 | 4 | **defer, then promote the behaviour only** | menus differ by content; the shared part is positioning, focus and dismissal, not items |
| `List` | 3 | 6 | **keep, rename** | `SectionList`/`IndexList`/`MarksList` are content shapes wearing a generic suffix — a false generic name is worse than a duplicate |
| `Tabs` | 2 | 2 | **defer** | small and cheap; two consumers is the threshold, not an emergency |
| `Panel` | 2 | 4 | **keep, rename** | `WeatherPanel`/`ReferencePanel` are feature concepts |
| `Row` | 2 | 44 | **keep both** | `Row` is generic; `ConfigFieldRow` is a config concept that happens to end in `Row` |
| `services/*.py` with many verbs | 76 modules | — | **grandfather, split by verb (stage 3)** | only the three worst are worth the churn now |

## Consequences

- **Churn, deliberately bounded.** Stage 1 through 4 touch files; each stage is independently
  revertable and none of them changes a public contract. No big-bang move, and nothing in this PR.
- **A review cost we accept:** naming a concept is a judgement, and a bad name is worse than a
  duplicate. The count rule decides *when*, a human decides *what*, and the ledger makes a wrong
  name visible (consumers scatter, the purpose line stops being true).
- **The risk we are guarding against:** an abstraction with one consumer is a liability. The ≥2 rule
  is the whole defence, and it must not be waived in review.

## The judge

1. **`tdt-find` answers ten sampled questions**, each as the first hit with consumers named: card,
   sheet, reason kind, knob, negotiation, report spec, plugin hook, desk, source row, page status.
2. **Family copies = 1** for `Card`, `Menu`, `Sheet`, `List`, `Tabs` — and the duplicate
   `Sheet.svelte` filename is resolved to one home.
3. **A feature→feature import fails the gate**, proved by applying one and watching `import-linter`
   go red with the named contract.
4. **Two desks use the shared concept with data alone** — the settings and reader cards, rendered in
   the real reader at 100%, with the diff touching only the call site.
5. **Five consecutive new lanes** name the concepts they reused in their KICKOFF; a lane that
   rebuilds an existing concept is a finding against the index, not against the lane.
6. **Shape moves on real churn:** `repo-shape --since 30d` shows the ten most-churned modules and
   their fan-in, and no new module sits above the ceiling.

## Staging

- **Stage 0 (additive, this PR).** The detector and the ledger: concept extraction, `docs/concepts.md`,
  `tdt-find`, family/UNHOMED reporting, staleness test. No moves, no renames.
- **Stage 1 (first exemplar).** `ui/Card.svelte` + `ui/Sheet.svelte` from the measured copies, with
  the two-desk proof and the reader render. Small, visible, and it teaches the shape to everything
  that follows.
- **Stage 2 (frontend homes).** Create `ui/` and `concepts/`, move by family, add the import-linter
  contracts, delete the duplicates.
- **Stage 3 (backend verbs).** Split the three service modules with the most unrelated verbs; add the
  verb-per-module rule to the architecture guards.
- **Stage 4 (seams as data).** Declare the remaining seams (reason kinds, providers) as specs, and
  add the second-consumer proof to each.

## What this is not

- Not a design-system rewrite. No tokens, no theme engine, no component library version.
- Not a rename of public contracts or database objects.
- Not "make everything shared": most code should stay in its feature, and the ≥2 rule is what keeps
  that true.

## Provisional

The `ui/` versus `concepts/` split is the part most likely to be wrong. If a component needs a domain
noun to be useful (a `ReasonBadge` that must know a reason kind), it belongs in `concepts/`; if a
concept ends up with exactly one feature consumer it returns inline and the ledger records why.
