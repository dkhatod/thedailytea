# ADR-0088 amendment 04: the Look is the paper's palette and its cover family

- **Status:** accepted (the owner approved it 18 November 2026, with the round that implements it)
  merges it with the code)
- **Deciders:** the owner
- **Related:** ADR-0088 (the curated engine), `docs/curated-edition-design.md` §14.8 and §15,
  `docs/mockups/curated-edition/settings-v5.html` (`STYLES`, line 597),
  `backend/app/curated/contracts/style.py`, `backend/app/curated/styles/magazine/looks.json`,
  `backend/app/curated/flow/furniture/covers.py`
- **Supersedes:** the `colour` style option (`House`, `Oxblood`, `Harbour`, `None`)

## Context

The style could recolour an edition through a `colour` option, but the colour only reached the
cover's stock and accent. The body's paper and ink were fixed tokens, and no choice said what
shape of cover the paper opened on. The approved v5 Look gallery states six named Looks, each a
whole palette and a lead family. The owner's ruling is that **the whole paper takes the Look** —
cover, contents, spreads and end page — and the lead family shapes which cover the day chooses.
A Look must be a data row: a new Look is JSON, never engine code.

## Decision

- `Style` gains `looks: list[Look]`. A `Look` carries `look_id`, `group`, `name`, `sentence`,
  four colours (`stock`, `ink`, `accent`, `second`, the mockup's `bg`, `ink`, `ac` and `pc2`),
  a `lead` family (`cover`, `type`, `full`, `split`) and a headline `weight`.
- The six gallery Looks ship as data in `styles/magazine/looks.json`, field for field from
  `STYLES`. Three-digit mockup hex values expand to six digits because the contract's
  `HexColour` is six digits.
- The paper's choice is a `StyleOption` with `option_id: "look"`. Its values are the six Look
  ids and its default is `paper` (House). It replaces the old `colour` option.
- The palette resolves **once**, at compose (`flow/plan_assemble.py`): `stock`, `chalk`, `accent` and
  `soft` come from the chosen Look; `paper` and `ink` remain the style's body tokens, because
  House's dark stock and Daylight's light stock both print their body pages on the same paper.
  Every renderer already reads `PagePlan.palette`, so no renderer changes.
- The Look's lead family filters the cover chooser (`LEAD_FAMILIES`). `cover` is the whole
  paper and is today's order, so House is unchanged. A narrower family reorders the same rules;
  when the day cannot draw a cover in the family, the day's own cover wins. The plan states the
  outcome as a structured reason: `cover.family` when the family was honoured,
  `cover.family_fallback` when it was not.
- The field is **additive and defaulted**: `Style.looks` defaults to an empty list, so an old
  style JSON stays valid and renders as House from its own tokens. The global contract string
  therefore stays `"1"` (the same compatibility rule as amendment 03: a field that defaults to
  the old behaviour does not move the contract version). The magazine style's own `version`
  moves to `"2"`, which is what the plan's provenance records.
- The Phone cover reserves the folio's **real** rendered height, not the one-line band, so a
  wrapped `Cover · picture lead` folio no longer sits over the feature list or extent line. The
  list and the end line still give way through the existing `fit.cover_list_cut` /
  `fit.cover_end_cut` reasons.

## Consequences

### Positive

- House and Daylight are proven on one composed corpus day with identical page structure and
  different resolved palettes; the critic finds the same structure on both.
- A new Look is one JSON row. The engine learns no colour and no Look name.
- The cover's phone footer collision is fixed with the fit reasons the A4 cover already uses.

### Negative

- `Palette.soft` now carries the Look's second picture colour instead of a muted body ink. The
  reader derives its muted ink from the page ink already, so the rendered surface is unchanged.
- House's accent resolves to the gallery's `#d8b276`, not the old `house-accent` `#9c7538`.
  Layout bytes are unchanged; the accent is the one visible House difference, and it is the
  owner's gallery value.
- The lead family is a new decision in the cover chooser. A `full` Look on a pictureless day
  states `cover.family_fallback` and prints the day's own cover.

### Neutral

- The stored page plan's shape is unchanged: six palette slots, already resolved.
- The old `colour` option's `None` state leaves with it. Print still uses the neutral print
  palette, and the critic's `colour` rule still polices it.

## Alternatives considered

- **Keep the `colour` option beside a `look` option:** rejected — two choices would both claim
  the palette, and a reader could pick a contradictory pair.
- **Have a Look state `paper` and `ink` too:** rejected for now — the gallery does not, and the
  body paper is the same for House and Daylight. A future Look that changes the body ground
  needs the owner's row, not a guessed field.
- **Raise the global `SCHEMA_VERSION` to 2:** rejected for this round — the field is additive
  and every existing style still validates; the style's own version carries the change without
  rewriting every stored plan and fixture in the same round.
- **A seventh cover for the `split` family:** rejected — the family maps onto the six approved
  covers; Split is a Look, not a new cover.

## References

- `docs/mockups/curated-edition/settings-v5.html` (`STYLES`)
- `docs/curated-edition-design.md` §14.8 (the style) and §15 (the spread grammar)
- `backend/tests/test_curated_looks.py` (the gallery rows, the resolved palette, the family)
- `harness-local/review/shots/qwen-r6/luna-review.md` (the phone cover collision)
