---
governs: backend/app/curated/editor/ backend/app/curated/contracts/breaks.py backend/app/curated/facts/body_text.py backend/app/services/curated_compose.py
verified: 2026-12-22
---

# Composition decisions: inputs, stories, cuts and pictures

| | |
|---|---|
| **Status** | As built on 2 December 2026. Recheck the named callers when the code changes. |
| **Audience** | Contributors who need to trace an editorial or picture decision to the reader. |
| **Source of truth for** | The current boundaries described below. An accepted ADR records a decision; it does not by itself prove a later caller uses it. |

Start with [`composition-engine.md`](composition-engine.md) for the full pipeline. Use
[`composition-engine-operating.md`](composition-engine-operating.md) to choose an end-to-end probe and
[`composition-engine-gaps.md`](composition-engine-gaps.md) for recorded limitations. Code paths below
are relative to `backend/app/` unless stated otherwise.

## What reaches the editor

`repositories/editions.py` loads stored versions and applies availability rules, including the
whole-body/paywall verdict and past events. `services/curated_compose.py` builds facts and calls
`services/source_cap.py::cap_source_pool` to keep each source's newest versions, recording overflow
as `pool.source_cap` before facts are built; an item that cannot produce facts is left out with a
reason. The editor cannot select an item excluded before its pool. These checks establish
availability and printability, not source credibility or factual accuracy.

The editor's `Edition` supports a preset, favourites, desk-room choices, source treatments and history
(`curated/editor/types.py`). The production service's `_edition` supplies the default preset, no
favourites, the paper's chosen desk rooms/hidden/order from `paper_sections`, source desks and
treatments, and featured/opened history. The editor's supported inputs are not all wired to this caller. A `list_only` source remains eligible for
rows but not features; `always_feature` prioritizes eligible candidates without overriding the other
gates or the budget (`curated/editor/treatment.py`, `curated/editor/select.py`). The service passes
the worker's `trigger`, `slot` and pinned schedule zone to
`services/edition_header.py::edition_header`, whose `services/edition_day.py::local_date` decides the
stored paper-local day ([Time and the press clock](composition-engine.md#time-and-the-press-clock)).

The five editorial signals are favourite, continuity, rarity, freshness and sitting fit
(`curated/editor/signals.py`). Style rows price them; a signal without the fact needed for its reason
cannot claim it. Feature selection, the lead and page form are distinct: the lead's rank is the editor's weight
alone (`curated/editor/lead.py`, re-exported by `order.py`), and a plate chooses the form the page
draws, never admits or demotes a candidate (ADR-0123 decision 3) — picture capacity is recorded
beside the rank as a form fact, and is not one of the five feature signals. Source and kind
penalties encourage variety; they are not a guarantee of it.

## Duplicate, story, desk and pairing are different relationships

| Relationship | Owner | Decision |
|---|---|---|
| Duplicate | `curated/editor/dedup.py` | Merge matching records under its title/summary, catalogue or event rules. |
| Story | `curated/editor/stories.py`, `curated/editor/story_assembly.py` | Group cross-source coverage around a principal using lexical overlap and time/identity guards. Keep each member's own headline. |
| Desk | `curated/editor/desks.py` | Route material to a reader-facing section using source, shape and style rules. A shared desk does not establish a shared event. |
| Pairing | `curated/editor/order.py` | Put eligible related items with a feature, preferring a creator or series match before the same-kind/day fallback. |
| Exhibit | `curated/flow/section_exhibits.py` | Stage a qualifying pictured suite in a desk. This is not the story matcher. |

The story matcher uses weighted title/deck tokens and pool document frequency. Candidates must match
the principal directly; matching a member alone does not extend the group. It is not an embedding
model and can miss paraphrases. The desk-plan integration is in `curated/editor/desk_plan.py`. See
`backend/tests/test_curated_stories.py` for examples, not a production accuracy guarantee.

Under the one-home rule (#129)
a story is not a second home: no cross-source story/event synthesis is added in this PR, and
continuations are typed labelled pointers, not another selection.

## How an article ends

The editorial cut and a physical page break answer different questions. A cut chooses the printed
prefix; column and page flow place that prefix. An article can span pages before its printed end.

1. `curated/facts/body_text.py` identifies a body start. `curated/editor/cut.py` checks the item's text
   and length facts before offering an editorial cut.
2. `curated/contracts/breaks.py` states legal **paragraph-end** boundaries and their signals. It
   rejects a colon ending and requires a later word-bearing paragraph. A sentence end is a signal at a
   paragraph boundary, not a general sentence splitter. Topic shift uses lexical overlap.
3. `curated/editor/cut.py` applies the style's floors, limits and good-ending signals. It orders the
   surviving offered endings latest first. If none qualifies, it can refuse the cut with a reason.
4. `curated/flow/main_article.py` estimates fit among offered endings. The compose/settle pass then
   considers actual page results. `curated/flow/compose_settle.py` can lower a cut to a legal paragraph
   end outside the editor's offered list when settling page constraints. Do not assume every settled
   end has all the editor's preferred signals.
5. `curated/flow/cut_trace.py` records the printed body and reasons. The first frame supplies ending
   decisions to later frames; each frame has its own layout. A More continuation is a typed pointer,
   not a second home; the article reader does not promise a boundary-aware jump.

The active style owns the policy values; read `curated/styles/magazine/rules.json` rather than an older
ADR for current numbers. The accepted ADRs explain the design, but the settle code is the authority for
the current fallback.

## How pictures inform the page

The picture path is not a single model or a required sequence for every item:

- Source adapters state available pictures and renditions. `curated/facts/picture_sizes.py` and
  `curated/flow/picture_width.py` help choose a file that can hold the requested placement.
- `core/subject_mask.py` can measure a subject. `core/matte.py` handles a separate cut-out/matte
  operation. A subject location and a clean alpha plate are different facts.
- `curated/contracts/windows.py` and `curated/facts/picture_crop.py` choose crop windows using the
  picture's available facts; `curated/flow/pick_and_crop.py` evaluates candidates for a placement.
  When a crop cannot preserve required material, a whole-frame fit is one possible outcome.
- `core/upscale.py` provides a budgeted 4× enlargement path for eligible inputs. The current
  `_state_enlargement` in `services/picture_passes.py` can store derived bytes, and
  `services/pictures.py` can serve them. The older enlargement ADR documents a prior approach; use the
  code for the current threshold and storage behavior. Larger dimensions do not alone prove quality.

Model availability, budgets and source facts determine which passes run. A plan or an ADR is not proof
that a derived picture was produced or rendered in a particular edition. ADR-0125 states the
cut-out's item-scoped delivery boundary and the browser verification deferred by that work.

Picture selection refusals are structured reasons owned by these steps and ADR-0121; the refusal
catalogue lives in [`picture-facts.md`](picture-facts.md).

## What confirms the result

The composer stores a frame-specific `PagePlan` with measured primitives, reading order, provenance and
reasons. Publish also stores the deterministic `artifact_manifest` (style/source snapshot hashes,
plan/wire digests and font/native-face digests; physical font-byte pinning remains B3). The reader
draws the stored plan through the signed-in SvelteKit/internal API path. The critic
reads the plan and style and reports findings; a finding is not itself a repair or proof that a bad
edition was blocked. A plan test, a stored-plan API check and an authenticated reader check prove
different boundaries. The operating guide names the commands and their limits.
