# ADR-0076 amendment 01: a selector is not a kind, a choice is not an outcome, and the answer is typed

- **Status:** **proposed** — drafted by an agent from the owner's Q70–Q72
  (`harness-local/answers.md`); a human merges it with the code.
- **Date:** 2026-11-10
- **Deciders:** owner (the three rules), agent (implementation)
- **Amends:** ADR-0076's `resolved` table (item 2) and its payload shape. ADR-0076's
  principle — a block's settings describe intent, and the composer owns the look, width and
  height — stands.
- **Related:** Q63, Q65, Q70, Q71, Q72; ADR-0039 (looks), ADR-0040 (widths);
  `docs/composer-extensibility.md` §9

## Context

ADR-0076 shipped one object, `resolved`, beside each block, with a `because` naming the rule.
Three defects showed the object claimed more than it was given.

1. **A selector does not pin a kind.** `feed.selects` treats a selector's `tags` as
   **alternatives** (`any(...)`) and its `groups` as conjunctions, and a kind word matches only
   when the item's kind equals it **and** the source carries the word. So
   `tags: ["video", "tech"]` admits a video *and* any article from a tech source. The resolver
   reported `tile` — `selection-pins:video` — while the composer would print a story.
2. **A choice is not an outcome.** `looks.resolve_look` puts the role rule first, so
   `style: "lead"` with `look: "tile"` prints **story**. The resolver echoed `tile` as
   `explicit`: the payload described the reader's choice as though it were the page.
3. **A permitted shape is not a protected one.** `LayoutOut.layout` is `dict[str, Any]`, so
   OpenAPI permitted any `resolved`: a lost field, a renamed field or a look outside the
   catalogue passed the contract and failed at a reader's screen.

The class behind all three is the one Q63 names: a projection stating something it was never
given, or stating one fact where there are two.

## Decision

1. **A pin is claimed only when the whole selector leaves one kind.** `selection-pins:<kind>`
   requires every tag to be the same kind word, and the single group, if there is one, to be
   that kind word alone. Any alias, a tag that is not a kind word, mixed tags, mixed groups, or a
   group mixing a kind word with a tag all decline to `depends-on-items`. When in doubt the
   answer is *the paper picks from the items it finds*, because a wrong pin says the settings
   know the day's material.
2. **Two facts travel, and neither stands for the other.** Each block carries `chosen` (what the
   person set, `null` where they set nothing) and `resolved` (what the composer will print):

   ```json
   "chosen":   { "look": "tile", "width": null, "height": null },
   "resolved": { "look": "story", "width": "auto", "height": "auto",
                 "because": "role", "adjusted_from": "tile" }
   ```

   The surface states both in one sentence — *you chose Covers; a lead prints as Story* — and
   never shows the choice alone, nor hides it when it differs.
3. **A moved choice carries the composer's own words.** `because` is the code the composer
   already uses (`role`, `too_narrow`) and `adjusted_from` names the look the reader asked for.
   A payload code invented for this case would be a second name for one fact, one layer up; the
   surface does the phrasing.
4. **The answers are typed where they cross the wire.** `app/schemas/layouts.py` declares
   `ResolvedBlock`, `ChosenBlock` and the block/section/layout wrappers, and `LayoutOut`
   validates the response through them, so a missing or renamed field fails by name
   (`sections.0.blocks.0.resolved`) on the server. `because` stays a plain string on purpose: the
   vocabulary belongs to `composition.looks`, and a Literal in two places is a second copy of one
   rule. `layout` itself stays free-form — the stored paper is authored data with its own
   validator, and re-typing it is a migration.

## Consequences

### Positive

- The payload and the page agree on every block the projection can decide, and where it cannot
  they both say so in words the reader can read.
- `chosen` cannot be frozen into a stored paper: `validate_layout` refuses both answers, so a
  save still writes what a person chose and nothing else, and a round trip is byte-identical.
- A renamed or vanished answer is a red test at the server and a schema diff in CI, not a
  surface that renders `undefined`.

### Negative

- The `resolved` shape grew a key, so a client that asserts the exact shape needs the change
  (`frontend/src/lib/paper/layout.ts` does).
- The look, width and size names are restated as `Literal`s in the schema. That is deliberate (an
  added look becomes a red test and a schema change rather than a silent widening), and one test
  pins the two lists together.
- `LayoutOut.layout` remains free-form, so `openapi.json` still says `additionalProperties: true`
  for a layout's interior and the generated client cannot express the answers. Typing `layout` is
  the migration this amendment leaves open.
