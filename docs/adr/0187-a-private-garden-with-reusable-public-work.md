# ADR-0187: A private garden with reusable public work

- **Status:** accepted (owner-approved 2026-12-13, governing design direction; capabilities remain unimplemented until their slice lands)
- **Date:** 2026-12-13
- **Deciders:** Project maintainers
- **Related:** ADR-0002, ADR-0025, proposed ADR-0149, ADR-0121

## Context

Two readers follow the same public journal. One also receives a paid edition at the same URL. They could save work by reusing some processing. They must not discover each other’s subscriptions or inherit one another’s access, annotations or classifications. On a single-reader server, the same journal might serve six papers. That reuse should require no shared catalog at all.

The [product direction](../product-architecture.md#reader-memory-and-delegation) favors server-side search and intelligence with a trusted host. The [current contract](../data-model.md) scopes sources to a user. This proposal grants no new access, changes no retention rule and does not authorize implementation.

## Decision

Keep PostgreSQL authoritative for each reader’s material, relationships and decisions. Reuse an acquisition within an account across papers. **Share eligible computation, not ownership.** Start with account-local results. Add an instance-local public result cache only if measured savings justify its privacy review. It is not a searchable catalog, a permission source or a prerequisite for correctness.

1. Resolve the caller’s `user_id`, entitled source and input independently of any hit. Repository access remains scoped, including cache resolution. Foreign resources return 404. Never expose a global identifier, hit status, subscriber count or lookup-by-hash endpoint.
2. This is separate from the [HTTP cache](../plugins.md) for unauthenticated GETs. Default to private: require reviewed public-route provenance and affirmative reuse rights; an absent paywall field is insufficient. Only independently public, credential-free, non-personalized inputs with permitted processing and retention qualify. Unknown provenance, cookies, tokens, private feeds, personal uploads, reader context or restricted derivatives disqualify the result. A public URL alone proves nothing. Cache eligibility does not authorize external processing.
3. Key by public provenance and rights class as well as the exact relevant input digest, normalization, processor/model, configuration and compatible output format. Include context such as language where it affects results. Scope private keys by owner. Resolve fresh access and policy before reuse, including on retries. Bind results to the reader’s own version. Share no reader-to-material edges. Never train on personal activity by default.
4. A disabled or empty cache must produce the same permitted results. Bound TTL by the rights window, revalidate publisher access before reuse, invalidate on policy change, and test for timing and error side channels before enabling cross-account hits. If those tests or rights checks fail, stay account-local. Account erasure removes private bindings and derivatives; public retention needs an independent basis.
5. Keep intelligence optional. An admin may operate the instance without a private content browser. Host-level access is still privileged. Additional processing, agent capabilities, tracking, exports and share grants require their own reviews.

## Consequences

### Positive

- A personal installation needs no cross-reader infrastructure. A cache outage changes cost, not access. Correcting a creator link or unfollowing cannot alter another reader’s material.
- Private search, edition generation and deliberate delegation can run on the server. An operator-blind vault is deferred because it would change those capabilities and recovery.

### Negative

- Reader-local records repeat some metadata. The first design still verifies access per reader; it does not promise one network fetch for an entire instance. Policy, expiry and side-channel testing may outweigh savings.

### Neutral

- A disposable development catalog may start empty. Preserve migration history; this does not authorize resetting a shared installation, waiving its import or switching production.

## Alternatives considered

- **Strict account-local processing forever:** simplest isolation, and the fallback. Benchmark it first. It repeats identical public extraction and inference on heavily overlapping instances.
- **Global canonical catalog plus reader links:** attractive for deduplication but a mistaken identity merge, rights change or private response can cross tenant boundaries. Shared identity is not needed to reuse an exact public computation.
- **Separate database per paper:** duplicates a reader’s library and complicates cross-paper notes without solving public provenance.

## References

- [Evidence and decision ownership](0188-preserve-evidence-at-the-decision-boundary.md)
- [Table design, adversarial cases and adoption gates](../postgres-design.md)
- [Repository scoping](0002-repository-scoping.md) and [extension seams](../extension-seams.md)
