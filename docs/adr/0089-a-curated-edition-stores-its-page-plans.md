# ADR-0089: a curated edition stores its page plans in their own table, and the reader draws them

- **Status:** accepted (the owner, 15 November 2026)
- **Date:** 2026-11-15
- **Deciders:** the owner (decisions of 15 November 2026); draft by the manager from the step-5 scout (`TASK-DK0376`)
- **Related:** ADR-0088 (the curated engine), `docs/archive/curated-edition-implementation-plan-2026-11.md` §8.0 and step 5,
  `docs/data-model.md`, `docs/auth-and-api.md`

## Context

Step 5 puts the curated engine in the product: an edition composed by the worker, stored, reopened in the
reader and printed. Four facts from the code (re-read at path:line by the scout) shape it:

1. No engine dispatch is left. `profiles.composer` is read and nothing branches on it since the intent
   composer was removed (b0153ac1); the legacy composer composes every paper.
2. `services/composer_record.check_binding` refuses a stored plan whose version is not the removed engine's,
   so a curated version needs its own rule.
3. A page plan is large: measured 15.6 kB for a three-page edition to 129.5 kB for ten pages, one per frame.
   The editorial plan is 1 to 3 kB.
4. The reader asks a page for a key, a count and a size only, so a page-plan renderer mounts without a change
   to the camera or navigation. `edition_items` rows are still needed: `item_reads` and the article reader join
   them.

## Decision

1. **The paper selects the engine.** `profiles.composer` gains the value `curated`. Until the cut-over (step
   9) a paper opts in; the column default stays `legacy`, and flips at step 9. *(owner)*
2. **A curated failure fails the job.** No silent fallback to the legacy engine. The job records a structured
   reason `{kind, code, params}` that the reader can see. *(owner)*
3. **Page plans live in their own table.** *(owner)* `edition_page_plans`: `edition_id` (FK, cascade),
   `user_id`, `frame_id`, `schema_version`, `page_plan` JSONB, `created_at`; primary key
   `(edition_id, frame_id)`. Rows are written once with the edition and never updated (append-only, as
   editions are). Every read is scoped by `user_id`; another user's edition is a 404.
4. **The editorial plan and the critic's summary stay in `editions.composer_plan`** (small, one per edition),
   and `composer_version` records `curated/<schema>`. `check_binding` keeps a table of engine prefixes.
5. **An edition still writes `edition_items`**, one row per printed item, with no placement, so reads and the
   article reader work unchanged.
6. **The browser gets a plan through its own route.** FastAPI `GET /v1/editions/{id}/plan?frame=<id>` with a
   response model (in `openapi.json`), called by the SvelteKit loader. The browser never calls FastAPI.
7. **The reader draws the plan** with the page-plan components of step 1 inside the existing camera and
   navigation, through one switch where a page is mounted. A title opens the article reader. Print draws the
   plan's print palette, one page per A4 sheet.
8. **Contract versions start now.** From step 5 every curated contract shape change raises `schema_version`
   (ADR-0088 rule 9). The API's response model is a transport copy of the page-plan contract, not a second
   contract: a test compares them.

## Consequences

### Positive
- A large, per-frame artifact does not bloat the editions row, and can gain frames (the phone) with no
  migration.
- A curated failure is visible and explained, never hidden behind an old-engine edition.
- The reader's camera, navigation and article reader are reused.

### Negative
- A migration (gated) and a new repository with user scoping and tests.
- Two places hold one edition's composed state (`composer_plan` and the new table); the write is one
  transaction.

### Neutral
- Old editions keep their legacy plan until step 9 drops them.

## Alternatives considered

- **Everything in `composer_plan`** (the scout's first recommendation): no migration, but a 130 kB row per
  frame and a column whose shape differs by engine. The owner chose a table.
- **Fall back to legacy on failure:** rejected by the owner; it hides a defect behind another engine's page.
- **New papers default to curated at step 5:** rejected; until step 6 a reader has no control to steer it.

## References

- `harness-local` scout evidence is personal; the facts it relied on are stated in Context with their effect.
- ADR-0088; `docs/archive/curated-edition-implementation-plan-2026-11.md` step 5 and step 9.
