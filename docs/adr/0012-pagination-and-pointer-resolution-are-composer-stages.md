# ADR-0012: Pagination and pointer resolution are composer stages

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

| | |
|---|---|
| **Status** | Accepted |
| **Related** | `docs/decisions.md` #21; `docs/composition.md` §2; `docs/layout-and-rendering.md` §3 |
| **Gated** | Yes — blocks sub-project 3 planning; couples sub-projects 3 and 4 |

## Context

The composer's stage list was closed. `docs/extension-seams.md` says, plainly:

> **Composer pipeline stages.** The stage list is closed. A new stage is a core
> change with an ADR.

That was correct when the composer's job was selection. Under the page-based
model (ADR-0011), three new decisions must be made at compose time:

1. **Which page and module does each claimed item occupy?** Two items cannot
   share a slot; a module's `cap` bounds how many fit; a page has a fixed
   geometry and a bounded capacity.
2. **Where does a long item break?** If a story overflows its module, the
   remaining part continues on a later page. The break must be decided before
   the edition is written, because the reader must not compute it.
3. **What do pointer and directory modules point at?** A "see A3" entry
   requires A3 to exist and to hold the full placement of the item the entry
   names.

If any of these run in the browser, the edition is not immutable in the way
principle 3 requires: the same edition would render differently on a different
viewport, or after a font change, or in a future schema version. If they run
as a separate worker job after compose, the edition is written twice — first
without pages, then with — and a failure in the second job leaves a
half-edition.

The question this ADR answers is not *whether* these decisions must happen,
but *where*.

## Decision

**Two stages are added inside the composer: pagination and pointer
resolution.**

**8. Pagination.** After every section has claimed its items, assign each
claim to a specific page, module and slot. Split items that overflow their
module into `part n/N` segments; write `continued_from_page` and
`continues_on_page` on the placement. The front-page jump is expressed here:
a claim may be split so its first part occupies the `lead` module on A1 and
its remainder occupies a slot in a later section. Measurement uses
`length_hint` from item metadata.

**9. Pointer resolution.** Directory and pointer modules are filled by
reading the placement map after pagination. A pointer may target only a full
placement not on its own page. A pointer with no valid target is not written;
the source item is cut as `cut_cap` with `params: { source:
"dangling_pointer" }` so the reason is visible.

Both stages are **I/O-free and deterministic**. They run after selection and
before the single write transaction. The stage list remains closed; adding a
stage is still a core change with an ADR, and this ADR is the exception that
records the two additions.

Two supporting changes to the data model follow:

- `edition_items` gains `placement_type` (`full` | `teaser` | `blurb`), `page`,
  `module_index`, `slot_index`, `part`, and `points_to_edition_item_id`
  (nullable, self-reference).
- "At most one full placement per item per edition" is enforced by a partial
  unique index on `(edition_id, item_version_id) WHERE placement_type =
  'full'`, not by application code. The claim check in stage 5 still works —
  it checks for an existing **full** placement, not any placement.

## Consequences

**Positive**
- Page assignment is frozen into the edition. An edition from last month
  renders on any viewport, in any theme, with the same layout — which is what
  principle 3 promises.
- The reader never paginates, resolves pointers, or measures content. The
  rendering code can stay simple: render what the edition says.
- Deterministic and testable with golden fixtures. The composer is still a
  function of its inputs; pagination and pointer resolution do not introduce
  I/O, network calls, or time-dependence.
- The `DecisionProvider` stage remains untouched. These are layout decisions,
  not curation decisions; they must not be model-driven.
- "One full placement per edition" survives as a database invariant, not a
  code convention.

**Negative**
- The composer's complexity grows. It now holds the layout engine as well as
  the selection pipeline.
- Measurement is approximate. `length_hint` gives word counts and durations;
  converting them to column height is a heuristic. A story that fits in one
  pass may not fit in the next if a module's style changes height. Accepted:
  exact measurement requires headless rendering, which is out of scope, and
  the heuristic is stable enough for a page break that the reader will not
  compare across editions.
- Sub-projects 3 and 4 are now coupled. The composer's output *is* the
  renderer's input; neither can be called done without the other. This is
  flagged in `docs/ARCHITECTURE.md` §7.
- The stage list, previously a hard invariant, now has a documented exception.
  Future readers of `docs/extension-seams.md` must know that "closed" means
  "closed except for stages that have an ADR," not "no stage has ever been
  added."
- `edition_items` gains a nullable self-reference. The `ON DELETE CASCADE`
  rule on it means retention and account deletion cascade through pointers
  correctly, but the FK is one more thing to reason about.

**Neutral**
- Reason codes gain a `params.source` on `cut_cap` for `"section"`,
  `"module"`, `"ceiling"`, and `"dangling_pointer"`. The enum is unchanged;
  only the parameter values grow.
- Rankers are unchanged. They still rank candidates, not placements.
- The `DecisionProvider` stage keeps its position (between steps 3 and 5). It
  is not displaced by pagination, which runs after step 7.

## Alternatives considered

**1. Paginate in the browser at render time.**
Rejected. This is the alternative that seems easiest and is actually the one
that breaks the product. An edition paginated in the browser would reflow on
every viewport, re-break after a font change, and look different in print.
The immutability principle would become a slogan rather than a guarantee.
Worse, it would put layout logic in two places (browser and print stylesheet)
that would drift apart.

**2. Run pagination as a separate worker job after compose.**
Rejected. Two writers to `editions`. A failure in the pagination job leaves a
half-written edition that either renders broken or must be discarded. The
composition transaction would no longer be atomic. It also splits the
"edition is composed" event into two events, which complicates the "compose
now" and catch-up semantics.

**3. Pre-split items at ingest.**
Rejected. How an item splits depends on the page geometry, the module's
`cap`, the section's style, and where it lands in the rank order — none of
which are known at ingest time, where the paper is not yet being composed.
The same item may split differently in two different papers, or in the same
paper on different days. Pre-splitting would also commit to a measurement
that ingest cannot make.

**4. Truncate long items rather than continue them.**
Rejected. The continuation mechanic is what makes a paper a paper; without it,
the front page is a list with a hero image. Truncation also doesn't simplify
the problem — the composer still has to measure to decide *where* to truncate,
so the measurement and slot-assignment work happens either way.

**5. Make pagination a ranker.**
Rejected. Rankers order items within a section; pagination assigns items to
pages across sections. Different input shape, different output shape,
different failure mode. Folding pagination into the ranker interface would
blur the "rankers order, they do not filter" rule and would make the ranker
contract test (which asserts every item has a reason) meaningless for
pagination, where the reasons live on cuts, not on included items.

**6. Put pagination in the renderer, but cache the result.**
Rejected. Caching a render-time decision in the edition is the same as doing
it at compose time, only with a cache invalidation problem attached. If the
cache misses, the reader gets a different layout for the same edition — the
worst case. If the cache never misses, the cache is the composer, and the
renderer is only reading what the composer wrote.

## References

- `docs/decisions.md` #21 (this decision), #18 (rankers stay pure), #20
  (pages are the unit)
- `docs/composition.md` §2 (pipeline), §5 (reason codes), §10 (ceiling)
- `docs/layout-and-rendering.md` §3 (module rules), §5 (rendering modes)
- `docs/data-model.md` §5 (`edition_items` placement types)
- ADR-0011 (pages are the unit of layout)
