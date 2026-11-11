# ADR-0058: Hash rendered item content

- **Status:** accepted
- **Date:** 2026-11-07
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0174

## Context

Ingestion appends an immutable item version only when its content hash differs
from the latest version. The original allowlist omits event start times and
several fields used by composition and reading. A changed event time, image,
author, or other rendered facet can therefore be discarded as unchanged. The
item schema version and payload publication time can also change without a new
version: the latter is overwritten by the envelope publication time in the
hash input.

## Decision

Include the fields consumed by the current composition facets, article reader,
search and event clock in the stable hash. Include the item schema version and
represent the payload publication time separately from the envelope time.
Unrelated volatile fields remain outside the allowlist. When a new consumer
uses another payload field, its author must add that field to the hash and bump
`CONTENT_HASH_VERSION`.

Set the hash version to 2. The changed hash input causes existing fetched items
to receive one new version when next seen. Later unchanged fetches do not
append versions. Do not rewrite historic versions or frozen editions.

## Consequences

A rollout can temporarily increase version writes and storage as sources are
fetched again. Historical versions already discarded by the previous hash
cannot be recovered by this change. Existing editions stay frozen. Further
payload consumers require review of the allowlist; hashing the entire payload
would avoid that maintenance but would also version volatile metadata.
