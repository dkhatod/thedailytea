# ADR-0062: Reader page limit and complete stories

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted
- **Date:** 2026-11-08
- **Deciders:** Owner and maintainers
- **Related:** TASK-DK0183, ADR-0019, ADR-0051

## Context

A reader may want a finite printed paper, but a story cut midway is not a
complete offline reading experience. A section's page allowance is not a hard
paper limit: started stories can continue beyond it. The edition page ceiling
is an internal safety bound, not a reader preference. ADR-0051 requires a
specific failure if the winning composition loses content at that ceiling.

## Decision

Introduce an optional reader-selected hard page limit, separate from section
allowances and the internal safety ceiling. Existing papers without the setting
have no reader-selected cap and retain the current safety behavior.

Within a reader-selected cap:

- A full-story placement must print completely or be omitted; do not cut it to
  fit the cap. Existing deliberately bounded brief and rail summaries remain
  available as summaries, not partial full-story placements.
- Consider other eligible articles when an article cannot fit. Do not expand the
  selection window or fetch unrelated filler solely to fill space.
- Preserve section order. If no room remains for a later section, omit its
  articles and explain why instead of failing or reserving space for it.
- Record structured omission reasons in the existing explanation path, including
  articles too large for the whole limit. An optional printed omission note may
  use remaining space but must not displace an article or create a page.
- Do not count exploratory layouts that fail to fit as selected output, and do
  not mark omitted articles as seen.

The setting's exact range, user interface, omitted-content presentation,
interaction with previews, and placement algorithm require design and review.
This proposal does not change the internal safety ceiling, its error semantics,
or the default number of selected items. If the internal safety ceiling is
reached independently of a reader-selected limit, ADR-0051 still applies.

## Consequences

### Positive

- Readers can bound a paper without receiving partial articles.
- Existing papers retain their current behavior until a reader selects a limit.
- Omission is a visible decision rather than an unexplained absence.

### Negative

- A hard cap can omit an entire section and leave intentional whitespace.
- Whole-story fitting needs to account for continuation pages, section openings,
  and later candidates; placement rollback must restore all associated state.
- A smaller cap may reduce variety, and a cap cannot guarantee a chosen mix.

### Neutral

- A section allowance and the paper limit answer different questions.
- The printed note is optional; structured explanation is required even when
  the note does not fit.

## Alternatives considered

- **Truncate the last article:** rejected because the printed paper should be
  readable without opening the web version.
- **Treat section allowances as hard limits:** rejected because that changes
  their existing continuation semantics and does not set a whole-paper limit.
- **Reuse the internal safety ceiling:** rejected because it is a resource bound
  with a distinct error contract, not a user preference.
- **Reserve a page for every section:** rejected by the owner in favor of section
  order and explicit omissions.

## References

- `docs/adr/0019-a-section-finishes-its-stories.md`
- `docs/adr/0051-section-openings-and-page-limit-failures.md`
- `harness/tasks/active/TASK-DK0183-a-page-ends-when.md` (retired; in git history)
