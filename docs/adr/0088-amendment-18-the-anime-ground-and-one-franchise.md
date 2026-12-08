# ADR-0088 amendment 18: the art ground and one franchise identity

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: Draft (owner approved Q1=A, Q2=A, Q3=A; a human merges this with the code)
- **Date:** 2026-11-28
- **Deciders:** the owner; manager ruling 2026-11-28
- **Related:** amendment 15 (one art authority), amendment 17 (pictures state their
  scale), ADR-0094 (true pixels), ADR-0090 (byte proxy), art method §§10–13

**Merge order.** Amendment 16 is reserved by ONE-JUDGE, 17 is PictureGuard's draft.
At the build base `5c081db5` the highest ADR-0088 amendment is 17, so this is 18.

## Context

FormRoute draws a routed department as equal thumbnail bands on cream paper. The frozen
AniList round 7 makes the banner the ground, pops a native-size poster over it, cuts one
monumental numeral from the hero's own pixels, and prints each franchise once. The engine
could not state those facts: the plan had no ground picture, no typed plane source/fit,
no numeral-fill treatment and no franchise identity. `editor.dedup.catalog_key` merged
catalogue records by `series_id + episode + of`, so two language titles of one show
(`anilist:218532`, `anilist:195516`) printed twice.

The plugin at `5c081db5` did not request or store relations. The integration truth is
`lane/merge-batch` (`2eb45a0b`), which already resolved the anilist-fields + events
conflict; its AniList file and focused tests are taken from that commit. It states a
`PARENT` edge from `218532` to `195516` beside the episode. No title text is used.

## Decision

1. **Franchise identity is a fact.** `facts/franchise.py::canonical_id(series_id,
   relations)` returns the stated `PARENT` media id under the same source prefix, else the
   row's own id. `ItemFacts` carries the plugin's typed `EntryRelation` rows. The editor
   groups entries into `RouteSelection.franchise_bands` and states the count in
   `route.rung`; flow prints one band per franchise with the newest episode and nested
   side-story episodes in small meta. The second real caller is `editor.dedup.catalog_key`,
   so the same identity merges repeat catalogue records as well as printed bands.
2. **The art ground is typed style data.** `PlaneRule` gains `source`, `fit`, `treatment`
   and `floor_px`; `FormTokenValues` states the same values; `FillRule` and `FormMarks`
   gain `treatment`. The editor copies style values into `FormDirection`; flow writes one
   `picture` primitive with `role="ground"` before the words and states `PictureScale` by
   the plan's fit mode. `Primitive.type` stays closed.
3. **Two treatments join amendment 17's set.** `scrim` is a gradient drawn on the ground
   under type; `numeral_fill` is one `background-image` clipped to the crossing glyphs.
   Each has one renderer entry and a named second caller (News r2 `feature-a-a4`
   landscape band; Programme/ReadArt monumental numerals). Blur, duotone and halftone
   remain named gaps. `allowed_limit`'s arithmetic is unchanged; style data adds the ids.
4. **Geometry follows the material.** The first sheet has one sky lead and at most three
   follower bands; a crowded day takes gallery-wall sheets. Phone titles use the frame
   width, never a thumbnail column. One crossing and one monumental per page are still
   enforced by amendment 15's guards.
5. **Schema.** The added fact and plan fields raise curated `schema_version` `7 → 8`.
   Stored editions and item versions stay immutable; new fields are written with new plans.

## Consequences

- A reader, dev renderer and critic read one canonical franchise id and one ground scale
  fact; no title matching, no second art authority and no renderer-side identity rule.
- The real PARENT edge is proved on the saved 28 Nov capture; the repo has one such pair,
  so this is a correctness case, not a frequency estimate.
- The reader gains two CSS treatments and two optional plan marks; no new dependency,
  setting or reader choice.

## References

- `harness-local/agent-workflow/evidence/anime-look/DESIGN.md` and `SELF-REVIEW.md`
- `harness-local/agent-workflow/evidence/composition-audit/JUDGES.md`, cases 1–3
- `harness-local/agent-workflow/evidence/anilist-art/frame-manifest-round6.json`
  (`relations`: `218532 → PARENT 195516`)
- `plugins/anilist/anilist/__init__.py` from `lane/merge-batch` (`2eb45a0b`)
