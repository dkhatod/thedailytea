# ADR-0088 amendment 14: what an event carries

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: Proposed (TASK-DK0489, DESIGN APPROVED 28 November 2026; a human merges it with the code)
- **Date:** 2026-11-28
- **Related:** `docs/plugins.md` (event time axis), ADR-0088 §8, ADR-0094 (pictures state their pixels), ADR-0097 (non-article facts and forms), TASK-DK0489

## Context

A real London `all_events` fetch held 45 cards. The site showed 45 images, 45 venue lines
and 3 prices; the stored payloads held none of them. The venue line was also lost because
the live class token is `dotdotted` beside `location`, while the plugin matched the whole
class attribute. The events art study cannot work from that record: it has no plate and no
place.

The owner also ruled that event times will later print in the venue's clock, with the zone
named only when it differs from the reader's. That print rule belongs to the forms work; the
facts must already carry the zone or forms will have to guess it.

## Decision

1. An `event` item from `all_events` carries the page's stated facts under additive payload
   keys: `image{url,width?,height?}`, `venue`, `address` and `price`. A key is absent when
   the page states no value. The existing `location`, `starts_at`, `date_text` and `timezone`
   keys keep their names and meanings; old stored versions remain readable.
2. A location split yields an address only where the page states a separator. A venue name
   with no separator states no address. The plugin never invents one.
3. The `all_events` facts adapter reads `payload.image` as the item's `picture` (the shared
   reader in `app.curated.facts.pictures`) and reads `payload.venue`, else `payload.location`,
   as `place`. It does not route events through the generic adapter, which would lose the
   declared `starts_at` time axis.
4. `When` gains an optional `zone: str | None`, the source-stated IANA clock of the event.
   It is data only in this amendment: no form prints it. The field is optional, so a stored
   fact without it still parses and `SCHEMA_VERSION` does not change. A reader that shows a
   venue clock later reads this field rather than deriving a zone from the instant.
5. The plugin drops an event whose `starts_at` is past `now - 12h` before it emits the item.
   The 12 h value is the composer's existing grace (`app.composition.itemtime`). The plugin
   boundary forbids importing that module, so the plugin keeps a named mirror and a test
   asserts the two constants stay equal.

## Consequences

- Every card with a banner now reaches the art study as a sized picture. Native size comes
  from the page's encoded asset name, never from the 500x250 render transform; an unreadable
  encoding leaves size absent.
- A renamed location class no longer silently blanks the place. Class tokens are matched by
  prefix, and a minimal real-page extract is committed so the next drift has a red test and
  a one-command recapture.
- Facts produced before this amendment have no `zone` and keep their old bytes. New facts
  carry it when the source config states one.
- The 12 h rule exists in two modules. The equality test is the guard; changing one without
  the other is a deliberate ADR change, not a local edit.

## Alternatives considered

- **A selector library or `web_recipe` selector tree:** rejected. It adds a host path and a
  dependency for one walled page, and still needs the same prefix heuristics after drift.
- **Route `event` through the generic adapter:** rejected. The generic adapter states no
  `When`, so the declared event time axis would disappear from facts.
- **Put the zone in `place` text:** rejected. Forms need the zone as data to compare it with
  the reader's zone; prose cannot support that rule.
- **Share the grace through the plugin SDK:** cleaner long-term, but it touches a gated seam
  and would need its own amendment. The mirror plus equality test is the smaller, reversible
  step for this lane.

## References

- `harness-local/agent-workflow/evidence/events-capture/DATA-REPORT.md` (45-card site vs payload counts)
- `harness-local/agent-workflow/evidence/events-plugin/` (design, fixture provenance, fetch counts)
- `plugins/all_events/all_events/__init__.py`, `backend/app/curated/facts/adapters/all_events.py`
- `backend/app/curated/contracts/facts.py` (`When.zone`)
