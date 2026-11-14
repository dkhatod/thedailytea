# ADR-0049: Paginated search for paper settings

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted
- **Date:** 2026-11-06
- **Deciders:** project owner
- **Related:** TASK-DK0140, ADR-0043, ADR-0046, ADR-0002

## Context

The owner approved the editor's desk mockup and chose backend-supported scale,
not just client-side filtering. The current settings loader requests every
source linked to a paper. The settings surface uses that list for the source
picker, tag suggestions and coverage. Searching in the browser does not bound
the initial response or work on the client. A library of 10,000 sources makes
that distinction visible.

The current paper-source endpoint also serves other callers and returns source
health and fetch details. Settings needs a smaller selection view. Paper
settings are drafts: pinned source aliases and tags must survive a search, a
page change, and a source that is renamed or removed. Search must not change
which sources or items a section selects.

## Decision

We will add a separate, user-scoped search contract for the paper settings desk, keeping the existing
paper-source endpoint compatible with its callers.

1. **Bounded source search.** The browser will call SvelteKit; SvelteKit will
   call the internal API. The API will verify the paper belongs to the
   authenticated user and query only that user's sources linked to that paper.
   It will return a bounded page of the fields the picker needs, including each
   source's stable ID, paper alias, name, and selection-relevant tags. It will
   accept a bounded search string and an opaque continuation cursor. A fixed
   server default and maximum page size will limit each response. The cursor
   will bind to the paper, query, and deterministic ordering, with a unique
   tie-breaker. Invalid or mismatched cursors will fail explicitly. Search must
   be parameterized; `%` and `_` in a search string are literal text, not SQL
   wildcards.
2. **Bounded tag search.** A companion paginated query will return distinct
   selection-relevant tags from the same paper's sources. It will use the same
   ownership, query-length, page-size, cursor and deterministic-order rules.
   It must preserve the existing tag/channel selection semantics and casing
   rules. It must not introduce new automatic tags or change composition.
3. **Draft selections are independent of search results.** The UI will keep
   pinned aliases and selected tags in the draft, not in the visible result
   page. It will show selections separately and allow removal without finding
   them again. A bounded, user-scoped lookup will resolve saved aliases in
   batches when display names are needed. Unresolved aliases remain visible and
   removable; a missing result must never silently delete a selection. Manual
   tag entry remains available where the current surface permits it.
4. **Coverage is not inferred from a partial page.** Preserve the current
   coverage and quiet-section behavior through a scoped server-side summary of
   the draft, or mark it unavailable while it is being calculated. Never
   present partial search results as the complete library. Summary requests
   must have validated input bounds and must not leak another user's data.
5. **Responsive interaction.** Search starts without loading the full library.
   Results load in bounded batches, with loading, empty, error and retry states.
   A newer query supersedes older requests, so stale results cannot overwrite
   it. Keyboard, touch and no-JavaScript access remain usable. The implementation
   must not fetch every page in the background to rebuild the old full list.
6. **Layering and proof.** Routes validate and delegate; services own behavior;
   repositories own scoped persistence. Tests will prove cross-user 404s,
   literal search, pagination and cursor validation, duplicate tag handling,
   selections across pages, removed aliases, stale responses, and coverage
   independent of loaded pages. A representative large-library test or
   measurement must report rows returned and query behavior; if suitable indexes
   are needed, add them in a reviewed migration. Do not claim constant-time
   search merely because responses are paginated. Regenerate the API client and
   verify OpenAPI drift if the internal API changes.

## Consequences

### Positive

- The settings page does not transfer or render the whole library to search it.
- A selection stays intact when its result is not on the current page.
- The existing endpoint and composition semantics remain unchanged.

### Negative

- The settings surface gains asynchronous states and a new cross-layer contract.
- Coverage requires a separate bounded summary rather than a local full-list
  calculation. Large-library query plans and indexes need measurement.
- Search results can change between pages as sources or tags change; cursor
  pagination does not promise a snapshot of a changing library.

### Neutral

- This ADR does not select a specific index, exact page size, or UI layout.
  Choose and document those during implementation based on measured behavior.
- This ADR does not authorize changes to source tagging or ranking semantics.

## Alternatives considered

- **Filter the existing full response in the browser:** smallest change, but it
  leaves the initial transfer and client memory proportional to library size.
- **Paginate the existing source endpoint in place:** risks breaking its other
  consumers and mixes picker needs with source health management.
- **Load all pages in the background:** gives the appearance of pagination but
  retains the original scaling problem.
- **Client-only coverage from loaded pages:** can incorrectly call a section
  quiet or miss sources that match it.

## References

- `frontend/src/lib/server/paperSettings.ts`
- `frontend/src/lib/settings/SettingsSurface.svelte`
- `backend/app/api/v1/sources.py`
- `backend/app/services/papers.py`
- `backend/app/repositories/sources.py`
- `docs/auth-and-api.md`, `docs/data-model.md`, `docs/extension-seams.md`
