# ADR-0075 amendment 02: the name decides, and a shape needs a repeat

- **Status:** proposed. The owner decided the rule (`harness-local/answers.md` Q25); this file
  records it, and a human merges it with the code. It amends
  [ADR-0075](0075-a-repeat-prints-unless-it-proves-itself-a-divider.md) as amended by
  [amendment 01](0075-amendment-01-a-divider-is-deleted-wherever-it-appears.md); it does not replace
  either.
- **Date:** 2026-11-11
- **Deciders:** owner (policy), agent (implementation)
- **Amends:** amendment 01's item 2 (the evidence) and its "a divider is deleted wherever it
  appears" for the shape half only. The named half stands as amendment 01 wrote it.
- **Related:** `docs/studies/slice-state.md` §4.1 (rewritten to this rule), ADR-0074 item 6
- **Artifacts:** `harness-local/slice/out*` (git-ignored: `contract-{a4,phone}.json`,
  `plan-{a4,phone}.json`, `dom-{1440,390}.json`), surface `a38344e4`, revision `57c4da0` + this
  change. The numbers below are bound to that round; a clone cannot reproduce them without the
  frozen material.

## Context

Amendment 01 evaluated one divider signal and deleted on it: a wide short block, rendered ratio
≥ 3.5:1 and rendered height ≤ 180px. The measured cost of that rule was six of its twelve
deletions: four wide **screenshots** (`long-read` blocks 55 and 57, `image-heavy` blocks 57 and 59, at
4.09:1–4.65:1 and 141.5–160.7px) and two wide **mocks** (`long-read` block 63, `image-heavy`
block 64, 10.99:1 at 59.8px). Every one of them is content. The window cannot tell a rule from a
wide embed, because the two are the same shape.

Two facts made the refinement cheap:

- the publishers in this corpus **name** their dividers: every real one is
  `…/2024/05/floating_linebreak_600px-1.png`, so the asset's own identity carries the word;
- a divider that is not named still repeats — a rule is a mark between two passages, and this corpus
  repeats it — so a shape that appears twice is a shape doing a rule's work.

## Decision

1. **Name evidence decides on its own.** If the block's `alt`, its `role`, or the asset's identity
   path contains `linebreak`, `divider`, `separator`, `rule` or `ornament`, that block is a divider
   and is deleted wherever it appears, first occurrence included. The record is
   `separator.divider` with `evidence` = `alt`, `role` or `name`.
2. **Shape evidence requires a repeat.** A block whose rendered ratio is ≥ 3.5:1 **and** rendered
   height ≤ 180px is deleted only when the same identity already **printed** earlier in this item.
   The record is `evidence` = `shape-repeat`, with `first_printed_at_block`. A single wide
   screenshot with no name therefore prints, and `pagination.picture-below-floor` already says why it
   is short.
3. **A repeat with no evidence at all still prints**, recorded `picture.repeat-kept`. Identity is not
   intent; absence of a caption proves nothing.
4. The record keeps `identity`, `block`, `height_px` and `ratio` whichever signal fired, and the
   height is the height the page draws (`column_w * h / w`), never the asset's source height.
   Items 1 (scope is one item), 4 (a deleted divider sits on neither side of
   `printed + excluded = source`, and its space collapses with no mark) and the deleted code
   `separator.repeat` stand as amendment 01 and ADR-0075 wrote them.

## Consequences

### Positive

- Six pictures that the shape window deleted come back, and they are content: four wide screenshots
  and two mocks. Their return is visible — `long-read` A4 goes 10 → 11 pages, `image-heavy` phone
  23 → 24.
- The signal that fires is the one a reader could check: the asset's name, or a shape that repeats.

### Negative

- The shape half is now nearly inert on its own. Six of the twelve deletions amendment 01 measured
  came from named assets, and no `shape-repeat` fires anywhere in this corpus: the path is proved by
  tests, not by the measured round. A publisher who writes `rule` into a filename for a picture gets
  a picture deleted — the word is matched in the identity path, which no caption check can repair.
- `image-heavy` phone gains a **thin closing page** (block 62–64, 161.2px, share 0.272) that the
  previous round did not have: the returned mock at block 64 no longer fits on the page before it.
  `long-read`'s thin closing page is fuller, not thinner (126.0px/0.157 → 185.8px/0.231).
- A rule that appears once **and** is not named now prints. That is the trade the owner chose.

### Neutral

- `long-read` A4 10 → 11 pages, phone 16 → 16; `image-heavy` A4 14 → 14, phone 23 → 24; `sparse` 1
  and `synthetic` 5 unchanged. No page is over its box at either shape, the accounting balances on
  all eight records, and `repeats_kept` is empty everywhere.

## Falsification

`backend/tests/test_composition_dividers.py`: a named divider that appears **once** is deleted with
`evidence: name`; the same appearing twice is deleted twice with `name` (not `shape-repeat`); the
name alone deletes with `height_px: null`; a 4.17:1 screenshot appearing once **prints** and is
noted below the floor; the same screenshot twice loses the second as `shape-repeat` with
`first_printed_at_block`; a 12:1 hairline prints once and is deleted on its repeat; two distinct wide
screenshots both print; a 3:1 graphic at 219.2px prints however often it repeats; a repeat with no
shape and no name prints as `picture.repeat-kept`; the accounting balances with a deleted name
divider and with a deleted shape repeat. `test_composition_intent.py` proves the first print of a
12:1 strip survives and the repeat is `shape-repeat`. `test_composition_slice.py` proves the
fixture's divider is deleted on its own `alt`.

## What this does not prove

- the look of any page (no capture was taken in this pass);
- that `shape-repeat` behaves on real material: no snapshot in this corpus repeats an unnamed wide
  short asset inside one item, so that path is test-only;
- the phone drawn boxes of `long-read` and `image-heavy`: the measured round alternates between two
  plans there, the same two-phase behaviour amendment 01 recorded at `c02cd45`, so their phone
  numbers are plan-level.
