# ADR-0127: A picture's facts belong to its address, and an unmeasured picture is owed work

- **Status:** accepted
- **Date:** 2026-12-02
- **Deciders:** dkhatod
- **Related:** TASK-DK0536, ADR-0090, ADR-0094, ADR-0121, ADR-0124, ADR-0125,
  `docs/picture-facts.md`, `docs/plugins.md`

## Context

A paper prints a picture only from facts stored with the item version: capacity, palette,
subject, cut-out. Three measured facts about the current pipeline say that this storage model,
not any single feature, is what leaves stories without pictures.

1. **The measurement allowance is smaller than one feed.** A source run may decode
   `MAX_QUALITY_PER_RUN = 24` pictures and spend `MAX_SUBJECTS_PER_RUN = 8` subject passes,
   because a decode is a download and a model pass is seconds. A twenty-post feed with a card
   and body pictures is more than that. Everything past the allowance is stated
   `unmeasured_reason: "skipped"`.
2. **`skipped` is final, because a version is never re-measured.** `fill_changed` and
   `measure_changed` touch only the rows a run is about to insert. On the real demo paper, 52 of
   175 items printed without a picture they had. Re-ingesting the worst source (The Ankler, 20
   entries) wrote 0 new versions and left all 15 `skipped` pictures untouched: the pool cannot
   heal them, so a picture's fate was decided by how busy its feed was on the night it arrived.
3. **A picture's address and its facts can disagree.** The cut-out plate named the thumbnail
   while the payload printed a probed larger form, so `cutouts.served_for` answered 404 and the
   page printed `NO PICTURE` on a fully measured lead. That was fixed at the leaf; it is recorded
   here because it is the same design fault: the fact was stored away from the thing it is about.

A fourth gap is not about budgets at all. The RSS/Atom parser reads pictures out of the body
HTML, and many publishers never put one there: The Guardian states `<media:content>` beside
`<media:credit>`, the BBC states `<media:thumbnail>`, podcasts state `<enclosure type="image/*">`
or `<itunes:image>`. Measured on the same paper: 32 of 175 items stored no picture at all while
the feed carried one (25 of 45 Guardian entries, 7 of 37 BBC/NPR).

## Decision

**A measurement is a fact about a public address, not about the row that happened to measure it,
and work a run did not reach is a debt, not a verdict.**

1. **Facts are stored once per address.** `services/picture_facts_store.py` keeps one JSON record
   per picture address under `DERIVED_PICTURE_DIR/picture-facts`, keyed by the address's sha256,
   stating the facts, the digest of the bytes measured, and the record's own version. Like
   `derived_pictures` and `CutoutStore` it is derived and disposable: losing it costs a
   re-measure, never a fact. A measurement writes to it whenever a decode succeeds
   (`picture_sizes._remember_facts`), and it never raises for a full disk.
2. **The payload stays what the source said; a service fills the facts in on the way to the
   page.** `services/picture_facts_resolve.with_stored_facts` fills `picture_facts` for every
   stated picture whose own row has none, and `CuratedComposeService` applies it before
   `build_facts`. The curated engine keeps its contract (`facts` imports only `contracts`), and a
   payload with its facts already stated is passed through untouched.
3. **The debt is derived, never stored.** `services/picture_owed.py` reads the pool's latest
   version per item and states which pictures owe a measurement: an address with no facts, not
   stated `missing` or `absent`, and — for a probed form — the address the page will print. A
   second table for this would need a migration, a scoping rule, a retention rule and a repair
   path, and could still disagree with the payloads, for a fact that is a pure function of public
   bytes. A manual compose pays a bounded slice (`OWED_PER_COMPOSE = 8`) before it prints.
4. **The feed's own picture elements are a stated policy.** `plugins/feedparse.py` reads, in this
   order: the body's own picture (unchanged, and it states no reason), `<media:content>` (the
   widest of several when sizes are stated), `<media:thumbnail>`, an image `<enclosure>`, then
   `<itunes:image>`. A picture that comes from the feed states
   `{"kind": "picture", "code": "picture.from_feed", "params": {"element": …}}` on the payload, so
   the colophon can say where it came from. `include_images: false` states no picture from either
   place. A picture the body states keeps the exact payload it had: the body is the article, and
   nothing about today's items changes.

## Consequences

- **`skipped` stops being a dead end.** It remains an honest statement about that run ("this run
  did not read it"), and the page no longer starves: the next compose pays the debt. A picture is
  now either measured or *owed*, and the difference is visible.
- **No migration, no new table, no new scoping rule.** The store is files; the debt is a query.
  `make verify-fast`'s import contracts are unchanged: `curated.facts` still imports only
  contracts, and the store read lives in a service.
- **A cold store costs re-measures, not correctness.** A deleted `picture-facts` directory makes
  the paper print unmeasured pictures (as before this ADR) until the debt is paid again.
- **Two writers may measure one address.** Both write the same bytes to the same key through an
  atomic rename: the last rename wins with an identical record, so no lock is needed.
- **The debt is bounded per compose, not per night.** Eight pictures a compose ends a large
  backlog over days rather than minutes. That is the one dial to raise if a paper arrives with a
  hundred unmeasured pictures; it is a constant in `picture_owed.py`, not a style row, because it
  is a cost decision about a machine, not a choice about the page.
- **Not decided here:** the number of pages a paper prints when its material is thinner than its
  desks' page budgets (the same class of defect, in the layout: measured edition 4 printed
  `page_count` 21 with pages 15–18 holding no block). That needs its own record.

## Alternatives rejected

- **Append a new version whose payload carries the facts.** It would heal the pool with no
  read-time resolution, but it makes a version mean "what a run once measured" instead of "what
  the source stated", doubles the history of every backfilled item, and leaves the same fact
  stored once per item that cites it.
- **Raise the per-run allowance.** It spends minutes per source on a cold cache and does not
  change the shape: any allowance is smaller than some feed, and a `skipped` row stays final.
- **A `picture_measurements` table.** See decision 3: more machinery than the fact needs.
- **Fetch the page for a picture when the feed states none.** A page fetch is already ADR-0091's
  story fetch and stays there; the feed's own elements are free and stated.
