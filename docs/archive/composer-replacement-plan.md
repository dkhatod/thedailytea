> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# Replacing the composer: a migration plan (revised)

> **Superseded: [ADR-0072](../adr/0072-composition-architecture-draft.md) decided to build
> alongside, and [ADR-0073](../adr/0073-the-printed-page-is-the-witness.md) makes the printed page
> the witness.** Kept as the record of the replacement that was considered.
>
> **Status:** proposal, January 2027, **revised after an outside review**. Companion to
> [ADR-0071](../adr/0071-a-composition-stance-proposal.md) and
> [`docs/paper-stance-build.md`](../paper-stance-build.md).
>
> The first draft of this plan jumped from a visual direction to an engine and a rollout
> schedule. The review found six things that did not hold. This revision records the
> corrections, most of which change the order of work rather than the ambition.

## What the review changed

| finding | what was wrong | what this plan does now |
|---|---|---|
| `editions.plan` does not exist | the storage contract was assumed, not designed | §2 defines a versioned composition artifact, its relationship to `edition_items`, and its migration |
| "switch at one function" understates coupling | `services/selection.py` imports `arrange`, `layout`, `feed`, `pipeline`; `compose.py` is 716 lines of orchestration | §3 extracts a typed boundary as a prerequisite task, and replaces the env-var switch with an operator-controlled precedence |
| the reuse/retire table confuses modules with capabilities | `page_check` checks a grid `PageSnapshot`; `contents` is solver-bound; `split` preserves block ranges; `recovery`/`release` guard a claims-vs-print invariant | §4 is a capability table with acceptance tests; disposal decisions move *after* the vertical slice |
| the archive promise is stronger than the design | frozen plan + stance is necessary, not sufficient | §5 states three levels of fidelity and promises the first, designs for the second |
| the shadow gate both over- and under-compares | "same blocks in order" conflicts with a paper that may legitimately reorganise; and two DB reads cannot be compared | §6 splits hard invariants from editorial differences and freezes the inputs |
| the banker optimises for the wrong thing | "within two rows of capacity" became the definition of good | §7 reorders: editorial justification first, fit last; never trade type size; a quiet page may be right |

## 1. The goal, restated

Composition is a product experience, not an implementation detail: it turns
unpredictable source material into a paper that feels authored, legible, varied,
navigable and recognisably yours, every day.

The foundation that makes that possible is **not** a big engine. It is a small set of
well-owned responsibilities that let more than one strategy compose a paper, prove what
it produced, and evolve without breaking the reader or the archive.

Five concerns, each with one owner and its own tests:

1. **Material** — immutable source versions, structure, media, provenance.
2. **Editorial intent** — lead, scan, reference, continue, defer, and why.
3. **Composition** — one strategy turning intent into a format-specific, bounded plan.
4. **Proof** — source accounting, constraints, rendered fit, accessibility, diagnostics.
5. **Experience** — reader navigation, typography, interaction, archived rendering.

No plugin framework, no universal intermediate representation. The boundary stays as
small as the first two real strategies require.

## 2. The storage contract (designed, not assumed)

**Finding:** there is no `editions.plan`. `editions` carries `frozen_layout`,
`frozen_sources`, `geometry`, `type_spec`, `layout_schema`, `page_count`,
`composer_version`, `layout_schema`; the printed paper lives in `edition_items` rows
(`page`, `row`, `col`, `col_span`, `row_span`, `block_start`, `block_end`, `part`,
`parts`, `continues_on_page`, `continued_from_page`, `lines`). The API reconstructs a
response from those rows, and the reader draws one placement per grid cell.

That means the new plan cannot "go into the existing JSON". It needs a contract.

### The artifact

Add one nullable column, written once at publish:

```sql
ALTER TABLE editions ADD COLUMN frozen_composition JSONB;
ALTER TABLE editions ADD COLUMN composition_schema SMALLINT;
```

`frozen_composition` is **versioned and self-describing**:

