# ADR-0088 amendment 37: a room past the floor owes an account

- **Status:** accepted (manager, for the owner's review of 14 December 2026)
- **Date:** 2026-12-14
- **Amends:** ADR-0088 (`docs/adr/0088-the-curated-engine.md`), and by reference the page kit's
  §7.5 (the trailing room) and §8 (the one-sixth law) as `docs/curated-edition-design.md` §12.4
  states them
- **Related:** `docs/curated-edition-design.md` §12.4 (space), `docs/adr/0120-a-desk-states-its-page-cap.md`
  (the same shape of rule: a stated threshold, a structured reason, a weight), ADR-0121 (the
  cover's absent picture)

## Context

The page kit states a floor: "a trailing room above `pour.max_trailing_slack_px` is a gap the
reader sees, not air" (§7.5, read by `flow/pour/pour_section.py` in `_stands_hollow` and
`_fills_large_room`). The number lived only as a `.get(..., "220")` default in those two
functions: no style stated it, no rule read it, and nothing could fail on it.

On `day-2026-12-01` a4 (40 pages, the plan the absence mechanism composes) the sheet leaves
2 809 px of empty foot across 23 pages. Four pages are past the floor with nothing accounting
for them: page 22 at 533 px, 23 at 269, 28 at 434 and 29 at 637. The critic named all of them
with `slack.over_limit` — the same row it prints for a page 60 px short — so a reader of the
critic could not tell 637 px of unexplained room from a foot 152 px over the one-sixth law, and
a lane diagnosing a missing picture nearly folded this second defect into the first.

The owner's A/B ruling of the same day settles what the measure must be: the pane he rejected had
a **smaller** foot than the one he kept (1 px against 12) and a 36 px hole down one column (19 px on
the pane he kept), 19 % more interior air (108 px against 91). Foot slack alone would have
recommended the rejected page.

## Decision

1. **The style states the floor.** `pour.max_trailing_slack_px` joins `pour.fill_floor` in the
   style's labels at 220. `flow/pour/pour_section.py`'s two readers take the label and fall back to
   one named constant, so the number has one owner.
2. **A rule asks for the account, on two measures.** `critic/rules/space.py::room` runs as
   `room` in `RULES` and names `room.unexplained {slack_px, hole_px, floor_px, cause}` where
   either measure passes the floor: the measured foot (`slack_px`) or the tallest mid-column
   hole (`hole_px`, the largest vertical gap in one column's merged ink), with `cause` saying
   which — `foot`, `hole` or `foot+hole`. Weight 30 in `PROVISIONAL_WEIGHTS`: above `slack`'s
   20, because the flow had its own number and missed it.
3. **The account is a closed set of codes the plan already writes**: a composed department's
   own field (`fit.more_last_page`, `fit.end_field`, `fit.colophon_page`, `fit.colophon_sheet`),
   a room the pour shared or a quote that needed a page (`layout.page_shared`,
   `layout.fill_needs_a_page`), a close's designed air (`page_end.designed_air`,
   `page_end.band_form`, `page_end.band_rationed`). A page that breathes owns its void (`air`),
   the last page's room is the end panel's (`slack.last_page`), and a page that reserved a frame
   the run cannot serve is the run's capability and not the page's
   (`material.picture.absent`, compared by picture **source identity**: the item's body prints
   on such a page with no frame at all, so an item-level exemption would have excused the two
   pages of the 1 Dec paper this rule exists to name).
4. **The floor and the one-sixth law keep separate owners.** `slack` owns the law (the widest a
   foot may be) and `room` owns the floor (the widest a foot may be unexplained); the tests pin
   the floor above the law so the two rules can never name one page for two different numbers.

## Consequences

- The critic names four pages on the 1 December paper — 22 (533 px), 23 (269), 28 (434) and 29
  (637), all `cause: foot` — and excuses page 15 (208 px, under the floor) and page 30 (the
  breather, which breathes). **The interior-hole measure finds no page over the floor on this
  sheet**: the sheet's largest mid-column gap outside an accounted page is 176 px (page 7). Its
  real sideways deformity is page 15's 130 by 750 px empty strip inside the second column, a
  *width* misfit that no height measure can see — stated here so the next lane does not read
  this rule's silence as a pass.
- **Nothing on the paper moved.** The a4 plan on this amendment's branch is page for page
  identical to the plan before it: 40 pages, 2 809 px of slack, the same findings. The only
  difference in the plan's `badness` is the four rows' weight (+120). The rule is a judgement
  about the plan, not a change to it.
- A page that lawfully ends short must now state why. That is the guarantee
  `docs/curated-edition-design.md` §12.4 already promised ("the page ends short and the edition
  records why") and none held.
- **What it cannot see**: it reads the plan, never the drawing, so it cannot tell a page that
  ended short because the material ran out from one that ended short because the pour would not
  reflow. Both are named; the fix for a lawful one is a stated account, not a smaller page.

## Alternatives rejected

- **Leave `slack.over_limit` alone.** It is the one-sixth law and it must stay: a foot past one
  sixth is a fault whatever explains it. Two thresholds, two owners.
- **Fix the room instead of naming it.** Measured and rejected in this lane: the only change
  available to the pour (not spending a section's break where the department prints nothing)
  removes four rules with no story under them and *raises* the sheet's slack by 48 px per page
  and its `badness` by 8 %, because `slack_cost` pays the flow for ink. Filling the room is
  `pour_page._filler`'s deferred plumbing ("the law stays, the plumbing is next"), which needs
  its own lane and its own measurements.
