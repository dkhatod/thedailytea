# ADR-0088 amendment 35: a desk's character is its row

- **Status:** accepted (manager, under the owner's grant of 1 December 2026; ORDER.md C5)
- **Date:** 2026-12-01
- **Amends:** ADR-0088 (`docs/adr/0088-the-curated-engine.md`), and by reference amendment 27
  (one front, one lead) and amendment 30 (one row language for claims)
- **Related:** `docs/style-authoring.md` (the desk rows), `docs/composition-engine.md`,
  ORDER.md C5, EXTENSIBILITY-GAPS G2–G5

## Context

The engine still named desks. `flow/composition.py` asked `route.desk_id == "watching"` before
it printed a page dark, gave it the `watch` Look and the `watch` section; `flow/composition_effects.py`
and `flow/shape_layout.py` asked `style.look("watch")` for the palette a picture's ink is
measured against; `editor/desk_plan.py` asked `desk == "news"` before it read a row as a brief;
`flow/watch_continuation.py` asked `section.startswith("watch")` before it continued a desk, and
read the form token `plane.watch` by name. So an anime subsection, a second movement, or a
section that prints a list needed Python lines — the opposite of the goal in
`docs/art-direction.md` §1.

The cost was visible in the 1 December paper: the desk flow built the Watching slate's pages
without the desk's stock, so the continuation pages printed cream and repeated rows the art and
the list had already printed.

## Decision

1. **The desk row states its character.** `DeskRecord` gains five optional fields:
   `stock` (its pages print on a Look's ground), `look` (the Look id whose palette they take),
   `section` (the section id its pages state, else its format's), `continuation` (its remainder
   prints as one numbered list) and `plane` (the form-token id that list's floors and cuts are
   read from). A style that states none of them prints as it did before.
2. **Every page reader asks the row, never the id.** `Style.desk_row(desk_id)` and
   `Style.look_for_desk(desk_id)` are the only readers. `flow/composition.py` stamps a page's
   section, stock and palette from the row; `flow/shape_layout.py` and
   `flow/composition_effects.py` measure a picture's ink against the desk's Look;
   `flow/deskflow.py` gives every section a desk builds the row's stock and section id.
3. **A desk continues on its own stock, and the list prints once.** `flow/continuation.py`
   (renamed from `watch_continuation.py`) walks every desk whose row states `continuation`. It
   finds the desk's pages by section id or by a row that names the desk, keeps every page's own
   ink, prints the remainder after the art, and skips an item or a show the desk's art already
   printed. Its words are `continuation.*` labels and the desk's own name.
4. **A format states where its rows land, and what an event weighs.** `FormatSpec.list_form`
   (`briefs` or `rows`) replaces `desk == "news"`; the news desk's `briefing` row states
   `briefs`. `Style.weights` prices `premiere`, `finale` and `drop` for a page shape's cells,
   replacing the `2.0` in `composition_facts.weight_of`. The plane token prices the arrangement's
   `lead_bands` and `wall_size`, replacing the literals in `form_method.arrange`.
5. **A shape that prints no label still carries the desk's kicker.** `compile_form_marks`
   stamps the kicker on the page's first label; when a shape prints its head as the masthead
   and no label (the p1 shape with art), the head carries it. Found because a desk that
   correctly stops reprinting its programme item leaves the page without the label the
   kicker used to borrow from that row.
6. **Refusals stay named.** `check_section_rows` refuses a desk whose `look` names no stated
   Look, and a desk that continues with no `plane`; the message states the file, the key, the
   allowed set and the fix, as amendment 30 requires.

## Consequences

- `styles/magazine/desks.json`'s `watching` row states `stock: true`, `look: watch`,
  `section: watch_grid`, `continuation: true`, `plane: plane.watch`; `formats.briefing` states
  `list_form: briefs`. `tokens.json` states `lead_bands`, `lead_bands_phone` and `wall_size`;
  `forms.json` states `weights`. No engine line names a desk.
- The falsifier is `backend/tests/test_curated_desk_character.py`: a fixture style adds an
  `anime` desk (parent `watching`) with its own Look, stock, section, continuation and a route
  that draws it, and the composed paper prints three dark pages, a wall of the desk's shows and
  one numbered list holding the card the wall did not print — with zero engine lines. Without
  the five fields the same style is refused at load.
- The 1 December cream continuation is fixed at its cause: a desk's sections carry its stock,
  so its slate and the pages after it print on the desk's ground.
- `flow/desk_format.py`'s dead `watch_arrangement` and its four section-named arrangement constants
  are deleted; `deskflow._spec` collapses into `desks.format_spec`.
- The plan's `Page.section` for a composed desk is now the row's `section` (or the page's own),
  and a desk row with no `section` keeps the page's section — no style prints differently.