```json
{
  "schema": 1,
  "strategy": "stance",
  "strategy_version": "broadside-1",
  "stance": {"id": "broadside", "version": 3},
  "format": {"name": "a4", "width_px": 794, "height_px": 1123, "dpi": 96},
  "renderer": {"name": "paper-surface", "version": 2},
  "type": {"scale_id": "tea-10", "body_px": 15.0, "leading": 1.5, "grid_px": 22.5},
  "pages": [
    {"number": 1, "archetype": "front", "devices": ["band", "placard"], "regions": [
      {"kind": "body", "item": "…", "version": "…", "blocks": [0, 12], "columns": 3,
       "role": "lead", "banker": {"chosen": "pull_quote", "rows_free": 1}}
    ]}
  ],
  "decisions": [{"kind": "page", "code": "banked", "params": {}}],
  "introspection": {"coverage": {"printed": 144, "source": 144}}
}
```

### Frozen versus derived

| frozen at publish | derived at read |
|---|---|
| source version ids, order, block ranges | current image availability (media is stored as URLs) |
| page sequence, archetype, devices, regions | seen/read state |
| decisions and reasons | navigation affordances |
| geometry, type scale id, stance id + version, renderer version | reader's own settings |

### Relationship to `edition_items`

`edition_items` stays the **authoritative list of what was selected and printed** —
it carries `reasons`, seen-state seeds and the paywall decisions, and other features
read it. The composition artifact references those rows by `item_version_id` and range;
it does not duplicate their meaning.

- **New editions** write both: rows (for selection/seen state and the legacy renderer)
  and `frozen_composition` (for the new renderer and for the archive).
- **Old editions** keep `frozen_composition = null` and render through the legacy path.
  Nothing is backfilled; the archive renders old papers the way they were published.
- **Cuts** stay in `edition_cuts` and are also referenced from `decisions`.

### Tests this contract must pass

1. An edition published before the change is retrieved and rendered by the legacy path,
   untouched.
2. An edition published after the change is retrieved and rendered by the new path from
   `frozen_composition` alone, plus item versions and images.
3. Re-reading an archived edition after a stance file changes returns the frozen stance,
   not the current one.
4. A missing image degrades visibly (a caption, a placeholder) rather than breaking the
   page.

## 3. The seam (extracted, then proven)

**Finding:** `services/compose.py` is 716 lines that coordinate selection and claims,
contents reservation, solving, recovery and duplicate release, resolving contents against
final placements, cuts, reasons, seen state and persistence. `services/selection.py`
imports `composition.arrange`, `composition.layout`, `composition.feed` and
`composition.pipeline`. There is no single function to switch at yet.

### Prerequisite: T0, the boundary

Define narrow typed inputs and outputs, and move the shared facts out of the modules the
old packer owns:

```text
frozen sources + selection decision + settings + stance + format + facts
        ↓  CompositionInput
one strategy  (legacy | stance)
        ↓  CompositionOutput
versioned plan + decisions + diagnostics
        ↓
proof + rendering + persistence
```

Concretely:

- `CompositionInput`: frozen source snapshot, the selection decision (kept as-is), the
  reader's settings, the stance id, the format, the clock, and the facts both strategies
  need (item shapes, picture aspects, paywall verdicts).
- `CompositionOutput`: `frozen_composition`, plus a diagnostics record (rows planned vs
  drawn, banker decisions, refusals).
- `selection.py` stops importing `arrange`/`layout`; the types it needs (section, block,
  quota) move to `composition/facts.py` — a module owned by neither strategy.

T0 is a task with its own tests before any strategy work: *the same selection decision
feeds both strategies without either importing the other's internals.*

### Rollout is an operator decision, not an env var

Precedence, highest first:

1. **profile override** (a row on the profile, set by an operator): `stance`, `legacy`,
   `shadow-only`.
2. **global default** (config): `legacy` until the gates pass.
3. **fallback**: `legacy`.

Whoever is testing gets `stance` on their own profile; nobody else changes. The switch is
one row, auditable, and reversible without a deploy.

## 4. Capabilities, not modules

Disposal decisions happen **after** the vertical slice. Before that, only capabilities and
their acceptance tests exist.

