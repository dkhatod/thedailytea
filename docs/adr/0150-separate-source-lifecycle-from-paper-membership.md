# ADR-0150: Separate source lifecycle from paper membership

- **Status:** accepted (implemented and hardened: winning-write lifecycle, race-safe link, stale-check CAS — see the sources commits on feat/postgres-slices-a-f)
- **Date:** 2026-12-12
- **Deciders:** Project maintainers
- **Related:** TASK-DK0600, ADR-0004, ADR-0005, ADR-0009, ADR-0046

## Context

A reader follows a film feed in *Field Notes*, then adds it to *After Hours*.
PostgreSQL reuses one account source and inserts a second paper link. The API
used the source result to say “already following” on the second paper. The
client therefore reported a duplicate even though the paper just changed.

Changing that flag alone introduces a worse failure. A first-fetch check
can archive a source when it cannot read the feed. Repeating that check on
a new paper link could take a working subscription away from another paper.

## Decision

Keep the two existing ownership boundaries. `sources` recognizes an input by
`(user_id, plugin_id, config_hash)`. `profile_sources` identifies a subscription
by `(profile_id, source_id)`. Both parents must belong to the same user. The
repository reports the alias and whether it inserted the link. The service
reports paper membership separately from eligibility for a first fetch.

| Before the request | `created` | `already_following` | First fetch if requested |
|---|---|---|---|
| Unknown source | true | false | Yes |
| Active source, absent from this paper | false | false | No |
| Active source, already linked here | false | true | No |
| Archived source, with or without a dormant link | false | false | Yes |

`checked` reports successful verification, not membership. False can mean no attempt or an incomplete check. A failed verification can leave a dormant link: the link commits before the check. No API field, table or index is added. Reusing an
existing link keeps its alias and editorial choices. Existing account-wide
archive and restoration behavior is unchanged; restoring a source can still
reactivate dormant links. This decision does not endorse silent restoration
as the future policy.

**Remaining shared effect.** `create_or_unarchive` resets health and the failure count on every existing source, even an active one. Skipping verification avoids a new fetch; it does not prevent that reset. A separate lifecycle change should test a failing feed shared by two papers before changing this behavior.

## Consequences

### Positive

- A second paper can follow an existing feed without another network check.
- The first paper retains its subscription. A retry in the second paper is a
  duplicate there. No separate membership probe is needed.

### Negative

- The existing alias allocator still reads a paper's links. The uniqueness
  constraints protect stored rows, not a friendly response to every concurrent
  alias collision. Measure that path before changing the allocator.
- The source restoration check still precedes the upsert. Concurrent archive
  and restore requests need a separate transaction-level design and test.

### Neutral

- A follow is a current preference, not evidence that the paper received,
  printed or kept a particular work. A personal save is not a subscription.

## Implications for PostgreSQL design

Suppose both papers qualify for the same film. Only *Field Notes* prints it.
The reader clips a passage, the publisher edits the film description, and the
reader unfollows the channel in *After Hours*. A future retrospective should
still distinguish the two papers. The following facts have different lifetimes:

| Question | Evidence | Invalid substitute |
|---|---|---|
| Does the paper follow it now? | User-scoped paper link | Source creation |
| Did it qualify for that paper then? | Not recorded in general today | Joining today's links to account ingestion time |
| Was it printed on a date? | Edition membership and exact item version | `profile_item_seen` alone, which records first appearance |
| What words were kept? | Highlight on an exact version | The latest version of a notebook attachment |

Before adding receipt storage, test the unprinted, later-unfollowed case.
Compare recording first qualification per paper and item with reconstructing
coverage from historical rules. A receipt would need owner-checked paper,
item and version references, the effective coverage revision and time, and
an explicit expiry policy. It must survive unlinking without accidentally
pinning every version forever. Decide how to treat corrections and backfill
before writing data. Missing historical evidence means unknown, not zero. Never backdate a follow from current membership. Do not infer attention from opens or attribute a private
save to every paper that could have received it.

Any future baseline replacement must separately compare the existing migration
chain with a clean database at identical semantics. Check composite ownership,
partial indexes, generated columns, delete actions, triggers and seed data as
well as service behavior. This change neither replaces migrations nor grants
permission to reset a database.

## Alternatives considered

- **Use `created` for both answers.** Account recognition cannot distinguish
  the second paper from a retry.
- **Fetch on every new paper link.** A transient failure could remove the
  shared account source. A reader can explicitly refresh an existing source.
- **Copy the source per paper.** This duplicates ingestion and breaks the
  shared item identity without improving editorial independence.

## References

- [Ownership and version invariants](../data-model.md)
- [Generated PostgreSQL constraints](../schema.md)
- [API regression](../../backend/tests/test_paper_sources_api.py): `test_existing_feed_is_a_new_follow_only_once_per_paper`

## Implementation note (2026-12-13)

Landed beyond this ADR's original scope, after audit: lifecycle is derived
from the winning write (`create_or_unarchive` locks the row and returns
`created`/`restored`/`updated_at`; the service preflight is deleted), the
"remaining shared effect" above is fixed (health resets only on genuine
restoration), `link()` is race-safe (`ON CONFLICT DO NOTHING` + winner
re-read under the paper lock), and a stale first-fetch check archives via
CAS on `updated_at` so it cannot archive a subsequently restored source.
The alias-collision race for *different* sources remains as recorded under
Negative.
- [API regression](../../backend/tests/test_paper_sources_api.py): `test_existing_feed_is_a_new_follow_only_once_per_paper`
