# ADR-0088 amendment 23: FormRoute is the one seam

- **Status:** tracked draft; the owner accepted the rule on 2026-11-29
  (`harness-local/agent-workflow/owner-review/ADR-REVIEW-2026-11-29.md` §4). **Not merged**:
  gated tier, the owner merges it with the code.
- **Date:** 2026-11-30
- **Deciders:** the owner; manager rulings `evidence/formroute-seam/RULING-KICKOFF.md`,
  `RULING-DESIGN.md`; design `evidence/formroute-seam/DESIGN.md`.
- **Related:** ADR-0088 and amendments 11, 15, 16; `docs/extension-seams.md`;
  `harness-local/agent-workflow/EXTENSION-ACCEPTANCE.md`.

## Owner rule

> A section's page layout ("form") is chosen in ONE place, from style data. A new section or
> a new look adds data, not engine code. This is the door for goal E2 (looks are data).

## Context

The extension scout measured the holy-grail claim false at the integration base: a Film
arrival needed nine engine files and about 100 edited lines. Five hand-kept vocabularies
caused them: the route's fact-path allowlist, the desk ids and desk metadata, the printed
words in the watch form, the `PageRole` list in two languages, and the missing typed family
for source-stated scalars. A second chooser at `editor/direction.py` would decide which of
several matching routes prints, contrary to amendment 16's one judge.

## Decision

1. **The typed fact models own the route vocabulary.** `Entry`, `ItemFacts` and `BodyBlock`
   fields derive `FACT_PATHS`; `Measure(code, value, unit)` is the one typed family for
   source-stated scalars (year, runtime, rating, views, minutes). `Entry.measures` and
   `ItemFacts.measures` carry it; the inherited `ShapeFacts.metrics` family stays untouched.
   A mapping states a fact; no engine list must be edited to route on it.

2. **A route is a candidate, not a choice.** `select_routes` validates every style route and
   returns every match. Every selection states `route.selected` and `route.rung`; a style
   that states a preference or a non-body slot adds `route.candidate` and the matching
   `route.preference` / `route.closing` reason — all `{kind, code, params}` with scalar
   params and a style sentence. A default route keeps today's two-reason record. Style order
   seeds the incumbent whole plan; J5's existing `form` candidate axis offers the rest to
   the one judge. `editor/direction.py` stamps the route it is given; it never selects.

3. **Style owns the words and the desks.** `desks.json` states desk names and formats;
   `FormRoute` states `folio_label`, `credit_label`, `desk_label` and `page_slot`. Flow code
   reads the named label with today's literal as the default, so a shipped day prints the
   same bytes. A closing page reads the generic `closing.head` label, so a new department
   adds words, not a branch. A closing route is a page slot, not a department branch.

4. **One generated display vocabulary.** `contracts/page_roles.json` is the authority for
   `PageRole`; `scripts/gen_page_roles.py --check` keeps the Python literal and the
   TypeScript union identical and adds `closing`. No stored-edition schema changes; no new
   `Reason.kind`.

5. **What a route hands the composer.** The editor emits a `RouteSelection`: the route and
   rung ids, shape, desk, counts, slots with their typed facets, band sort, floors, drawer
   name, page ownership, page slot, label keys, preference and its reasons. Flow composes
   from that record; it does not import a department. This is the plug point a later
   composition language will read: a route selects and words a page, the composer decides
   how to draw it. This amendment adds no drawer-specific interface.

6. **Cost accounting.** One engine seam is paid once. The reconstructed data-only probe is
   the standing extension judge: `FRICTION 0` with the engine seam hidden is this lane's
   gate; the seam's one-time line cost is reported beside it and never hidden in the claim.
   Net engine lines down is a separate integration decision, not this seam's gate.

## Consequences

- A new department arrives as a mapping, a route row, word rows and a desk row. No edit to
  `editor/direction.py`, the desk lists, the fact-path allowlist or the role unions.
- Two routes that match the same day reach one judge; preference is a reason, not a rule.
- A route can own a closing page before the colophon with typed numbers and style words.
- The next lane migrates Anime onto the generic composer. The critic's term/weight registry
  (LEDGER row 16) and the larger per-department deletions remain separate owned work.

## Not proved

The probe reconstructs five narrow falsifiers; it does not fetch a plugin, render a PNG or
judge a finished time mosaic. No owner visual verdict is claimed. Row 16 (judge terms from
style data) is deliberately out of scope.