| capability | where it lives today | acceptance test | provisional decision |
|---|---|---|---|
| source accounting (every block printed, omitted, or pointed) | `plan.py`, `edition_writer.py`, `plan.py` coverage | count matches frozen source; every omission named | reuse |
| paywall policy | `paywall.py` | nothing paid prints; nothing unverified prints silently | reuse unchanged |
| text measurement | `measure.py`, `typography.py` | line counts match the browser within tolerance | reuse, extend with the ten-step scale and baseline grid |
| **block-range preservation on continuation** | `split.py` | a continued story prints each source range exactly once, in order | **capability required**; code may be rewritten, the invariant may not be dropped |
| **claims vs print** (a selected-but-unprinted item must not suppress a printable alternative) | `recovery.py`, `release.py` | no case where an unprinted selection starves a printable item | **capability required**; the new design may avoid the extra passes, but must prove the invariant |
| contract conformance | `page_check.py` over `PageSnapshot` (grid placements) | a page's rule set holds on the drawn page | **reuse the rules, not the snapshot**; the new page model needs its own snapshot type |
| reference index / contents | `contents.py` (bound to solver layout and geometry) | pointers resolve to printed pages | evaluate after the slice; the placard/roll device may reuse its row logic |
| preview sketch with synthetic supply | `sketch.py` | preview does not look like a promise | **product decision**, not decided by this migration |
| grid placement rows | `edition_items`, `edition_writer.py` | old editions render | keep for legacy editions and selection facts |
| packing (arrange/layout/sheet/walk*) | `composition/` | — | replaced *if* the slice shows it must be |

## 5. The archive promise, stated honestly

Frozen plan and stance are necessary, not sufficient: appearance also depends on renderer
code, CSS, fonts, image availability and viewport.

Three levels, and we choose the first:

1. **Semantic and structural fidelity — promised.** The same source versions, order,
   decisions, page content and navigation are retrievable for any edition, forever.
2. **Visual fidelity within a defined environment — designed for.** A versioned renderer,
   pinned fonts and CSS per renderer version, and the frozen geometry. Where an asset is
   gone, the page degrades visibly, with the caption and the credit intact.
3. **Pixel-exact reproduction — not promised.** It would require a preserved rendering
   environment or a stored image; we will consider it only if a product need appears and
   we can test it.

**Formats are separate plans.** A4 and phone paginate differently, so each published
edition freezes one plan per format it was published in, and every archive link names the
plan and the format it refers to. "One adaptive plan" is not assumed.

## 6. The shadow gate, split in two

The first draft compared too much (block identity in order) and too little (two
independently changing reads). Both are fixed:

**Same frozen inputs.** A shadow run reads one snapshot — selection decision, clock,
source versions, settings, seen state — and feeds it to both strategies. Two separate
reads make every difference unexplainable.

**Hard invariants (a difference blocks the rollout):**

- the same authorised source snapshot and paywall policy;
- no invented or unattributed material;
- no accidental loss, duplication, inaccessible continuation, or clipping;
- every printed range, intentional omission, pointer and deferred item is accounted for;
- no incorrect seen-state or claim changes;
- no cross-user data exposure;
- a failed shadow run cannot affect the published edition.

**Editorial differences (reported, not failed):** story order, prominence, page role,
grouping, imagery, quiet space, and intentional summaries. Each difference is reported
with its structured reason, so a human can judge it.

**Sequencing fix:** the renderer cannot come after the shadow wiring — a shadow run has
to prove *rendered* fit. The renderer moves into the slice, before any shadow gate.

## 7. The banker, reordered

**Finding:** "within two rows of capacity" became the definition of a good page. That is
the wrong objective, and it can produce a template made of pull quotes.

The banker's priority is now:

1. **Is the device editorially justified and source-faithful?** A pull quote must be
   verbatim *and* anchored to its context (the paragraph it came from, shown on demand); a
   statistic must carry its unit, qualifier or date, or it is not used.
2. **Does it improve hierarchy, rhythm or comprehension on this page?**
3. **Does it satisfy the format's constraints?**
4. **If no candidate earns its place, the page ends honestly without one.**

Consequences:

- The two-row target is a **diagnostic**, not the goal. Deliberate air is legal and is
  recorded as `{kind: page, code: air-by-design, params: {rows, why}}`.
- **Type size is never traded for fit.** Content that cannot fit within the reading
  constraints gets a continuation, a different format, or an explicit refusal.
