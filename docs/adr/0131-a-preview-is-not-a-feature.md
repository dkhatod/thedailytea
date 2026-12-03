# ADR-0131: A preview is not a feature

- **Status:** proposed
- **Date:** 2026-12-03
- **Deciders:** The Daily Tea maintainers
- **Related:** TASK-DK0538, ADR-0089

## Context

Curated editions record an item row for every printed item, including a preview. The editor uses recent feature history to decide whether an older item may become a feature. Treating every item row as a feature prevents a previously previewed article from earning feature space, even when the paper never selected it as a feature.

## Decision

For a curated edition with an editorial feature list, feature history contains only item rows whose item ids also occur in that list. The existing user, paper and time-window scopes still apply. An edition without an editorial feature list retains the previous listed-item interpretation, because its record does not distinguish features from previews. Opened-item history remains separate.

## Consequences

### Positive

- A prior preview alone does not prevent a recent, otherwise eligible article from becoming a feature.
- Existing legacy records remain readable without rewriting immutable editions.

### Negative

- An editorial selection is not proof that an article body printed: a later layout may demote it. This rule distinguishes a selection from a preview, not a reader's actual exposure. A future print-exposure history needs a separate, frame-aware contract.
- The existing seven-day carry-over limit remains; this decision does not make older articles eligible.

### Neutral

- No schema, source body, reader setting, or stored edition changes.

## Alternatives considered

- **Count every listed item:** Rejected. A preview is not a feature.
- **Count only page-plan bodies:** Deferred. Full and cut bodies have different records, and frame-specific exposure needs its own defined contract and consumer.

## References

- `backend/app/repositories/curated_history.py`
- `backend/app/services/curated_record.py`
- `backend/tests/test_curated_page_plans_repo.py`
