# ADR-0126: Paper settings is the v5 surface

> **Implementation notice (2026-12-12):** The v5 route shipped; this proposal was not thereby accepted. For new work see [Paper Settings](../product-architecture.md#paper-settings-decisions-under-pressure) and [saved section choices](0138-a-reader-states-a-sections-room-hiding-and-order.md).

- **Status:** proposed. The owner chose this direction and settled its open calls on 2 December 2026; a human merges the ADR with the code.
- **Date:** 2026-12-02
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0532, TASK-DK0442, ADR-0088 amendment 09 (accepted), ADR-0096, ADR-0043 (expired), `docs/mockups/curated-edition/settings-v5.html`

## Context

The product still serves the settings screen of the retired composer. That
screen edits layout sections, blocks, looks, widths, windows, ranking, caps and
margins. The curated engine does not read most of those values: it reads a
paper's sources, each source's desk and treatment, the paper's schedule, and
the style. A reader who edits the old screen can believe they changed the paper
when nothing will print differently.

The owner approved `docs/mockups/curated-edition/settings-v5.html` as the
settings design on 22 November 2026. TASK-DK0442 records that the owner chose a
curated-native settings replacement and endorsed the v5 Look gallery, while
deferring advanced customisation. Design §6.4 and plan §8.0 record the same
direction: sources, editions, reading and look replace the structural screen.
On 2 December 2026 the owner chose a full cutover now, with the engine-true
controls, a display-only Look gallery, advanced controls behind More, and the
Memory row wired when feasible.

Three facts limit an honest build:

1. The engine already reads `profile_sources.desk`, `profile_sources.treatment`,
   `profile_sources.alias`, mute and the paper's schedule.
2. No per-paper Look is stored. The style names Looks, but a reader's choice
   cannot be saved today.
3. The Memory row's read and forget endpoints are shipped; its counts are
   derived, not stored (ADR-0096 §4).

## Decision

We will serve one settings surface at `/papers/<slug>/settings`, built to the
v5 design, and remove the old structural settings screen in the same change.

1. **One surface.** The paper page offers a Library, the sections of the paper,
   arrival, Look and Memory. The old layout inspector, its block editors and
   its page-margin controls are gone from the product.
2. **A control says what it does.** A control may claim to save only a value
   the curated engine reads: a source's desk, treatment, alias or mute for this
   paper, and the paper's delivery days and time. A control with no store is
   drawn but marked "not saved yet"; it never implies an effect.
3. **Advanced stays behind More.** Legacy controls survive only where a stored
   field still gives them meaning. A control the engine ignores is either
   deleted or drawn disabled with the words "Not saved yet". Section name,
   format, order and hide are drawings. Memory sits here: counts from this
   paper's editions and opens, plus Forget what I opened in this paper, after
   an 8-second Undo.
4. **The Look gallery draws Looks, not a saved choice.** It reads the names and
   lead-page drawings from the style. It shows the current default and states
   that choosing a Look is not yet saved. Per-paper Look persistence needs its
   own decision and store.
   4a. **The Library opens on this paper.** An All your sources switch reaches
   the whole account; counts follow the switch, and every write still goes
   through this paper's row. Preview opens today's paper and says so.
5. **Mutations are scoped and reversible.** Every write takes the reader's
   user id. Another reader's resource returns 404. A destructive edit offers
   Undo. The surface still loads and submits without JavaScript.
6. **Deletion is part of the change.** Dead components, routes, tests and
   documents for the old screen are removed; no compatibility alias keeps the
   retired surface reachable.

## Consequences

### Positive

- A reader sees only choices that can change the paper they get.
- The settings page finally looks like the product and matches an approved design.
- Deleting the old screen removes an entire class of stale-settings confusion.

### Negative

- Power readers lose structural controls that no longer change the paper.
- The Look gallery and other unbacked controls show a future, not a setting.
- Full cutover follows the accepted ADR-0088 amendment 09; this ADR still needs a human merge.

### Neutral

- No schema migration is required for this decision. Small scoped API routes
  may be added where no read or write path exists.
- The engine's composition rules, rankers and reason codes are untouched.
- Memory counts remain derived; Forget deletes this paper's opens after an
  Undo window, never printed history.

## Alternatives considered

- **Extend the old screen:** keeps ~1,600 lines of controls that the new engine
  ignores. Rejected.
- **Ship v5 at a second route:** safest, but leaves two settings surfaces and
  no replacement. Rejected by the owner, who chose full cutover.
- **Mockup only:** records the design but leaves the misleading screen live.
  Rejected by the owner.
- **Add per-paper Look persistence now:** useful, but a backend and API decision
  that this settings cutover does not need. Deferred.

## References

- `docs/mockups/curated-edition/settings-v5.html` — owner-approved design.
- `docs/curated-edition-design.md` §6.4; `docs/curated-edition-implementation-plan.md` §8.0.
- `docs/adr/0088-amendment-09-curated-only-cutover.md` — accepted cutover decision.
- `docs/adr/0096-the-paper-remembers-in-ids.md` §4 — Memory row.
- `docs/adr/0043-the-paper-settings-surface.md` — expired settings direction.
- TASK-DK0442, TASK-DK0532.
