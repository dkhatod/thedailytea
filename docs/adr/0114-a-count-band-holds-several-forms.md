# ADR-0114: A count band holds several forms; the night's material and recent nights choose one

- **Status:** accepted (manager, under the owner's grant; DECISIONS-LOG D63). Built after page-shapes B1b-3 lands (it owns the
  shape files), as Anime forms set AF1.
- **Date:** 2026-12-01
- **Deciders:** owner ("extensible, flexible, curated, modular, minimum"; "dynamic, up to 12"), art director
- **Related:** ADR-0111 (columns are data), ADR-0112, ADR-0113 (treatments), `contracts/form_route.py::RungSpec`,
  `docs/art-direction.md` §10, `harness-local/review/anime-thumbs-2026-12-01/` (eight forms for one night; critic + owner notes).

## Context

The Atelier drew eight strong Anime pages for one two-show night. The outside critic found that **none** survives a
different night as a fixed layout (one show, three shows, poor art). The owner wants variety, pages that hold up to 12 shows,
and the minimum mechanism.

The engine already has most of it. `FormRoute.rungs` is a density ladder: each `RungSpec` names a form for a count range
(`min_entries`..`max_entries`, counted by `count_from: franchises`), and `followers` lets a lead form be followed by bands. The
fit law (B1b-2) refuses a shape that does not fit and falls to the next. What is missing: a rung holds **one** form, so a
two-show night always prints the same page, and a form cannot state what material it needs.

## Decision

1. **A rung holds candidate forms.** `RungSpec` gains `candidates`: each is a form id, its `needs` (fact predicates such as
   art depth, a mask at print resolution, a native title, a still at ≥ the panel's pixels) and a `preference`. The old single
   `form` is the one-candidate case; existing styles do not change.
2. **The chooser is one function.** Among candidates whose needs hold and whose shape fits (the fit law), it takes the highest
   preference, minus a recency term for a form printed on the last nights for the same desk. Every choice states
   `{kind: form, code: form.chosen | form.needs_unmet | form.recent, params}`.
3. **Large nights are composed, not stretched.** A form holds a declared count range. A night with more shows than any lead
   form holds takes a lead form for the top shows by interest, and the rest go to follower bands (a gallery hang of prints with
   wall labels scales to 12). No form is drawn past its range.
4. **A new form is data plus at most one new treatment.** It is a recipe of existing primitives and ADR-0113 treatments, a count
   range and its needs. If it needs a new capability (a full-resolution mask, rotation), that capability is a foundation entry
   that every later form may use.

## Consequences

- Positive: each Atelier winner becomes a candidate row; the paper varies across nights without a new branch; a night of one,
  two or twelve shows always has a form that fits, with the diptych and the list as the always-fitting floor.
- Negative: the recency term needs the last nights' chosen forms (from stored editions). The chooser must stay one function.
- Neutral: forms that need a capability not built yet (A1 break-out: full-resolution mask; A6: rotation) stay in the style
  with unmet needs, and the reason says what is missing.

## Alternatives considered
- One fixed layout per show count: no variety; rejected by the owner.
- A layout engine that stretches one form to any count: the critic's finding shows forms break past their range. Rejected.
