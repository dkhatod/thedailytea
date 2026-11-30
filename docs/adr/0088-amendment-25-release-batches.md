# ADR-0088 amendment 25: aired episodes print as one release band

- **Status:** Accepted, 2026-11-30, by the project manager under the owner's written delegation ("You make the calls on the ADR's … while i'm out"); merged with its code in batch 3 (lane/integration). The owner may reopen it on return.
- **Date:** 2026-11-30
- **Deciders:** the owner through the real-days rulings (`evidence/real-days/RULING-DESIGN-BATCH.md`, `RULING-STYLE-HOME.md`); design `evidence/real-days/DESIGN-BATCH.md`.
- **Related:** ADR-0088 amendments 15, 18, 23; ADR-0097 decisions 4, 22; `THE-PAINTING.md` §Watching.

## Owner rule

> One show that has come out prints one release band: its episode range, newest numeral, and one bright drop window. A coming-up list is not that band.

## Decision

1. `contracts/facts.py` adds optional `Entry.batch: BatchRange | None`. `BatchRange` states `first`, `last`, `count`, `aired_from`, `aired_to`, `item_ids`, `sublines` and `limits`. `Entry.episode` stays the newest episode, so current renderers need no change. The fields are additive; an old facts document still validates.
2. `editor/batches.py` groups the printed aired episode items by `canonical_id`. A stated PARENT joins a shorts or sequel to its parent's band as a typed sub-line, never a second band. Only episodes inside the edition's seven-day window join; an excluded episode leaves a typed `batch.outside_window` reason on the band.
3. `styles/magazine/rules.json` states `release_batches.min_count = 6` and `release_batches.max_hours = 48` through `contracts/release_batches.py:ReleaseRules`. No Python default carries either number. A band is a `binge_drop` when its stated count and aired window pass both style values; one stated instant is a zero-hour window. A weekly sixth episode is not a drop.
4. The Coming-up box stays in More or a quiet foot strip. Its `next[]` rows do not enter the release route.
5. Route rungs count entries, and one franchise contributes one entry, so rung bands count shows, not episode rows. Style, form and block files outside `rules.json` and `words.json` are unchanged.

## Consequences

- A source that states series, episode and an air instant gets release bands without a new route. AniList is the first consumer; a series feed or podcast can follow.
- The editor is the only grouping authority. A plugin does not need to see the day's pool and cannot invent a batch.
- `Style` gains one required field; every style document must state it. There is one shipped style (`magazine`).
- No PagePlan schema change: the new facts ride on `Entry`, and the plan already carries entries and reasons.

## Owner line

When several episodes of one show have come out, the paper may print them as one band with the episode range instead of one band per episode; a coming-up list is not that band. Accept?