- A quiet page is a valid outcome, and the gesture budget (2/3/4 by length, never
  adjacent) exists so gestures stay scarce.

## 8. Proof: a hostile corpus, not three goldens

Three goldens are regression fixtures, not evidence. The corpus must be small and
deliberately unkind:

- sparse and image-free days; image-heavy and mixed-media days;
- many short items; long narrative articles; indivisible blocks;
- a structured directory (the meetup item); difficult headings, links, lists, quotes and
  character sets; paywalled or unavailable material;
- narrow and wide formats, larger reader text, and browser zoom.

For each, assert what the **reader receives**, not the planned rectangles: nothing
overlaps or clips; keyboard and reading order agree; headings, links and continuations
stay navigable; source ranges and devices are attributable; failures produce a named,
safe outcome; runtime and memory stay inside an agreed budget on large editions.

Automated critics catch known patterns; the owner's own read of consecutive editions is
still the only evidence that a paper is inviting.

## 8b. The comparison pack must be honest about what it compares

Two corrections that block any comparison:

Read [`docs/baseline-provenance.md`](../baseline-provenance.md) first: it separates an
**A published-edition render** from a **B full input replay** from an **A′ workbench plan
render**, and requires each comparison to declare which one it ran, with its code revision,
whether selection and ranking ran, its reader route and viewport, and its result or refusal.

1. **The baseline artefact in `docs/studies/` is a workbench prototype.** Its own title is
   "Spread composition" — it is `scripts/composition_workbench/plan_render.py` output, not
   the shipped composer and not the reader. A production baseline must come from the app
   and the reader on the same frozen input; if the production path refuses a corpus, that
   refusal is the finding, not a reason to substitute a diagnostic plan.
2. **The workbench distinguishes production-default from production-solver**
   (`scripts/composition_workbench/README.md`); the production-solver runs the real layout
   solve but not production selection or ranking. Any parity claim must say which it ran.

The evidence pack also cites the accepted and proposed decisions that already bind the
work, so the comparison cannot silently contradict them:

| ADR | status | why it is in the pack |
|---|---|---|
| ADR-0060 no filler | accepted | a short page beats invented content; unexplained air while material remains is the defect |
| ADR-0062 page limit, complete stories | accepted | under a limit, full stories print or are omitted with reasons; omitted items are not marked seen |
| ADR-0063 body indices on plate removal | accepted | removing a picture must not renumber the source body |
| ADR-0064 a page may end short | proposed | fill percentage is not artistic quality; its voice algorithm is a proposal |
| ADR-0065 summaries are pointers | proposed | a brief may point at a story without counting as a duplicate |
| ADR-0066 looks require recomposition | proposed | a type or geometry change needs remeasurement |
| ADR-0067 measured devices | proposed, unrefined | asks what a bleed or ink field costs; do not implement from the draft |
| ADR-0068 source chrome | proposed | boilerplate is not promoted to a headline or a quote |
| ADR-0070 body completeness | **accepted** | the *other* 0070. The stance proposal is ADR-0071, renumbered to end the collision |
| ADR-0071 composition stance | proposed | this direction, including the reader's re-roll and the frozen stance |

## 9. Four hypotheses, not one plan

The title of this document is misleading, and the review is right to say so. "Replacing
the composer" presumes the answer. What we actually have is four hypotheses about how to
get a paper that feels authored, and we have not yet earned the evidence to choose.

| option | what it means | strength | risk | what would prove it |
|---|---|---|---|---|
| **A · Evolve the current composer** | extend its page decisions and renderer where they block the design | reuses correctness, integration, archives | the grid and the packer's assumptions keep constraining the design | a targeted change produces one *designed* page sequence on real material without fighting the contract |
| **B · Replace only the composition core** | keep selection, accounting, publishing; change how pages are planned | artistic freedom without rebuilding the product | the seam may be harder to extract than it looks | the boundary can be extracted and both strategies consume one selection decision |
| **C · Build a new composition path beside it** | new planning model and renderer, dual-run | freedom to rethink the experience end to end | duplication, migration cost, premature architecture | the slice proves the new path and the comparison proves it is better |
| **D · Hybrid experience** | different treatments by material: a composed front, a navigable reference section, a photo essay | matches how material actually differs | consistency if there is no edition-wide direction | a hybrid edition judges better than a single-strategy one on the same material |

