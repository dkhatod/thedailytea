# ADR-0148: A form route states its material, and the plan states where that material stood

- **Status:** accepted (owner, 7 December 2026)
- **Date:** 2026-12-07
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0564, ADR-0147 (naming is not printing), ADR-0100 §2 (the desk
  claim ladder), ADR-0088 (the curated engine's contracts)

## Context

The 7 December 2026 working tree added an **Anime** desk (`desks.json`: `digest`, priority
16, claiming `facts.series_id in anilist:`). It also left `anime.grid` — the route that draws
a `programme` as the watch poster — naming `desk_id: "watching"` (priority 20, claiming
`kind == episode` and `shape == ranking`). The two statements disagree about who owns anime
episodes, and nothing said so:

- `editor/route.select_routes` skipped any route whose named desk printed nothing that day
  (`if route.desk_id not in occupied: continue`);
- so the watching day `watching-2026-11-28` lost its form entirely: `art.route` was `None`,
  `art.fallback` said `route.fallback {routes: 3}`, and the anime material printed as
  ordinary rows. A real day lost a page's worth of design in silence, and one test
  (`test_curated_j5_judge.py::test_a_trial_recipe_cannot_draw_on_another_routes_plane`) went
  red for a reason nothing in the plan explained.

Measured on that day: the episode item sits on `anime` (`desk_for` takes the more specific
claim), the route named `watching`, and the day's plan carried no form.

I considered deriving the seat from the partition instead of stating it. It does not survive
contact with the material: the day has **two** desks holding items of the route's shape
(`news` holds a digested article whose `shape` is also `programme`, `anime` holds the
episode), and a route's drawer is written for a kind of material, not for "whatever desk
holds this shape". Only a designer can say that the anime band belongs to the Anime desk.

## Decision

We will keep the desk a route names as **the designer's statement**, and make the
disagreement loud and diagnosable:

1. **The route row states the desk that owns its material.** `anime.grid` names `anime`.
   A style edit, one line, because "which department prints the anime poster" is a design
   choice, not a fact the engine can compute.
2. **The plan states where the material stood when a route could not seat.** `route.fallback`
   gains `held_by`: the desk that holds material of the routed shape, read from the day's
   partition (`editor.route.held_by`, the plan's own desk records). A lost form now says
   which desk took the material, so the fix is the style row it belongs to rather than a
   hunt through the composer.
3. **The engine does not move a form to another desk.** A route that names a quiet desk
   states the limit and prints the paper it printed before. Floating a form across desks
   needs its own decision and its own reason, because a drawer is written for its material.

## Consequences

### Positive

- The watching day keeps its form, and a second real day that holds anime material
  (`room-wire-mid-2026-12-02`) prints the anime page it was silently losing: 31 → 32 pages,
  More and the colophon shift by one.
- A route that loses its desk is diagnosable from the plan alone (`route.fallback.held_by`),
  which is what turns a red test into a one-line data fix.
- No engine behaviour changes for a style whose routes already name the desk that holds
  their material: the probe on `watching-2026-11-28` keeps its page count and moves only
  three form marks (`label` → `numeral`) on the pages the form now marks.

### Negative

- Two tables still have to agree: the desk claims and the route rows. Only a human can
  decide the overlap, and the plan can only report the disagreement after the fact. A style
  lint would need a representative fact per route, which is a fixture, not a fact.
- Deriving the seat — the more flexible-looking option — is refused with a measurement, so a
  future contributor must read this ADR before trying it again.

### Neutral

- `held_by` is an extra parameter on an existing reason code, so no reason-code row, no
  contract constant and no schema version change is needed (`route.fallback` keeps its
  sentence; the parameter is for the ledger, the critic and the colophon).

## Alternatives considered

- **Derive the seat from the day's partition** (a route seats on any desk holding its shape).
  Rejected by measurement: two desks hold the route's shape on a real day, and the tie is
  arbitrated by dict order rather than by design; a drawer written for anime material would
  have printed on the news desk that happened to hold a `programme`-shaped digest.
- **Let a route name no desk at all** (the shape's owner is always derived). Rejected: it
  contradicts D21 ("each desk states its own form") and cannot answer which letterhead a page
  carries when two desks print the same shape.
- **Refuse the paper when a route's desk is quiet** (`FormRouteError` at composition).
  Rejected: a reader would lose the whole edition for a missing poster page.

## References

- `backend/app/curated/editor/route.py` (`held_by`, `fallback_reason`)
- `backend/app/curated/editor/direction.py`, `backend/app/curated/editor/edition_plan.py`
  (`_partition`)
- `backend/app/curated/styles/magazine/forms.json` (`anime.grid.desk_id`)
- `backend/tests/test_curated_anime_route.py`, `backend/tests/test_curated_j5_judge.py`
