# ADR-0028: Account-scoped discovery of stored reading

- **Status:** accepted for bounded implementation
- **Date:** 2026-10-28
- **Deciders:** user, through the in-session design/contract review
- **Related:** TASK-DK0061, ADR-0025/0027, `docs/notebook-source-discovery-design.md`

## Context

The user selected discovery across all saved articles to support multi-source/evergreen writing. An edition-only picker excludes uncomposed material; an existing-attachments-only picker cannot discover new evidence. Neither fits the synthesizer persona. The current API has owned exact/latest content reads and item-level note attachments, but no account-wide reading search.

Discovery must be finite, transparent, account-scoped and independent of paper configuration. It must not turn a source name, title or URL into identity, make preview attach implicitly, or promise that attachment snapshots a historical version.

## Decision

### Read-only search door

Add `POST /v1/items/search`, reached from the browser only through SvelteKit `POST /api/items/search`. This is a read-only operation despite the POST method. A JSON body keeps potentially sensitive search terms out of request URLs, history and ordinary request-line logging; no new generic access-log middleware is required for this feature. Do not log its body or result content.

Request:

```json
{"query":"attention memory","limit":20,"cursor":null}
```

- `query` defaults to empty, maximum 200 Unicode characters. Normalize surrounding/repeated whitespace. Split on whitespace into at most 12 literal terms; reject excess terms, do not silently discard them.
- `limit` defaults to 20, allowed range 1–50. Cursor defaults to null and has a bounded encoded length (at most 2048 characters).
- Invalid request fields use normal validation errors (422). Invalid/mismatched cursors use the existing stable `invalid_cursor` problem convention (400). Failure is never an empty successful page.
- Authentication and same-origin checks follow the existing protected API and proxy conventions. No caller-selected account ID is accepted. Responses are private/no-store. A POST body is not permission to relax CSRF or ownership checks.

Response:

```json
{
  "items": [
    {
      "item_id": "<uuid>",
      "item_version_id": "<uuid>",
      "source_id": "<uuid>",
      "source_name": "<current source name>",
      "type": "article",
      "title": "<title or null>",
      "url": "<url or null>",
      "published_at": null,
      "fetched_at": "<timestamp>"
    }
  ],
  "next_cursor": null
}
```

The example is a shape, not returned article content. Do not include source configuration/secrets, body payloads or an uncomputed total count. Nullable metadata remains nullable. Type is an open string, not a new closed article-type enum.

### Candidate identity and scope

- Start from the authenticated user's stored item pool. Do not traverse editions or require any paper/note relationship.
- Include stored items from disabled, archived or currently unlinked sources. Ingestion settings do not erase stored evidence.
- Select one latest owned version per item, ordered by `fetched_at DESC, version_id DESC`, **before** evaluating search predicates. Older matching revisions must not masquerade as current results.
- Scope items, versions and joined sources by authenticated owner. Use the standard scoped repository shape and composite-owner identity joins. Cursors never supply authority.
- Keep different item identities separate even if URLs/titles match. Display source provenance to disambiguate. `source_name` is the current source label, not a historical edition alias.
- Preview uses the existing owned content readers. A result version ID can identify what was inspected; item attachment retains ADR-0027's explicitly latest-saved semantics. Do not silently convert item attachments into snapshot pins.

### Matching

- Empty query returns a finite recent-item page.
- Typed query uses literal case-insensitive keyword matching. Every term must occur in at least one supported field: latest title, current source name, textual summary or textual body blocks.
- Body text includes paragraph, heading, quote and code `text`, plus list item strings. Missing/malformed optional text contributes nothing. Do not search serialized JSON, object keys, image URLs or arbitrary metadata as though it were article prose.
- Escape SQL wildcard characters and bind all values. User `%` and `_` are literal characters, not query syntax. No raw SQL interpolation, regular-expression query language, fuzzy/semantic retrieval or Obsidian-compatibility claim.
- Result order is deterministic recency, not relevance rank. Expose that honestly in the interface.

### Finite, stable paging

Order by immutable item creation time descending, then item ID descending. Reuse the existing opaque keyset-cursor pattern, with a contract version and a fingerprint of normalized query/account context. Reject a cursor reused with another query/context. Decode and validate strictly; a cursor is untrusted input.

Fetch at most `limit + 1` result rows to determine whether another page exists. Do not fetch all results to compute a total. Changes to the latest version's fetch date cannot reorder item keys across pages.

This is live search, not a transaction snapshot spanning requests. Ingestion/content/source-name changes can change result membership. Refresh restarts search; no immutable corpus or total-result guarantee is implied. The client keeps bounded result rendering and explicit page navigation.

### Existing retention semantics, not a new archive guarantee

Item-level attachments do not pin their original version. Exact kept marks already refer to and protect their specific versions. The documented global never-prune-latest policy would preserve some latest content for an item, not the content as originally attached.

Static review found no active pruning service; its survival test is explicitly skipped pending implementation. This is not evidence of a current automatic-deletion bug. Do not add an entire retention engine solely to build discovery, and do not promise archival permanence from an unimplemented policy. Any future pruning implementation must enforce the documented floor and prove attached/latest and exact-kept recovery before it runs. Account/item deletion and backup guarantees are not changed here.

### Indexing and verification

No search vendor or new runtime dependency. A new relation schema is not inherently required. Begin with existing PostgreSQL capabilities, measure realistic corpus/query plans, and add native indexing only if the measurements justify it. Row limits bound response size; they do not prove bounded database work.

Acceptance requires real-database cases for two-account isolation, uncomposed/unattached items, archived/disabled sources, duplicate titles/URLs, deterministic version ties, latest-before-match, literal wildcards, textual list blocks, malformed optional payloads, limits, cursor mismatch/error and terminal pages. Measure a representative seeded corpus with stated hardware/data basis; do not infer scale from small fixtures.

Proxy tests cover auth/origin, JSON validation, no-store and non-success propagation. Browser checks cover search→preview→back→attach several sources without replacing writing, retained query/position, duplicate/pending/failure states, delayed note/account switching, keyboard/narrow focus and appearance inheritance. Run repository gates and generated OpenAPI/client drift checks.

## Alternatives and costs

- **Edition traversal:** reuses reads but misses uncomposed material and grows network work with papers/editions. Rejected for primary discovery.
- **Only reuse attached articles:** small implementation but cannot find new evidence. Rejected by user.
- **GET with search terms in query parameters:** conventional for lists, but adds avoidable request-URL exposure or a logging-redaction project. JSON POST is the proposed privacy tradeoff.
- **Title/summary-only search:** cheaper but misses concepts found in article bodies. Do not call it full-content discovery.
- **Hosted/vector search:** unnecessary dependency and operation burden without measurements or a semantic-search requirement.
- **New snapshot pins or typed note-source relations:** useful possible later features, but change identity/retention/schema semantics and need separate review. Existing note links remain usable for synthesis.

## Review gate

Public API/scoping changes trigger an ADR and human review under the project workflow. The user approved this bounded contract and interaction design through the in-session decision gate on 2026-10-28. A core owned read does not require touching reserved `features`/`decision` seams. Approval does not extend to a new relation schema, snapshot pins, URL ingestion or retention engine; reopen those decisions if implementation exposes a need for them.
