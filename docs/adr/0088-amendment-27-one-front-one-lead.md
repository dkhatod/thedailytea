# ADR-0088 amendment 27: one front, one lead, one cast

- **Status:** Accepted at merge by the project manager under the owner's written delegation; drafted in lane/cover with evidence at `harness-local/agent-workflow/evidence/cover/`.
- **Date:** 2026-11-30
- **Deciders:** the owner's recorded front-page verdicts ("one story owns the front"; "slop on a paper"), the KICKOFF and DESIGN rulings in `evidence/cover/`, and the ART DIRECTION ruling of 2026-11-30.
- **Related:** ADR-0088 amendments 04, 15, 19; ADR-0107; `THE-PAINTING.md` §Cover; `docs/curated-edition-design.md` §8.0 and §14.7.

## Owner rule

> One story owns the front. Masthead, date, lead picture and headline act as one typographic event; everything else is quiet and exact. A reason is recorded, not printed on the page.

## Decision

1. The editor remains the only author of `plan.lead` (`editor/edition_plan.py`). The cover consumes that choice. A new typed style row, `Style.cover` from `styles/magazine/rules.json`, names `lead_desks` (desks whose items may occupy the front's cast), `cast_rows` (1–4), and the picture permission and ratio for one subordinate cast story. No value is a Python literal.
2. When the editor's lead carries an honest picture, the front uses the mixed.html picture-lead anatomy: kicker, display headline of at most three lines, the lead's own picture at its honest size, credit, and at most four also-today lines in one numbering system.
3. When it does not, the front is a typographic event: the lead headline at display scale (at least eight times the cast's text size), its deck as a real sentence, and generous named air. The one strongest picture-bearing cast story may carry its own picture bound to its own headline, subordinate at the style's ratio and only above the style's pixel floor. No second lead is elected.
4. The cover prints no desk index, no item count, no duplicated minutes line and no reason prose. The contents owns the desk rows, also-today and the day's weights. A desk that is not admitted by `lead_desks` produces `Reason(kind="layout", code="cover.lead_refused", params={desk, item})`; a lead with no picture produces `cover.picture_absent_on_lead`. Both reach the colophon through typed `reason_text` labels.
5. A desk with no composed page prints no page number; the old literal `0` is refused. Bar widths for the day's weights come from the ledger's desk minutes, never from a hand number.

## Consequences

- A designer changes the front's cast size, desk permission or picture ratio in style data. A new desk or Look needs a row, not a new Python branch.
- The PagePlan gains no new field. Owners bind the cast picture to its headline through the primitive's `item_id` and `group_id`, so the critic can check that no orphan picture prints.
- `Style` gains one field with defaults; earlier style documents still validate. Reason codes are style-keyed and structured, as ADR-0088 requires.
- The POSTER family and new cover families remain deferred; this amendment adapts the six approved families only.
