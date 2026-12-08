# ADR-0078: a look is chosen by what the item carries

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** **accepted by the owner** (2026-11-11), after a review that corrected four cases. Acceptance is not
  implementation: the derivation, the per-item rule and the picture policy are proved by tests, while §4's truthful
  refusal (`requested` / `adjusted_from` / the refused candidate, and a block's `subject`) is **TASK-DK0266** and is not
  built yet; `LOOKS["tile"].needs` gains `title` in the same task. No rendered page has been judged, and suitability
  (`TASK-DK0250`) remains the only thing that stops promotional copy being printed as editorial.
- **Date:** 2026-11-11.
- **Deciders:** the owner (acceptance; the Spotify case and the "homes for plugins and recipes" question in
  `harness-local/answers.md` Q97 §2), four review rounds (the reproductions below).
- **Related:** ADR-0076 (block settings describe intent: what a *person* writes), ADR-0071 (the stance and the page
  grammar), ADR-0075 amendment 03 (a name decides a divider; a shape must repeat), ADR-0053 (a pointer is a page-contract
  unit), ADR-0073 (the printed page is the witness).
- **Tasks:** TASK-DK0234 (this rule), TASK-DK0249 (a brief can print a summary), TASK-DK0250 (suitability: what an item
  is *for*, not only what it can carry), TASK-DK0252 (a media entry always prints), TASK-DK0262 (clip what you charge),
  TASK-DK0263 (a pointer is its own unit).
- **Code:** `backend/app/composition/looks.py`, `capability.py`, `arrange.py`, `walk.py`, `walk_state.py`,
  `backend/app/services/layout_resolved.py`.

## Context

A look is how a block's items are presented: `story`, `brief`, `line`, `row`, `tile`, `agenda`, `contents`. The engine
had three ways to decide which one a block gets — a per-kind default, a per-kind "allowed" table, and a narrowing chain by
span and role — and **the table was called by nobody**:

```
looks.py  def allowed_looks(...)     # defined
looks.py  "allowed_looks",           # exported
          # and no caller
```

The consequences were real, not theoretical. A streaming `track` could be set to print as a `story` and the composer
would print a headline with air beneath it. A `web_recipe` that extracts only `title` and `url` was equally eligible. And
the first fix — making eligibility the **intersection** across a block's items — was worse in a different direction: one
bodyless item in a briefs block demoted every item in it to a headline line, so a real edition lost its body text. Four
review rounds found each of these, in this order: the uncalled table, the story-eligible track, the demoted block, and a
blank string counted as a body.

The root cause is not carelessness. The engine enumerated rules (`DEFAULT_LOOKS`, `ALLOWED_LOOKS`, `STYLE_LOOKS`) faster
than it consulted them, and nothing compared a rule's existence to its use.

## Decision

**Eligibility is derived from what the item carries, and a refusal names what is missing.**

1. **A look declares what it needs.** `story` and `brief` need a title and a body; `tile` needs art and a title; `agenda`
   needs a when; `line` needs a title. Declared beside the look, in one place.
2. **An item declares what it has.** `fields_of(item)` reads the payload and the blocks: `title`, `body` (non-empty text
   beyond the headline, or a paragraph/quote/heading block with text), `art`, `when`, `byline`, `summary`. A blank string
   is not a body. **`art` is the item's art facet**, which is what a look draws from: a picture *block* with no facet is
   prose-free but not yet art, and a `tile` refusal naming `art` is therefore truthful about what the look can draw. The
   path from a body picture to a drawable plate is `TASK-DK0268`, deliberately not assumed here.
3. **Eligible means `needs ⊆ fields`, checked on the candidate the role adjustment produced.** A role may change the
   candidate (a lead is a story); capability then refuses *that* candidate, and the record names both (§4). The order
   matters: checking the requested look first would produce a refusal about a look the page never tried.
4. **A refusal describes the candidate it refused**, and it distinguishes three facts: what the person asked for
   (`requested`), what a role adjustment produced (`adjusted_from`, `because: "role"`), and **the candidate the check
   refused**, with that candidate's own `missing` and `has`:
   `{kind: "device", code: "look.unmet", params: {requested, look, adjusted_from, missing, has}}`. When the deciding
   subject is a **block** rather than an item, the reason says so and names the item that caused it
   (`subject: {kind: "block", block, item}`), so a placement never claims a lack that belongs to its neighbour. The next
   eligible look is tried; the reader is never told "the paper decided". `look.unmet` is a registered code, exercised by
   tests.
5. **A stacked look resolves per item; a grid or grouped look resolves per block.** `story`, `brief`, `line` and `row`
   draw each item on its own rows, so a weak item narrows in place and its neighbours keep their look. `tile` and `agenda`
   draw one unit, so the block takes the **intersection** — one art-less item still refuses a grid rather than printing a
   plate beside three covers.
6. **`ALLOWED_LOOKS` and `allowed_looks` are deleted.** The derivation and the table named a different set for every kind,
   and the table was never consulted: a `release` carries no art yet the table allowed a `row`, and every kind carries a
   `when`, so `agenda` is derivable where the table refused it.
7. **A plugin, and a recipe, declare only the fields they fill — and "declare" means they fill a payload.** There is no
   separate declaration constraining runtime: `fields_of` reads the constructed item, so a recipe whose body arrives
   empty is refused like any other bodyless item. A manifest key that promised fields without filling them would be a
   second author for the same fact, and is deliberately not introduced.

## Consequences

### Positive

- **A track, a video and a title-only recipe item with no body can no longer print as an authored story**, and the reason
  names the missing field. (A video *with* a body still resolves to `story` — correctly, since capability is
  kind-independent. What stops promotional copy becoming editorial is **suitability**, not capability: `TASK-DK0250`.)
- **One author for eligibility.** The table that disagreed with the derivation, and the per-kind maintenance it implied,
  are gone; a new kind with new fields needs no code change.
- The refusal is **evidence a reviewer can read**: `missing: ["body"], has: ["title", "art"]` is a claim that can be
  checked against the item, and it is frozen on the placement rather than recomputed later.

### Negative

- **The guardrail changed what the paper prints.** A summary-only item — the commonest RSS shape — now prints as a `line`
  (headline and pointer) instead of a `brief`, because `measure.py` clips the body and a brief would print air.
  `TASK-DK0249` restores the brief by teaching `brief` to accept a summary **and** the renderer to print it; a `needs`
  edit alone would be a declared-versus-actual defect.
- An article with art and no body narrows toward `line`, not `tile`, so a photograph can print as a headline. Folded into
  `TASK-DK0235` (a media-only day), where the narrowing direction for art-only items is decided.
- A correct guardrail is invisible when it works: nothing on a page says "this item was not eligible for a story". That
  belongs to the critic, not the page.

### Neutral

- `allowed_looks` returning a *set per kind* may still be wanted by a surface that says "what can this type ever use".
  If so it returns as a **function over the capability table**, never as a second look table.

## Alternatives considered

- **Keep the table and enforce it.** Rejected: every new kind would need a hand-maintained row, and a rule that must be
  kept in step with another is the defect class this ADR removes.
- **Let a plugin declare a preferred look.** Rejected: a plugin does not know the stance, the page or the space. It knows
  what its items carry, which is exactly the input the derivation needs.
- **Refuse by kind** (`track` may never be a `story`). Rejected: kinds overlap and lie — an `article@1` from a recipe is a
  kind, not a promise of prose, and the payload is the truth about the payload.
- **Intersection for every look.** Rejected by the edition it produced: one bodyless item demoted a block of stories to
  lines. It is right only where the look draws one unit.

## Revisions after review

A reviewer reproduced four cases against this draft. Two produced **implementation** tasks rather than text changes —
a refusal that named the wrong look and the wrong missing fields, and a block-level refusal presented as each item's
facts (`TASK-DK0266`). Three sentences here were narrowed because the code does not establish them: the positive claim
about videos (a video with a body *is* eligible), the "checked before narrowing by role" ordering (the role adjustment
comes first, and the refusal names the candidate it produced), and the recipe declaration (a recipe declares by filling a
payload; there is no runtime declaration). One requirement goes the other way: `tile` needs a title as well as art, so
`LOOKS["tile"]` is corrected to match this document.

## What this does not prove

That a picture **prints**. The profile and the placement state `art` and an aspect; the drawing path is M4, so the claim
here is *"the composer chose a look the item can carry"*, not *"the reader saw a picture"*. Likewise, capability says
nothing about whether an item **should** be an authored read — a long video description is eligible for `story` and is
still an advertisement. That judgement is suitability (`TASK-DK0250`), and it is a second field, not a second look table.
