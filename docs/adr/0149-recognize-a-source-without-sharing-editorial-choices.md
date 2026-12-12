# ADR-0149: Recognize a source without sharing editorial choices

- **Status:** proposed
- **Date:** 2026-12-12
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0579

## Context

A reader follows a filmmaker in *Field Notes* for how she looks at buildings. In *After Hours* the reader wants every film essay she publishes. When the reader pastes the same channel link, “already followed” is true but does not answer the request.

## Decision

We will distinguish recognition of a source from a reader's decision to follow it in a particular paper. The active paper is the default scope of a change. Adding a source to another paper requires a separate choice. Recognizing the source must not import or update another paper's filing, selection rules or priority.

## Consequences

### Positive
- A reader can follow the film series as essential without changing the broader subscription in *Field Notes*.

### Negative
- Readers who want identical changes across papers must repeat the choice unless a future design offers explicit multi-paper editing.

### Neutral
- The rule concerns reader-visible behavior. It does not prescribe storage, authorize cross-user lookups or change an existing API.

## Alternatives considered

- **One shared hierarchy:** A local edit could silently reshape another paper.
- **No recognition across papers:** Readers would have to identify the same creator repeatedly and could not tell which of their papers already follows them.

## References

- [A paper of your own](../product-direction.md#collect-a-point-of-view)
