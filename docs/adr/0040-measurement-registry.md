# ADR-0040: Every body kind is measured, or it is refused loudly

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

| | |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-11-01 |
| **Deciders** | Dhruv Khatod |
| **Related** | TASK-DK0097, TASK-DK0091; ADR-0039; `docs/composer-extensibility.md` §2 (findings 4–6), §7; `docs/page-contract.md` |

## Context

- An unknown body kind reserves zero rows. The renderer then overflows a page
  that the contract cannot see.
- `_enforce_contract` derives a role from `display.unit`, and `ROLE_TYPE_PX`
  falls back to `"story"`. A new reading unit prints at the wrong size, and
  nothing fails.
- New source types (video, podcasts, anime, events) are planned. Each will
  bring body kinds the composer has not seen.

## Decision

1. **A kind registry** in `measure.py` maps each body kind to its measurer.
2. **A declared box** is accepted for a kind the registry does not know,
   clamped to `[1, rows of one page]`.
3. **An unknown kind with no box** is measured as a `brief` and records the
   reason `{kind: "measure", code: "unknown_kind", params: {kind}}`. It never
   reserves zero rows.
4. **`ROLE_TYPE_PX` has no fallback.** An unknown unit is an error in tests and
   in the contract gate.
5. This ships before any new source type and before the new looks
   (TASK-DK0093), which also edit `measure.py`.

## Consequences

### Positive
- No silent overflow; no silent wrong type size.
- A new type can print safely before it has a measurer.

### Negative
- A source could under-declare its box; the clamp bounds the damage.
- One new reason code (gated: contract test and appendix).

### Neutral
- `ROLES` name-keying is done in TASK-DK0091, not here.

## Alternatives considered

- **Fail loud only:** new types could not print at all.
- **Strategy object:** an abstraction for one implementation.
- **Declared box only:** trusts every source with the page contract.

## References

- `docs/composer-extensibility.md` §7
