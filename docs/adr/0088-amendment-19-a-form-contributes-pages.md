# ADR-0088 amendment 19: a form contributes pages to the paper

**Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: draft (S6 READING FRONT). A human merges this with the seam change.

## Context

Amendment 15 made one form route an art decision over typed facts. The Anime
department uses it: a programme day selects a route, a rung and five capability
records, and a drawer draws the pages. The Reading study (`evidence/news-art/`
in the owner's workflow) asks for a second department through the same doors:
one story per page, a lead of at most two pages, a cut at a natural break, no
briefs on the front, and the rest in More.

Three limits in today's engine stop a `news.front` style row from doing that:

1. A route's rungs count `entries`. An article states no entries.
2. The only drawer is an Anime band drawer, and it replaces every page of the
   paper after More and the colophon were computed (`flow/book.py`, `flow/form_render.py`).
3. An article carries no kicker in the records, although the approved study
   prints a desk marker above a feature and the one judge requires one kicker
   mark per routed form.

The owner's build rule (2026-11-29) says a new department is data only. A
second Python branch for News would fail that rule.

## Decision

A route states what it counts and how its pages are owned. Those are style data:

- `FormRoute.count_from` is `entries` or `facts`; `editor.route` counts entries
  or printed facts of the route's shape. `RungSpec.min_entries` keeps one name
  so both callers read the same record.
- `FormRoute.drawer` names a `FormRecipe` from `style.form_recipes`. A recipe
  states `owner`, the lead and feature page bounds, typed `requires` predicates,
  a `fallback`, a crop target aspect and the kicker's primitive role. No item,
  department, font cut or colour lives in it.
- `FormRoute.cut_role` names a key in `CutRule.windows`. `CutRule.windows` is a
  typed, derived view of the two existing role windows; `rule_for_role` is its
  one lookup. No second source of the minute values is introduced.
- `FormRoute.kicker_predicate` and `kicker_code` let a route state the rule and
  the vocabulary code. The editor still evaluates the predicate and emits the
  `art.form_kicker` reason; a style token only states the reader word in
  `labels`. The legacy Anime episode rule stays when a route states none. This
  amends amendment 10: a kicker on a routed article is a desk marker on the
  form, not a claim that the article is a deals post.

Composition gains a page source before it becomes a paper:

- `flow.form_compose.selected_recipe` reads the route and its recipe from the
  art direction. `flow.book._compose_at` re-pours the route-owned sections so a
  feature owns its page, then states the rest of the sections after them.
- Only routes with a recipe take this path. `will_render_form` stays true for
  the legacy whole-plan drawer, so the Anime round-7 look is unchanged.
- Cover, contents, More and the colophon stay in one PagePlan. More reads the
  printed ids after the recipe pages exist; no page invents a printed id.
- The final plan carries one kicker, one monumental and one fill mark on the
  recipe's pages. The marks are stamped after page furniture, so the reader and
  the one judge see the decisions on the bytes they read.
- A picture whose whole frame does not fit the recipe's target aspect keeps its
  whole frame and states `crop.gave_back`. No detector is added; a focus point
  is not a keep-whole box (owner's 2026-11-29 closure). A page bound that cannot
  seat a story falls back to the composer's bound and states
  `form.next_best_shape_after_photo`. Both reasons are `{kind, code, params}`
  sentences from `words.json`.

`editor.route` runs one validator for every new field. The path verifier and
the red tests in `test_curated_reading_front.py` are the falsifiers: a story
route counts facts; a routed paper keeps More and the colophon on three real
days; a News feature owns its page with a kicker.

## Consequences

- A third department (Film, Wikipedia "on this day") needs a `forms.json` row,
  token and word sentences, a recipe row and a StudyCheck config. No Python
  branch in the route validator, recipe compiler, cut authority, form direction
  or primitive set.
- The Anime drawer, `form_render.py`'s whole-plan overwrite and
  `cover_opening.py` are deliberately **not** changed in this amendment. Their
  migration into the recipe compiler is a named integration step after the
  Anime polish lane lands; this amendment leaves the frozen round-7 plan bytes
  unchanged.
- More caps are no longer owner-ratified data: [ADR-0101 amendment 01](0101-amendment-01-every-eligible-item-keeps-one-home.md) supersedes the terminal caps (20 December 2026 owner final ballot). The paper does not fill a sitting with briefs to satisfy a quota; the "no briefs" front is a recipe's page ownership, not a new setting.
- The old form-reason sentences gained one parameter (`count_from`, `value`).
  The structured codes did not change.
