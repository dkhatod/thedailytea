# ADR-0130: The settle bound counts every body

- **Status:** proposed
- **Date:** 2026-12-03
- **Deciders:** The Daily Tea maintainers
- **Related:** TASK-DK0538, ADR-0120, ADR-0121

## Context

The settle pass lowers article ends until the printed pages and their ledger agree. A page cap can use paragraph ends outside the editor's offered endings. Moving one article can expose another article on a later pass. The previous bound counted only the largest offered-ending list, so a second desk's paper could be refused while its cuts were still converging.

## Decision

Bound the settle loop by the sum of the body-block counts for all cut features, with room for cap installation and final stability checks. Keep the existing explicit refusal when the bounded loop does not settle. The bound is a safety limit, not a target: the loop still exits as soon as its printed fingerprints settle.

## Consequences

### Positive

- A paper may settle several articles in sequence without exhausting a bound intended for one article.
- The page still refuses an unsettled ledger instead of publishing unverified figures.

### Negative

- A genuinely oscillating paper may take more passes before it is refused. Long bodies increase the safety limit, not the normal number of passes.

### Neutral

- This changes no cut preference, desk page cap, style row, or stored contract.

## Alternatives considered

- **Add one pass:** Rejected. It fixes the observed fixture but does not account for multiple stories or paragraph ends outside the editor's list.
- **Remove the bound:** Rejected. An oscillating composition must terminate.

## References

- `backend/app/curated/flow/cut_trace.py`
- `backend/app/curated/flow/compose_settle.py`
- `backend/tests/test_curated_edition_shape.py`
