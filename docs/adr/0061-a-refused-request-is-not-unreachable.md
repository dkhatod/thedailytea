# ADR-0061: A refused request is not an unreachable host

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed; "a lost filter prints what it could not prove" is
  superseded by ADR-0070 (a lost proof refuses the post and is counted)
- **Date:** 2026-11-08
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0182; ADR-0043 (Substack and paid posts), ADR-0044 (signed-in reads), `docs/plugins.md` §6, §13

## Context

On 2026-11-07 five Substack sources on a fresh account showed "Could not be
reached. It will be tried again before your next edition." Their feeds fetched
perfectly. Each run did two requests: the feed, which answered `200`, and the
publication's archive, which answered `400 Invalid value` for the `offset=0`
parameter the plugin had always sent. `http_failure` mapped any status ≥ 400 it
did not recognise to `unreachable`, so a host that answered in 20 ms was
reported as a host that could not be reached. The screen blamed the network,
the link and the reader's connection, and none of those was at fault.

Three things were wrong, and only the first is about wording:

1. **The vocabulary collapsed two events.** `unreachable` says "the network or
   the host failed", which is why the note says "it will be tried again": the
   same request can work next time. A `4xx` says the opposite: the host is up,
   it read the request, and it will answer the same way until the request
   changes. Retrying is not a plan.
2. **The plugin turned an advisory lookup into a source failure.** The archive
   answers one question: which posts are paid. It is a filter, not the feed.
   Losing it emptied the source and marked it failed, so a publication with 20
   readable posts contributed nothing.
3. **The evidence was thrown away.** `source_runs.error_detail` has always
   recorded `http 400`. No read path selected it, so the screen could only
   repeat the kind. A status code that takes one glance to read took an
   afternoon to find.

The set of kinds in §6 is closed and visible to plugin authors, which is why
this is a decision and not a patch.

## Decision

**We will add `refused` to the closed set of typed failures, and we will map
status classes by whose problem they are.**

- `401`, `403` → `auth_required`. A wall.
- `404` → `not_found`. A missing address.
- `429` → `rate_limited`. Politeness.
- `5xx` → `unreachable`. The host failed; the same request may work later.
- Any other `4xx` → `refused`. The host answered and refused this request.
- No status at all (a connection error or a timeout) → `unreachable` or
  `timeout`, as before.

**We will read `error_detail` out to the card**, and the card will print it in
parentheses for `refused` only. The one line reads
`Refused our request (http 400). Nothing on your side will fix it.` It promises
no retry, because a retry cannot help.

**A filter may remove an entry only when it can prove the entry is unwanted.**
A missing answer proves nothing, so the run keeps what it read, and `ctx.log`
carries the loss. When Substack's archive cannot be read, the source prints
what the publication published instead of printing nothing.

**We will not change retry behaviour.** Every enabled source is fetched each
edition whatever its kind. A refusal heals by itself when the host changes or
when we fix the request, and skipping it would leave a healthy source dead
until someone touched it by hand.

## Consequences

### Positive

- A reader sees the truth in one short line, and a maintainer sees the status
  code that explains it.
- The distinction survives into the API (`last_run_error_detail`) and into the
  next diagnosis: `refused` narrows the search to "what did we ask for".
- The Substack filter can no longer empty a source on a bad day. A publication
  whose archive moved (Doomberg answers `200` with an HTML page today) stops
  failing and starts printing.
- SDK `1.4.0` is additive: the `>=1.0,<2.0` manifest range in every plugin still
  matches, and no manifest field changed.

### Negative

- Nine kinds is one more word for a plugin author to choose between, and the
  boundary between `refused` and `parse_error` needs judgement: a `200` with
  bytes that do not parse is still `parse_error`.
- A refused source may now print a paid post's preview when the archive is
  unreadable, because the filter can no longer prove it is paid. The alternative
  printed nothing at all.
- The add-a-source check maps `refused` to `unsupported_source`, so a person who
  pastes a link that answers `400` is told the link cannot be read. That is true
  and actionable, but it does not tell them we might be the ones at fault.

### Neutral

- `error_detail` was already stored; this ADR only stops discarding it.
- Caching the archive per publication needs mutable `ctx.state`, which the SDK
  does not have. That is a separate decision with a persistence cost.

## Alternatives considered

- **Keep eight kinds and reword `unreachable`.** Cheapest, and it fixes the
  sentence. It leaves the kind claiming the wrong cause, so the next person to
  read a row starts from a wrong word, and the retry promise stays attached to
  a condition that cannot improve.
- **Map unclassified `4xx` to `parse_error`.** No ADR needed. But `parse_error`
  blames the feed and sends the reader to check an address that is correct.
- **Map unclassified `4xx` to `auth_required`.** A `400` is not a wall; telling
  the reader to add a login for a request we malformed is worse than saying
  nothing.
- **Keep failing the run when the Substack archive cannot be read.** Fail-closed
  is defensible for a paywall, but it makes a 20 ms `400` on an optional lookup
  indistinguishable from a dead source, which is exactly the defect.
- **Add `error_detail` as a new column.** It already exists.

## References

- `docs/plugins.md` §6, §13
- `backend/app/plugins/sdk.py` (`FailureKind`, `SDK_VERSION`),
  `backend/app/plugins/feedparse.py` (`http_failure`)
- `backend/app/services/sources.py` (`_CHECK_CODES`)
- `plugins/substack/substack/__init__.py` (`_audiences`, `_is_paid`)
- ADR-0043, ADR-0044
