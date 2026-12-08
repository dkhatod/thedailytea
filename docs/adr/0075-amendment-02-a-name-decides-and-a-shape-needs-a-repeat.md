# ADR-0075 amendment 02: a picture prints once, and a divider is evidence

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** **superseded, historical.** [Amendment 03](0075-amendment-03-image-repeats.md) is the
  accepted policy; this file records the proposal before it and is not the rule to implement. It
  had proposed to supersede [ADR-0075](0075-a-repeat-prints-unless-it-proves-itself-a-divider.md)
  and [amendment 01](0075-amendment-01-a-divider-is-deleted-wherever-it-appears.md).
- **Date:** 2026-11-11
- **Deciders:** owner (policy), agent (implementation)
- **Related:** ADR-0074 item 6 (superseded in part), `docs/studies/slice-state.md` §4.1,
  [amendment 03](0075-amendment-03-image-repeats.md) — the accepted policy, which differs from this
  proposal in one place: it drops the shape signal that item 1 below keeps.
- **Artifacts:** the fixed-point round in `harness-local/slice/fixed-build.py` on `long-read`,
  `image-heavy`, `sparse` and `synthetic`, A4; revision `ffb8ec4` + this change.

## Context

The repository carried three answers to one question. ADR-0075 said a later occurrence of a picture
**prints** unless that occurrence proves itself a divider. Amendment 01 said a divider is deleted
wherever it appears, and deleted six wide screenshots with it. Q24 and Q25 then argued about shape
gates. Meanwhile the engine could print the same photograph twice in one article and call that
honest, because "identity is not evidence of intent"; and a reader could count the repeat in a build
report rather than in the paper.

Two facts settle it:

- A picture the reader has already met, twice in three pages, is a printing mistake whoever meant
  it. The publisher's intent does not change what the page shows.
- Because identity now **suppresses**, an identity that is not unique deletes a *different*
  picture. `asset_identity` lower-cased the path and dropped the query, so `Art.png` and `art.png`
  were one picture, and so were `?id=1` and `?id=2`.

"Suppression" and "this is a divider" are also two different facts. The publisher who drops an image
into a long piece is using a rule; the engine that meets a photograph twice is finding a duplicate.
One reason code for both says something untrue about one of them.

## Decision

1. **A known divider is removed wherever it appears**, first occurrence included. The evidence is the
   source's own words — the block's `alt`, its `role`, or the asset's identity path naming a
   linebreak, divider, separator, rule or ornament — or the block's shape **on a repeat**: rendered
   ratio ≥ 3.5:1 and rendered height ≤ 180px, when the same identity already printed. The record is
   `separator.divider` with `identity`, `block`, `height_px`, `ratio` and `evidence`
   (`alt`, `role`, `name` or `shape-repeat`).
2. **A picture prints at most once per article.** Every later occurrence of an identity that already
   printed is suppressed.
3. **A suppressed later occurrence is `picture.repeat`**, with `identity`, `block` and
   `first_printed_at_block`. It is never recorded as a divider: the record says the reader already
   has this picture, not that the publisher used a rule.
4. **Across articles nothing is suppressed.** Two stories may both print one photograph; that is
   curation for the edition, not this rule.
5. **Identity normalises only what preserves the asset.** The host is lower-cased, because DNS is.
   The path keeps its case. A resize token in the path, and a resize parameter in the query
   (`w`, `h`, `q`, `fit`, `crop`, `auto`, `fm`, `dpr`), are dropped because they ask for another size
   of one asset; every other query parameter is identity-bearing. A provider wrapper that carries
   the asset it serves collapses to that asset.
6. **An uncertain sameness prints.** When the URL states no host, or decoding its path would merge
   two segments, the occurrence is not suppressed and the engine records
   `picture.identity-uncertain` with `why`. The count is visible instead of a picture being deleted
   on a guess.
7. **Accounting.** A divider is on neither side of `printed + excluded = source`. A suppressed
   repeat is a source block the reader did not get: it is counted on the excluded side, so nothing
   leaves the ledger. The occurrence that printed is recorded once, under its own block.

## Consequences

### Positive

- The paper no longer prints one photograph twice inside one article, whatever the publisher meant.
- A suppressed repeat is named with the block that printed first, so a reader can check the claim.
- Two pictures that differ only by path case or by an identity-bearing parameter stay two pictures.

### Negative

- A picture a writer deliberately repeated for effect — a before-and-after pair — now prints once.
  Where the edition wants both, that is a curation decision above this rule.
- The shape signal only fires on a repeat, so it is nearly inert in this corpus: no `shape-repeat`
  occurs in the measured round, and that path is proved by tests.

### Neutral

- The fixed-point round moves no page: `long-read` A4 10, `image-heavy` 16, `sparse` 1,
  `synthetic` 5 before and after, with the same six dividers removed and no repeat suppressed. The
  contract and plan differ only in the recorded identity text, which now keeps its case
  (`Plaid-Mock-21-.png`) and keeps an inline `data:` payload whole.
- The build report must treat `picture.identity-uncertain` as a recorded observation, as it treats a
  kept repeat today; until its register is updated the code is not listed and would refuse.

## Falsification

This proposal is history: it was written to the tests below, and amendment 03 replaced the
shape half, so `shape-repeat` is no longer emitted and the tests now assert a repeat there.

`backend/tests/test_composition_dividers.py`: a named divider is deleted once and five times with
`evidence: name`; a shape repeat is `shape-repeat`; a repeat with no divider evidence is
`picture.repeat` with `first_printed_at_block` and is not drawn; the paragraph after it becomes the
neighbour of the one before; a repeat whose first copy was a divider is a first print; the
accounting balances with a divider (neither side) and with a repeat (excluded side).
`backend/tests/test_composition_identity.py`: the collision pairs — path case, `?id=1` against
`?id=2`, `?w=800` against `?w=1200`, the `%23` path, a `substackcdn` wrapper and the asset it
carries, an inline `data:` payload — and the two uncertainties, `no-host` and `encoded-separator`,
which print and are recorded. `test_composition_sponsor_repeat.py`: a sponsor repeat is not a
divider, and a non-sponsor repeat is `picture.repeat`. `test_composition_intent.py` and
`test_composition_gate_integrity.py`: one print per article, the ledger still catches a swap.
`test_composition_ledger_boundaries.py`: the identity pairs and the occurrence-identity swap.

## What this does not prove

- the look of any page (no capture was taken for this change);
- that `picture.repeat` or `shape-repeat` fires on real material: no snapshot in this corpus repeats
  an asset inside one article, so both are proved by tests only;
- the measured round reuses one fixed measurement input. `image-shapes.json` is keyed by identity, so
  a stored input written under the old rule no longer matches the material and a picture loses its
  shape for a pass; the round re-keyed it, and that staleness is not proved fixed.
