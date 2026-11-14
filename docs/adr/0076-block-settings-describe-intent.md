# ADR-0076: A block's settings describe intent; the look, width and height are the composer's

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** **accepted by the owner** (2026-11-11). Acceptance is not implementation: the derived
  look/width/height, the silent save and the conditional wording are proved by tests, and no rendered
  page has been judged.
- **Date:** 2026-11-10
- **Deciders:** Dhruv Khatod
- **Related:** Q49, Q50 (`harness-local/answers.md`); ADR-0038, ADR-0039, ADR-0040, ADR-0044;
  `docs/composer-extensibility.md` §9; `docs/looks-and-arrangement-design.md` §2, §6, §11

## Context

A block in a schema-3 layout accepts ten keys. Five styles, eight looks, six widths and four
heights are closed sets, so the surface describes about a thousand combinations of role, look,
width and height — for a shape of paper where every fixture here writes `{key, style, max}`, and
the `front_page` preset writes exactly that. The validator already accepts the three missing keys
(an absent one means "the default applies"), so this trim removes the *need* to state them, not a
refusal.

The composer has always filled them: `looks.resolve_look` picks the look from the block's role
and its items' kinds, `widths.resolve_width` reads an absent width as Automatic, and
`heights.height_rows` reads an absent height as "the measure decides". Those answers lived in
three modules, in three forms, so no surface could state the default once.

## Decision

A person writes a block as `{key, style, items, max}`. The rest is derived.

1. **One home for the derivation.** `app/composition/block_defaults.py` states the triple —
   `BlockDefaults(look, width, height)` — for a style, a list of item kinds and an optional panel
   media. The look is `looks.resolve_look` at the widest span a page has, so the default table is
   not restated: the composer's own resolution is the answer, and the narrowing a narrow span
   causes stays the composer's. The width and the height are Automatic on every row, for rule 4's
   reason.

   | block as written | look (with room) |
   |---|---|
   | `style: lead`, `style: story` | story, whatever the kinds |
   | `style: brief`, `style: rail` | brief (a rail is never a tile grid) |
   | `style: panel`, a media panel (`video`, `audio`) | tile |
   | no style, text kind `article`, `newsletter` | story |
   | no style, picture kind `track`, `album`, `video`, `photo`, `anime_episode` | tile |
   | no style, audio kind `podcast`, `audio` | row |
   | no style, kind `event` | agenda |
   | no style, kind `release`, `status_event` | line |
   | no style, kind the registry does not know | brief |

   A style settles the look on its own; the kinds matter only when no style is written. Role rules
   still apply at print time, so a chosen `tile` in a rail narrows to `row`, and a lead is a story
   whatever was chosen.

2. **An explicit value always wins.** A layout that sets `look`, `width` or `height` keeps it, is
   validated exactly as today, and composes exactly as today. The derivation is a default, never
   an override and never a migration: no save path, composer path or test writes it back into a
   layout.

3. **Validation gets simpler, not looser.** Absent `look`, `width` and `height` are valid, as they
   already were. A present but unknown value is still `bad_value`; the closed sets, the contents
   target rule and the archive rule are unchanged.

4. **Width and height derive to Automatic, and that is the decision.** Pinning a width from a
   style would not be a default: `arrange.honours_roles` reads any pinned width as the reader
   overruling the lead-and-rail promise, so a rail given Narrow by derivation would undo the
   arrangement the paper exists for. Only the look is a choice the catalogue can make on the
   reader's behalf.

## Why fewer fields

This is Q50 applied to block fields, not a tidy-up. Settings express intent — which slots, in what
order, holding what — and the page is decided inside them. A field that fixes a span, a row height
or a position as a requirement is a decision taken away from the composer, and a layout that can
demand geometry can print a worse page because a slot demanded it on a day the material is thin.
Fewer fields help the reader: the paper keeps the room to decide, and the room to stay airy where
air is the answer.

## Why the trim is safe

- **The defaults agree with the code that prints.** `backend/tests/test_block_defaults.py` reads
  every block written by a fixture layout in `backend/tests` and every kind the slice fixtures name
  in `scripts/slice/fixtures/`, then asserts the derived triple equals the composer's resolution
  for an absent key — computed from the same functions.
- **The page does not move.** The same test composes a block with no triple and one with the
  derived triple, for every style and fixture kind, and compares page, row, column, spans and the
  look each printed.
- **The save path stores what it was given:** a block written with its style alone validates and
  is stored key for key, so it reads back with the three keys absent and takes the composer's
  default path, not a frozen value.
- **Decided from defaults and fixtures, not from production rows.** The owner chose not to survey
  saved layouts, so a saved layout using a value no fixture uses is covered by rule 2 — an
  explicit value wins — not by evidence. The risk is a *stale default*: a derivation that later
  disagrees with the composer. That shows as a wrong preview, not a changed paper, and the
  equality test fails first.

## What would make this wrong

- **A second table.** Anything that restates the defaults instead of calling `block_defaults` can
  drift; the equality test catches a drift in the triple, not a surface that computed its own.
- **A surface that writes the default back.** Then every paper freezes today's answer, and a look
  the page narrowed prints afterwards as the reader's choice.
- **Kinds arriving in another order.** The default look reads the first kind, the composer the
  first item placed, so a block admitting several kinds can print a look the preview did not name.
- **A width or height default that stops being Automatic**, which turns a default into the
  geometry requirement Q50 forbids.

## Consequences

### Positive

One sentence describes a block, and the paper still prints the look its type suits. The default
has one home, so surface, validator and tests agree with the composer by construction.

### Negative

"Why this look" is read from the frozen `presented_as` record, not a saved key; and the derivation
is silent about spans, so a block the page narrowed prints a narrower look — and the answer now
says so in one place: `resolved.because: "too_narrow"` with `adjusted_from` naming what the person
chose (amendment 01 replaced the earlier `look_because` spelling with the typed reason).

### Neutral

The surface still offers the three menus; moving them behind the advanced control is frontend
work. This ADR records the decision the backend implements. The height names, their page shares
and the rows they buy moved out of `arrange.py` into `composition/heights.py`, so the derived
default and the composer read one constant rather than two.

## Alternatives considered

- **Keep all three in the surface:** rejected — it describes choices nobody makes and takes
  geometry decisions from the composer.
- **Derive a width from the style** (a rail is Narrow): rejected — a pinned width overrules
  `honours_roles`, so it would change papers rather than default them.
- **Store the derived triple on save:** rejected — it freezes today's default.

## References

- `backend/app/composition/block_defaults.py`, `heights.py`, `backend/tests/test_block_defaults.py`
- ADR-0039 (looks), ADR-0040 (width), ADR-0044 (height as a page share)
- `docs/looks-and-arrangement-design.md` §2, §6, §7, §11
