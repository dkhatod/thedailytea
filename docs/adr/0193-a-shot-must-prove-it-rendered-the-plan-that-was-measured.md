# ADR-0193: a shot must prove it rendered the plan that was measured

- **Status:** proposed (owner reviews)
- **Date:** 2026-12-14
- **Deciders:** owner, manager
- **Related:** ADR-0114 (the spotlight band), `scripts/edition_reel/page_png.py`, `scripts/edition_reel/pages.py`,
  `harness-local/agent-workflow/evidence/{slack,hole}/`

## Context

Twice tonight, a rendered page was not the page that had been measured:

1. the foot-slack lane found `page_png` reporting a **compose-cache miss** for its own key, so the PNG could
   have come from another plan — it closed it by comparing the shooter's bundle to the measured plan (all
   40 pages equal on that run);
2. the page-hole acceptance run compared the two directly and found they are **different editions**: the
   render has **39** pages against the measured **40**, **35** measured picture addresses absent from the
   render and **13** never-printed ones present. Not a subset — a different composition.

Both times the artefact looked fine, and one of the two nearly became the evidence for an owner ruling. A
picture of a paper nobody measured is the most convincing kind of wrong: it cannot be argued with.

The underlying fact: the composer is **not deterministic across calls** on this machine (cache state, pin
step, planner seed), and `page_png` composes its own edition rather than rendering the plan it was handed.

## Decision

**We will make "the shot is the measured plan" a checked contract, not a hope.**

- `page_png` records the compose key it actually composed (and the plan's own digest), and **refuses to
  render** a plan whose key it cannot reproduce — printing the two keys instead;
- every evidence artefact that pairs a plan number with a PNG carries **plan digest == render digest**, or
  it is labelled *illustration, not evidence*;
- the A/B and comparison readers (`pages.py`, `engine_ab_*`) read the digest from the same record, so a
  lane cannot quote a page count from one composition and a pixel from another.

What does not change: composition itself, the planner, the cache format. This is a provenance check on the
seam between measuring and shooting.

## Consequences

### Positive

- A ruling can no longer rest on a picture of a different paper — the failure that cost a re-measure tonight.
- Two independent sightings of the same class become one foundation instead of a third patch.

### Negative

- When the composer is non-deterministic, a shot will now **fail** where it used to produce a plausible
  picture. That is the point, and it will feel slower before it feels safer.
- Old evidence with no recorded digest becomes explicitly *illustration*, not proof — some of tonight's
  images will be downgraded where they are re-cited.

### Neutral

- The digest is one string; the cache already knows a key, so this is mostly plumbing and refusal.

## Alternatives considered

- **Re-render inside the measuring process:** rejected for now — it makes the shooter a composer, which is a
  bigger change and does not solve non-determinism.
- **Trust the cache key alone:** rejected — the first sighting was exactly a cache *miss* that produced a
  plausible page.
- **Label everything an illustration:** rejected — a page's air is the owner's ruling; the evidence has to
  be able to carry it.
