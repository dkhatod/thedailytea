# ADR-0051: Section openings and page-limit failures

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted
- **Date:** 2026-11-07
- **Deciders:** project owner
- **Related:** TASK-DK0161, TASK-DK0163, ADR-0018, ADR-0019, ADR-0033, ADR-0047

## Context

Sections currently share a sheet whenever space remains. The owner chose fresh
pages for non-empty section openings as the first slice, with sparse-page
sharing to be designed later. This can use more pages. The composer currently
cuts content at its internal page ceiling, and background jobs reduce all
compose errors to `compose_failed`. The reader needs a specific explanation
instead of a successful but incomplete edition when the ceiling is the cause.

This changes pagination behavior and the meaning of an error across the
composition, preview, worker, job-status and presentation boundaries. It is a
layer-contract change and needs an accepted ADR and human review before code.

## Decision

We will:

1. Start every non-empty section on a fresh physical page. Quiet sections do not
   consume a page. Do not change stored editions. A later task may introduce a
   reviewed sparse-sharing rule. Keep printed one-line quiet-section notices:
   the page snapshot and furniture check count their rows as printed content,
   not empty header space. The same check counts a media-grid header as printed
   content, not empty space. Existing snapshots without notes remain readable.
2. Finish an already-started story in its claiming section, even when its
   continuation exceeds the section's page target. Do not begin the next
   section before that continuation finishes.
3. If the winning whole-paper composition would omit a selected item or
   truncate a story because of the internal page ceiling, fail the composition
   instead of returning or storing a partial edition. Candidate layouts that
   hit the ceiling during scoring do not themselves cause failure if the winner
   fits. Existing explicit section-budget and overflow choices remain distinct
   from the ceiling and retain their current semantics.
4. Use the stable machine-readable error code `edition_page_limit` for this
   failure. A synchronous preview returns a problem response with HTTP 422 and
   that code. A background compose job rolls back the edition and records the
   same code in its existing error field. Other failures retain their existing
   behavior. No article text, source content or secrets enter the error or logs.
5. Preview and job-status consumers show a clear page-limit explanation and a
   practical next step. A failed preview may retain an earlier drawing only if
   it is clearly marked as stale. A failed compose does not alter an existing
   edition or mark unprinted items seen. Sources also shows the latest scheduled
   page-limit failure until a newer edition succeeds, while keeping the prior
   edition available.

The current numeric ceiling remains an internal safety limit. This decision
does not add a user setting or claim that the limit is the right long-term
capacity. Verify and revisit it separately with resource measurements.

## Consequences

### Positive
- A section opening has a predictable page boundary.
- The reader can distinguish a page-limit failure from a generic compose error.
- A started story is not silently truncated by the page ceiling.

### Negative
- Fresh pages can increase paper length and trigger the ceiling sooner.
- Some editions that previously printed a partial result will now fail until
  the content or layout changes.
- Preview and asynchronous job consumers must recognize the new error code.

### Neutral
- Existing published editions and explicit section budget/overflow behavior
  remain unchanged. This is not a placement-aware retry design.

## Alternatives considered

- **Keep sharing every sheet:** avoids some ceiling failures but does not meet
  the selected first-slice opening behavior.
- **Return a partial edition with a warning:** preserves some output but was
  rejected by the owner for ceiling failures.
- **Raise the ceiling now:** postpones the failure and introduces an unsupported
  resource limit without measurement.
- **Generic `compose_failed`:** prevents a partial edition, but does not tell
  the reader why it failed or what to do next.

## References

- `docs/composer-design.md` sections 5, 8 and 9
- `docs/auth-and-api.md` section 3
- `docs/layout-and-rendering.md`
- `harness/tasks/active/TASK-DK0163-implement-section-opening-pagination.md` (retired; in git history)
