# ADR-0076 amendment 01: a selector is not a kind, a choice is not an outcome, and the answer is typed

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** **accepted by the owner** (2026-11-11). The code has been on the branch since before this session
  (`backend/app/services/layouts.py` resolves block settings and refuses legacy feed keys; the composer takes look/width/
  height as derived). `backend/app/composition/` is a gated doc trigger, so acceptance and code land together.
- **Date:** 2026-11-10
- **Deciders:** owner (the rules), agent (implementation)
- **Amends:** ADR-0076's `resolved` table (item 2) and its payload shape. ADR-0076's
  principle — a block's settings describe intent, and the composer owns the look, width and
  height — stands.
- **Related:** Q63, Q65, Q70, Q71, Q72, Q73, Q74, Q75; ADR-0039 (looks), ADR-0040 (widths);
  `docs/composer-extensibility.md` §9

## Context

ADR-0076 shipped one object, `resolved`, beside each block, with a `because` naming the rule.
Four defects showed the object claimed more than it was given, or said one fact twice.

1. **A selector does not pin a kind.** `feed.selects` treats a selector's `tags` as
   **alternatives** (`any(...)`) and its `groups` as conjunctions, and a kind word matches only
   when the item's kind equals it **and** the source carries the word. So
   `tags: ["video", "tech"]` admits a video *and* any article from a tech source. The resolver
   reported `tile` — `selection-pins:video` — while the composer would print a story.
2. **A choice is not an outcome.** `looks.resolve_look` puts the role rule first, so
   `style: "lead"` with `look: "tile"` prints **story**. The resolver echoed `tile` as
   `explicit`: the payload described the reader's choice as though it were the page.
3. **A permitted shape is not a protected one.** `LayoutOut.layout` was `dict[str, Any]`, so
   OpenAPI permitted any `resolved`: a lost field, a renamed field or a look outside the
   catalogue passed the contract and failed at a reader's screen.
4. **`because` answered three questions.** It carried the composer's adjustment (`role`,
   `too_narrow`), the evidence for a derived answer (`style:lead`, `selection-pins:podcast`),
   and the reason for a decline (`depends-on-items`, `nothing-to-print`). `"explicit"` was the
   fourth thing it did: spell the *absence* of an adjustment as one.

The class behind all four is the one Q63 names: a projection stating something it was never
given, or stating one fact where there are two.

## Decision

1. **A pin is claimed only when the whole selector leaves one kind.** `selection-pins` requires
   every tag to be the same kind word, and the single group, if there is one, to be that kind
   word alone. Any alias, a tag that is not a kind word, mixed tags, mixed groups, or a group
   mixing a kind word with a tag all decline to `depends-on-items`. When in doubt the answer is
   *the paper picks from the items it finds*, because a wrong pin says the settings know the
   day's material.
2. **Two facts travel, and neither stands for the other.** Each block carries `chosen` (what the
   person set, `null` where they set nothing) and `resolved` (what the composer will print):

   ```json
   "chosen":   { "look": "tile", "width": null, "height": null },
   "resolved": { "look": "story", "width": "auto", "height": "auto",
                 "decided_by": { "kind": "block", "code": "look", "params": {} },
                 "because": "role", "adjusted_from": "tile" }
   ```

   The surface states both in one sentence — *you chose Covers; a lead prints as Story* — and
   never shows the choice alone, nor hides it when it differs.
3. **`decided_by` says who decided, as a structured reason.** `{kind, code, params}`, the shape
   `AGENTS.md` makes an invariant, never prose:

   | the block | `look`, `width`, `height` | `decided_by` | `because` |
   |---|---|---|---|
   | names the look, and the composer keeps it | that look | `{block, look}` | `null` |
   | names a look the composer moves | what it prints | `{block, look}` | the composer's code, with `adjusted_from` |
   | names a role | the role's look | `{block, style, {style}}` | `null` |
   | names no role, and its selection pins one kind | that kind's look | `{block, selection-pins, {kind}}` | `null` |
   | names no role, and the day's items decide | `null` each | `{paper, depends-on-items}` | `null` |
   | cannot print at all (`max` of zero) | `null` each | `{paper, nothing-to-print}` | `null` |

   `because` and `adjusted_from` keep one job: the composer moved the reader's choice, and from
   what. There is no `declined_because` — a decline is a `decided_by` whose `kind` is `paper`.
4. **`resolved.look` is `null` exactly when `decided_by.kind` is `paper`.** A `model_validator`
   enforces it, so a decline that still names a look, or a look with nothing to have decided
   it, is a validation error rather than a fact on a reader's screen.
5. **The answers are typed where they cross the wire, and the schema references them.**
   `app/schemas/layouts.py` declares `ResolvedBlock`, `ChosenBlock`, the reason union, and the
   block/section/layout wrappers, and `LayoutOut.layout` **is** `LayoutAnswers`. So
   `openapi.json` emits `$ref: LayoutAnswers` with `ResolvedBlock` in `$defs` and
   `ResolvedBlock.required` naming what must be there; the generated client expresses the
   answers and `frontend/src/lib/paper/layout.ts` takes that type instead of declaring its own.
   A test asserts on `LayoutOut.model_json_schema()`, because a runtime-only validator passes
   every JSON test and fails that one.
6. **The models never narrow the paper.** Authored levels are `extra="allow"` (a block's own
   keys, a section's `span`/`style`, a layout's `schema`/`type`/`overflow`), and both routes
   answer with `response_model_exclude_unset=True`, so a section that declares no `blocks` does
   not come back with `"blocks": null`. The condition for shipping this at all: a real legacy
   layout — a stored paper carrying the retired `feed.types`, or the shipped preset — comes
   back through the response **key-for-key identical**, because a response that omits or adds a
   key is how the next save rewrites a setting. `validate_layout` stays the authority on
   authored legality; a response model must never refuse a paper the backend already stored.
7. **The response is built before the commit.** `PUT /layout` stores the paper, then
   constructs `LayoutOut` — construction is validation — and commits last. A projection the
   contract cannot state now raises before the write lands, and the session rolls back, instead
   of telling the editor the save failed while the save is real.

## Consequences

### Positive

- The payload and the page agree on every block the projection can decide, and where it cannot
  they both say so in a shape the whole repo already reads.
- `decided_by` is one fact in one place: the evidence that decided a look lives in `code` and
  `params`, not in a second spelling (`style:lead`, `selection-pins:podcast`) that a surface has
  to parse.
- `chosen` cannot be frozen into a stored paper: `validate_layout` refuses both answers, so a
  save still writes what a person chose and nothing else, and a round trip is byte-identical.
- A renamed or vanished answer is a red test at the server, a schema diff in CI, and a type
  error in the client — not a surface that renders `undefined`.
- A failed projection cannot follow a successful save.

### Negative

- The `resolved` shape changed twice in one amendment, so every client that asserts the exact
  shape needs the change, and the reason union makes `openapi.json` larger.
- The look, width and size names are restated as `Literal`s in the schema. That is deliberate (an
  added look becomes a red test and a schema change rather than a silent widening), and one test
  pins the two lists together.
- `because` stays a plain `str` rather than a `Literal`, because the vocabulary belongs to
  `composition.looks` and a Literal here would be a second copy of one rule; one test pins it.
- `LayoutIn.layout` stays free-form: the request is authored data, and `validate_layout` reports
  its faults as `{field, code}` that the surface already knows how to show.
