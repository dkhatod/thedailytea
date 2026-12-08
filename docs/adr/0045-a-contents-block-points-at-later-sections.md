# 0045 — A contents block points at what the paper prints later

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed
- **Date:** 2026-11-02
- **Task:** TASK-DK0114
- **Touches:** `docs/extension-seams.md` §3 (look names are a closed set),
  `backend/app/composition/looks.py`, `backend/app/services/layouts.py`
- **Supersedes:** nothing. Builds on ADR-0039 (looks) and ADR-0019 (a story
  finishes).

## Context

A reader can build a front-page block that lists stories, but every entry is an
item the block *takes*. The paper therefore cannot say "the rest of today's
stories are inside, on B1 and C1" without also printing those stories there.

The owner asked for exactly that on 2026-11-02: *"we should also be able to have
previews like showcasing what's news on the frontpage and have the articles
elsewhere, grabbing user's attention and letting them know where the other
highlights are."* And on the filter: *"Should be seeded, or maybe we could have
it as a block to choose and also filter on specific tags or sections."*

The page contract already names the unit: a **pointer** prints a headline and
nothing else (`docs/page-contract.md` §3.5), and a brief on the front page
already prints one. The pointer exists as a *role*. What does not exist is a
block whose entries are pointers to **other** items.

## Decision

### 1. It is a look, and its name is `contents`

`look: "contents"` joins the closed look set. The look is the drawing; the new
keys name where the entries come from. One new name, one measurer, one row role.

A look rather than a `style` role, because `style` answers *what a block is
beside its neighbours* (lead, story, brief, rail, panel) and a contents block is
beside nothing: it is a list. The block prints a headline list, which is what
`line` already draws.

### 2. Two keys, both closed and both validated

| Key | Meaning | Rule |
|---|---|---|
| `from` | The sections whose stories the pointers name, in the order they are tried | At least one; every key must be a section of this layout that prints at or after the block's own section |
| `tags` | Keep only stories carrying one of these tags | Optional; case-folded exact names |

`max` is the pointer count, as it is for every block. Both keys are refused on
any other look: a `tags` filter on a `story` block would be a second, silent
selection rule beside `selection`, and two rules for one outcome is the drift
this repository keeps paying for.

**Earlier sections are refused** (owner's call). A pointer names a page the
reader has not turned to yet. Pointing back at a page already past is not a
contents line, it is a mistake.

### 3. The entries are the stories that print, not a second selection

A contents entry is a pointer to an item the named section prints **in full**.
It is not a new selection: no window, no ranker, no cap of its own. The named
sections have already decided, and the composer reads their answer.

Consequence: a contents block never claims an item and never marks one seen. If
a story is cut for space, its pointer has no page to name, so the pointer is not
printed. A pointer that names nothing is a lie, and the spare rows stay empty
(ADR-0019 already accepts a page that ends short).

### 4. The page letter is resolved after the layout, like a jump pointer

`plan.py` already hangs jump pointers after the solve, because only the solved
paper knows where a part continues. A contents pointer resolves in the same
pass: `display.pointer` holds the page where the item prints in full. The
renderer draws the stored letter and never recomputes it.

### 5. Rows are the `line` rows, and the letter is free

An entry reserves what a listings line reserves: the title, clipped to the
pointer's two lines (`POINTER_MAX_LINES`), plus the entry gap. The page letter
is drawn at the end of that line, inside the rows already charged. A block
therefore cannot grow when a page letter appears, and a reader cannot see a gap
where the letter was meant to fit.

## Rejected

- **A new page-contract unit `pointer`.** A contents entry charges a headline
  plus the listing's entry gap, so its row count can exceed the two lines the
  pointer bound counts. The composer keeps `POINTER_MAX_LINES` in the measurer,
  where the rows come from, and reports the row as a `line` to the page check.
  A second unit would duplicate the bound and let the two drift.
- **Splitting selection from claiming into two passes.** That is what would let a
  pointer take its title from a section selected later, inside the same loop. It
  resequences `ComposeService.plan`: the claim, teaser, duplicate and pending
  bookkeeping all live in the per-section loop, and a preview and a printed
  paper must agree. Instead the loop stays as it is and one fill pass runs after
  it, over the selections it produced. Revisit only if a pointer must name a
  section that prints *before* the block.
- **Pointing at an item version directly** (`from: {versions: [...]}`). Per-item
  picks are a third key, a picker UI, and a new reason to keep an item that its
  own section already cut.
- **A pointer that prints a summary or a byline.** The page contract's pointer
  is one headline. A teaser with body text is a `brief` and already exists.

## Consequences

- A reader can build "What's inside" from any section that prints later. The
  block names real pages, so a story that moves to C2 moves its pointer too.
- A paper whose stories are all on the front page has no pointers, and the
  block prints nothing. The settings surface must say so before the reader
  saves, or they will read an empty band as a bug.
- `looks.py`, the frontend look registry and the parity test move together; the
  parity test fails if they drift.
- The look earns its own `ROLE_TYPE_PX` key (13 px, the listings step), because
  the page contract forbids a look borrowing another role's size.
- One new reason-free path: a pointer whose target was cut is dropped without a
  cut row, because the item's own section already wrote its reason.
