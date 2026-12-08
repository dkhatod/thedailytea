# ADR-0094 amendment 06: a poster's credits are stated, and the keyless source states none

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: **draft** from the PICTURE SOURCING lane, sources set S1. Gated: `backend/app/curated/`
  and `backend/app/plugins/` are gated doc triggers; `docs/` is gated. A human merges it with the code.
- **Date:** 2026-12-01
- **Deciders:** agent (the measures and their falsifiers); owner for the poster rung (B1), which prints
  the credit.
- **Amends:** ADR-0094 (a picture states what its pixels are), additively. Amendments 01–05 stand.
- **Related:** `docs/picture-facts.md` §7; `docs/plugins.md` §3.4 and §2 (the YouTube source); ADR-0110
  (a source declares its behaviour), ADR-0097 (a plugin declares its shape facts).

## Context

A cinema one-sheet states the studio and the native title, and it states nothing it does not know. The
paper's Watching pages print neither: a STUDIO label with no value, and a spine with no native title.
Neither was missing because the page forgot them — the record never held them.

Measured on the three real nightly days (29 November, 30 November and 1 December 2026, the pinned nights
in `corpus/nightly/`), through `app.curated.facts.build_facts`:

| fact | pinned days | after S1's re-harvest |
|---|---|---|
| `ItemFacts.native_title`, 12 Watching items | **0** | **6** (the six aired episodes) |
| `Entry.titles.native`, 18 stated rows | **0** | **18** |
| `ItemFacts.studio`, 12 Watching items | 0 (the field did not exist) | **6** |
| `Entry.studio`, 18 stated rows | 0 (the field existed; rows stated it for boxes only) | **18** |

Two causes, and they are different:

1. **The query asked half the fact.** The airing query asked the title without its `native` form, and the
   studio as an unfiltered `studios { nodes }` — every production-committee member, in an order AniList
   does not document. Taking the first animation studio out of that list is a guess that happens to be
   right on today's data: for the four shows these days hold, the unfiltered list's first animation
   studio **is** the main one in all four cases. A guess that is right is still a guess.
2. **The facts had no word for it.** `ItemFacts` carried `native_title` (amendment 05) but no studio, and
   the adapter wrote no row credits, so an aired episode's band stated neither the title nor the maker even
   when the payload held both.

## Decision

1. **The studio is the source's own statement.** The airing query asks `studios(isMain: true)`, one
   selection, the same one the trending query already used. `payload.studio` is the first node the source
   flags `isAnimationStudio`; a producer is not a maker and states no studio; a co-production states the
   first main studio the source lists. Absent states nothing — never a stand-in.
2. **`ItemFacts.studio`** carries it, additively (`min_length=1`, default `None`), beside
   `ItemFacts.native_title`. No `SCHEMA_VERSION` bump (amendment 01's rule). It is **not** the creator:
   `ItemFacts.creator` stays the most specific name the record holds, so no page prints a studio where a
   byline belongs.
3. **A stated row states the credits it prints.** `payload.next[]` and an aired episode's own band row
   carry `titles` and `studio`. `Entry.titles` already had a reader; it had no writer. This is the rule
   that makes the fact visible: `flow/form_primitives._meta(studio=True)` and `_native(rows)` read rows,
   so a row that states nothing makes the page print nothing while the facts hold both.
4. **A keyless source states no category, and says so.** YouTube's public feed states no category (20
   elements, measured on a live channel feed); the Data API refuses a keyless read (`403 forbidden`); the
   watch page does state `playerMicroformatRenderer.category`, at about 1.5 MB a video — some 304 MB for
   one real night's 203 videos. So the category is a **key-only** fact: it is stated when the reader has
   configured `api_key` (already wired through `videoCategories`), and a keyless source states none. The
   grouping key that costs nothing is the **channel**, which every video states (203 of 203) and the facts
   carry as the item's creator. A page groups by the category when the source states it and by the channel
   otherwise; it never invents a category.

## Why not the alternatives

- **Take the first animation studio from the unfiltered list.** It is right on all four shows measured
  today, which is exactly why it is dangerous: nothing in the payload would say whether the answer came
  from a statement or from list order. `(isMain: true)` makes the answer the statement for one word.
- **Add a second `mainStudios` alias and keep the full list.** Two studio selections per media, so the
  payload holds two lists of the same concept that no rule tells apart. The payload key's meaning would
  silently split. One filtered selection states the same fact in fewer bytes.
- **`ItemFacts.studios: tuple[str, ...]` for co-productions.** The paper's credits are printed from rows,
  and a row states one name (`Entry.studio`); a second vocabulary for the same word would be two
  treatments on one page. A co-production's other main studios stay in `payload.studios` for a consumer
  that prints them all, and adding `ItemFacts.studios` later is additive.
- **Add `format`, `season`/`seasonYear` or `coverImage.color` now.** All three are free in the query and
  already in the payload; none has a page consumer or a rule that reads it. The poster's colour lineage is
  measured from the pixels the plate prints, and a second colour vocabulary is a guess about which one the
  page means. They stay listed in the set's exit, unclaimed.
- **Read the watch page for YouTube categories.** 1.5 MB a video on 203 videos is not a fact the source
  offers; it is a scrape that costs 304 MB a night and a block risk, for a taxonomy ("People & Blogs")
  coarser than the channel the feed already states.

## Consequences

- The Watching page can print a studio and a native title, and prints neither when the source states
  neither. The static labels (`watch.credit.studios`, the native measure) already exist and need no
  change: what was missing was the fact, not the type.
- A stored episode gains one version on its next fetch (the payload gains `titles`, `studio`, and the row
  keys). The pinned nights were re-read for this reason; the new day files are
  `corpus/nightly/day-2026-11-{29,30}-watching-s1.json` and `day-2026-12-01-watching-s1.json`, and the
  pinned captures are untouched.
- A keyless YouTube source states no category for as long as YouTube's feed states none. A page that
  needs a finer grouping than six channels must ask the reader for a key, and the paper says so.
- Adding a fact that a page prints is a reader-visible change: this amendment ships with the code, and a
  human merges the two together.
