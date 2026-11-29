# Build delta from the approved design

1. **Timezone key stays.** Per owner ruling, `plugins/anilist/config.schema.json`
   only marks `timezone` deprecated in its `description`. The plugin keeps its
   `ZoneInfo` prose formatting and local-midnight `published_at`. New typed keys
   (`airs_at`, art fields, `shape` on the schedule box) are additive. Removal is
   a later step with an ADR-0045 amendment after FormRoute consumes `airs_at`.
2. **Stand-in source.** The owner approved one BBC Good Food capture through the
   generic `web_recipe` scraper. It is labelled everywhere as a **stand-in for a
   future food-recipe source, captured through the generic web_recipe scraper**.
   No form or shape is owned by `web_recipe`; `shape="procedure"` comes from the
   existing generic `steps`/`ingredients` selector fields that ADR-0097 already
   maps. Earlier candidate probing (King Arthur, Serious Eats, Smitten Kitchen,
   Minimalist Baker) was discarded; only BBC Good Food evidence is kept.
3. **Dev DB drift.** Tip code writes `sources.stated_name`, but the shared dev DB
   has `sources.name`. The first ingest attempt failed on setup before any item
   was written. The build uses the product's scoped `PoolRepository`,
   `version_row` and `store_batch` directly and skips only that source-name
   update. No schema migration was run on the shared DB.
4. **Image cache priority.** The 10-GET cache reserves one slot for the stand-in's
   own image and nine for AniList key art; all URLs and credits are in the ledger.
