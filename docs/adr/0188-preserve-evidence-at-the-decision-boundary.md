# ADR-0188: Preserve evidence at the decision boundary

- **Status:** accepted (owner-approved 2026-12-13, governing design direction; capabilities remain unimplemented until their slice lands)
- **Date:** 2026-12-13
- **Deciders:** Project maintainers
- **Related:** ADR-0002, ADR-0089, ADR-0121, proposed ADR-0187

## Context

A clipping made on Monday cannot have come from Friday’s reprint. Yet a join on version alone can produce exactly that answer. Likewise a paper can have no qualifying articles because nothing matched, or because its source was unavailable. A current-state query cannot distinguish those histories. Retaining every fetch, every ranking candidate and every interaction indefinitely would create its own privacy and storage failures.

## Decision

Use one transactional PostgreSQL database with **one writer of record per fact**. Keep history where a reader needs to distinguish past outcomes. The module making a durable decision records its subject, scope, applicable inputs, time, outcome and structured reasons with the decision. Reference immutable inputs when their retention suffices; otherwise preserve the minimum permitted evidence or state what will become unknown. Distinguish when something applied from when we learned it. A later interpretation does not replace the original decision.

Use current rows for preferences, bounded intervals for continuous relationships, revisions for changing instructions and material, and immutable publications for what actually printed. Keep acquisition evidence distinct from paper decisions and inclusion distinct from layout. A read model may accelerate queries across these boundaries but cannot invent an origin, grant access or be the only copy of a promised fact.

A feature earns a new durable fact when two supported histories otherwise become indistinguishable and a real consumer must answer differently. Require the distinguishing example and the nearest unchanged neighbour. Use typed keys and existing service boundaries, not a generic event or relationship store. The [design](../postgres-design.md#adding-a-capability) gives the extension procedure.

## Consequences

### Positive

- An Atlas, editor or agent can consume the same evidence without reimplementing its meaning. A disposable projection can be rebuilt up to the retained evidence boundary.
- A clean development installation can use a better physical design without making the old schema a product requirement.

### Negative

- Each retained decision costs writes and storage. Measure paper overlap and re-evaluation before adopting a ledger. Retention and clearing must account for derivative copies.
- Some historical answers will remain unknown. No migration can recover an unrecorded origin by guessing.

### Neutral

- This does not authorize tracking, change existing retention or publication contracts, or select a migration strategy for shared installations. New guarantees require review at their owning seams.

## Alternatives considered

- **Replay everything from today’s links and versions:** loses deleted relationships and the evidence available to earlier decisions.
- **Event-source every mutation:** forces replay and deletion semantics on data that needs only its current value. It still cannot recover observations never made.
- **Give each feature its own historical copy:** makes corrections, expiry and paper-specific clearing depend on every feature independently reconstructing ownership.

## References

- [Physical decisions and key proof](../postgres-architecture.md) · [Implementation slices](../postgres-implementation-brief.md)
- [Reader promises](../product-architecture.md), [what a paper can prove today](../data-model.md#what-a-paper-can-prove), [privacy and reuse](0187-a-private-garden-with-reusable-public-work.md)