None of these is "optimal" today. The rest of this section is the evidence that would
choose between them, and the task order changes accordingly.

## 10. Evidence first: a probe, not a program

### Step E1 · Freeze an input set (half a day)

First capture **A** — an existing published edition rendered through the real reader, with
the provenance block — before any B bundle. `export_edition.py` gives selected material
(A′), not a candidate pool, so it cannot support B on its own.

Four days of real material, frozen as snapshots so neither strategy can be blamed on a
changing database:

1. **a strong narrative lead** (the long read);
2. **the directory** (the 1,580-block meetup item);
3. **an image-heavy day** (three or more usable pictures);
4. **a sparse day** (two or three short items, no pictures).

Each snapshot records: source versions, section settings, stance, format, clock, seen
state, paywall verdicts. The same snapshot feeds every experiment below.

### Step E2 · Probe what the current system can express (one day)

For each snapshot, produce the best edition the current composer can make, in the real
reader, at A4 and phone. Then answer, in writing, with page references:

- **E2.1** What can it already express? (name the pages that work)
- **E2.2** What desired result can it *not* express? (name the page and the reason: a
  grid assumption, a block style, a missing device, a type floor)
- **E2.3** Is each limitation a **contract** limitation (the page model) or a
  **composition** limitation (the strategy)?

A limitation that turns out to be composition — "it fills pages instead of deciding
them" — argues for B or C. A limitation that is the contract — "a page cannot be a
poster" — argues for C or for a contract revision with its own ADR.

### Step E3 · Try the smallest targeted change (one to two days)

Take the single most valuable limitation from E2 and change the least that removes it,
inside the current composer. No new artifact, no new strategy, no boundary. If the result
reaches the desired page, option A has evidence and the rest of this document is moot.

### Step E4 · Slice only if E3 is not enough

The slice is the same one described before, but now its scope is set by E2/E3: one stance,
three to five pages (cover, lead, continuation, a quiet page, a close), the real reader, two
widths, one deliberate failure case. It must pass the hard invariants and the *experience*
questions from the north star, not only the mechanical ones.

### Step E5 · Extract the boundary from the slice

CompositionInput / CompositionOutput, the facts module, and the write path are extracted
**after** the slice exists, from what the slice actually needed. A boundary designed
around a second strategy before that strategy exists is a guess wearing a type signature.

## 11. Task order, revised

| # | task | exit criterion | kills which option |
|---|---|---|---|
| E1 | freeze the four input snapshots | four snapshots replay identically | — |
| E2 | probe the current system | a written list of contract vs composition limitations, with pages | — |
| E3 | smallest targeted change | the valuable limitation is gone, or a reason it cannot be | may settle **A** |
| E4 | the slice (if E3 fails) | renders in the real reader, passes hard invariants and the experience questions | may settle **B** or **C** |
| E5 | extract the boundary from the slice | both paths consume one selection decision | prerequisite for B or C |
| E6 | the composition artifact (only if a second strategy exists) | old and new editions render through their own paths | required by B and C |
| E7 | stance data + banker | no page trades type size; every device justified or absent | shared by A, B, C |
| E8 | shadow comparison on frozen inputs | hard invariants equal; editorial differences reported | required by B and C |
| E9 | decision ADR: A, B, C or D | the ADR cites E2–E4 evidence page by page | — |

**Deletion of legacy modules is not in this plan.** It is a separate decision, taken only
if E9 chooses B or C *and* the archive path is proven. Removing working code is a
consequence of evidence, not a milestone.

## 12. What would make me abandon the new path

Stated up front, so the plan can lose:

- E3 produces the designed sequence with a targeted change → **A**, and the stance engine
  is shelved (its studies remain as the design reference).
- E2 shows the limitation is the page *contract*, not the strategy, and a contract
  revision is acceptable → **contract ADR** instead of a new engine.
- E4's slice fails the experience questions on the real reader → the direction is wrong,
  not the implementation, and we return to the studies.
