# ADR-0056: Release a duplicate cut that guarded nothing

- **Status:** accepted
- **Date:** 2026-11-08
- **Accepted:** 2026-11-08
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0171, ADR-0003, ADR-0045, ADR-0052, ADR-0054

## Context

The duplicate rule is enforced at **selection** (`docs/composition.md` §2 step 4):
an item whose `canonical_url` another section already selected is cut
`duplicate_of`. Selection is the only place that can do it cheaply — the
replacement, enforcing it where the walk places items, costs a block slot: a twin
would have to be placed (and then cut) instead of never entering the paper, so it
could push a different story out of a capped block.

Selection registers the URL when a section **selects** an item, not when the walk
**prints** it. So the rule is an over-approximation in one direction: a section
that registers a URL and then sheds the story for space still suppresses every
later twin. The 2026-11-08 measurement (TASK-DK0164) is that the paper then prints
no copy at all:

```
early  selects Twin (url X)  ->  the walk cannot start it: cut_moved_for_space
mid    selects Original (url X) -> duplicate_of, because early selected Twin
paper  prints one of them: neither
```

The reader is protected from a duplicate the paper never had, and loses a story.
`test_hand_back_limits.py` pinned that behaviour and named the fix.

## Decision

We will keep the duplicate check where it is, and add one bounded post-solve pass
that releases a duplicate cut when the paper prints no copy of its URL:

1. find `duplicate_of` rows whose canonical URL no placement carries;
2. offer that item to a block in **its own section**, respecting the block's
   authored `max`, its media, and the contents exclusion;
3. solve **once**;
4. keep the new paper only when the released item prints **and** every
   previously printed placement still prints.

Three properties make this safe to ship:

- **It cannot make a paper worse.** A refused release returns the paper untouched,
  so the pass is a strict improvement or nothing.
- **It is bounded by construction.** One pass, one solve, no chain: the release
  does not trigger another release or a hand-back. This is a fixed pipeline, not a
  loop (AGENTS.md: no implicit state machines).
- **The accounting stays at selection.** Caps were already spent there, so a twin
  never displaces a story that the section's cap admitted.

The release runs between the hand-back (ADR-0052) and the Contents refresh, so the
pointer pass reads the paper that will print.

## Consequences

### Positive

- A story the reader would have lost now prints, and the duplicate rule applies
  only where a duplicate actually exists.
- The refusal path is silent but truthful: the `duplicate_of` row stays, and it is
  accurate — the item *was* a second copy of a URL another section selected.
- The pass reuses the hand-back's shape (`Revised`, `extend`, target search), so
  the composer has one idiom for "revise the solved paper", not two.

### Negative

- A fourth solve in the worst case (paper, hand-back, release, Contents refresh).
  Each is bounded and independent; the composer's own ceiling (24 pages, 200 items)
  bounds the work per solve.
- One more pass to hold in mind when changing selection: the URL set that selection
  writes is now read by a second consumer.
- `COMPOSER_VERSION` does **not** move. A version marks a change in how a stored
  row is read (ADR-0032, ADR-0039); this pass changes which stories print, not the
  shape of a row. A stored edition keeps meaning what it said.

### Neutral

- Transitive release is not attempted. If a release would make a *different* twin
  printable, that waits for a later edition: one pass, one answer.
- The monotone rule is hard to reach in practice, because the walk grows a section's
  pages rather than drop a story. It is cheap insurance against a future change that
  makes displacement possible.

## Alternatives considered

- **Enforce the duplicate rule in the walk, and drop the selection check:**
  rejected. It trades this defect for a worse one — a twin consumes a block slot at
  selection and can push an unrelated story out, which the reader cannot see and
  cannot explain.
- **Fix only the reason, not the paper:** rejected as insufficient. It stops the
  reader being misled but still costs the story.
- **Re-run selection once the release is known:** rejected. Selection's outputs feed
  caps, claims and Contents; re-running it is a second composer, not a pass.
- **Release every `duplicate_of` row unconditionally:** rejected. Two copies of one
  URL in one paper is exactly what the rule prevents.

## References

- `docs/composition.md` §2 step 4, §5 reason codes
- `backend/app/composition/release.py`, `backend/app/composition/recovery.py`
- `backend/tests/test_duplicate_release.py`,
  `backend/tests/test_hand_back_limits.py`
- TASK-DK0164 (the measurement), TASK-DK0170 (the phase split)
