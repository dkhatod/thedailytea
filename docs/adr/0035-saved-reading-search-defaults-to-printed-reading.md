# ADR-0035: Saved-reading search defaults to printed reading

- **Status:** accepted (owner, 23 November 2026, as the record of the code that ships; was: proposed)
- **Date:** 2026-10-31
- **Deciders:** user (in-session request, 2026-10-31)
- **Related:** TASK-DK0085, ADR-0028, `docs/notebook-source-discovery-design.md`,
  `docs/data-model.md` §6

## Context

ADR-0028 defined `POST /v1/items/search` as account-wide discovery over the
user's **stored item pool**: every item ever ingested for the account, from any
source, whether or not it was printed. It deliberately said "do not traverse
editions or require any paper/note relationship".

The owner has since used the notebook picker and asked for the opposite
default: when finding a saved reading, the search should only look at what the
system has generated for that user, and it should filter on seen articles by
default.

The data to do this already exists and means exactly that. `profile_item_seen`
(docs/data-model.md §6) records "shown in a stored edition", keyed per profile
and item, with `user_id` carried for scoping. It is not a read receipt; it is
the system's own record that a piece was printed for this account.

The tension is real: "search my saved reading" is broader than "search what my
paper printed". A hard restriction would silently hide material the reader
ingested but the composer never placed, and the notebook's premise is writing
from sources the paper has not necessarily printed.

## Decision

We will keep ADR-0028's stored-reading scope, and add one explicit, removable
filter that defaults to the owner's request:

- `ItemSearchRequest` gains `seen_only: bool = True`. The field is part of the
  typed contract; `extra="forbid"` still rejects unknown fields.
- With `seen_only: true`, the query additionally requires an owned
  `profile_item_seen` row for the item (`user_id` scoped, any of the account's
  profiles). With `seen_only: false`, the result set is exactly ADR-0028's pool.
- Matching, ordering, cursor validation, latest-version selection and the
  response shape are unchanged. Cursors carry no new authority; a cursor minted
  under one filter value may page the other, which is no different from paging
  after editing `query` and is already handled by the existing cursor rules.
- The notebook picker shows the filter as a visible, toggleable chip ("Seen
  only", on by default) next to the search field. Discovery guidance
  (`docs/notebook-source-discovery-design.md` §filters: "explicit, removable
  and optional") is satisfied: the state is visible, and one click removes it.

This is a scoping change, not a schema change: it adds no column, index or
table. If query plans later show the semi-join is the bottleneck, an index on
`profile_item_seen (item_id, user_id)` is the escalation, decided by
measurement (ADR-0028's rule), not by this ADR.

## Consequences

### Positive

- The default answer to "find a saved reading" is what the reader has actually
  seen in their paper, which is the mental model the owner reported.
- It reuses the existing seen-once record, so "generated for this user" needs no
  new bookkeeping and cannot drift from what was printed.
- Uncomposed material stays reachable with one click, so ADR-0028's persona
  (writing from the wider pool) is not broken.

### Negative

- Two code paths in one SQL statement (`seen_only` true/false), and one more
  filter for the picker to keep honest and visible.
- The semi-join probes `profile_item_seen` by `item_id` alone; the primary key
  leads with `profile_id`, so it cannot serve that probe. Acceptable while the
  candidate set is one account's pool; measured before indexing.
- A reader who never opens the chip may believe the pool *is* everything their
  paper printed, which is true, and also miss that more was ingested. The chip
  label and the empty state must keep that distinction legible.

### Neutral

- ADR-0028's candidate-identity, ordering and provenance rules are untouched,
  so its tests keep their meaning; the new default narrows results, it does not
  change their shape.

## Alternatives considered

- **Hard-restrict to `profile_item_seen` with no escape hatch:** simplest, but
  it supersedes ADR-0028's pool scope and hides ingested-but-unprinted reading,
  which the notebook needs for synthesis. Rejected by the owner.
- **Search only what editions contain (`edition_items`):** equivalent in
  practice but a heavier join and a different meaning (printed *and* retained);
  `profile_item_seen` is the record the product already calls "seen".
- **Ship the default without this ADR:** rejected: it contradicts an accepted
  ADR, and the doc triggers require a draft for repository scoping changes.

## References

- `docs/adr/0028-account-scoped-saved-reading-discovery.md`
- `docs/data-model.md` §6 "Seen-once"
- `docs/notebook-source-discovery-design.md`
- `backend/app/repositories/item_search.py`, `backend/app/schemas/item_search.py`
