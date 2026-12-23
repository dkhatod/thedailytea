# Terminology

Canonical product and code terms. Use the product word in prose and the code name in backticks when they differ, for example a **paper** (`profile` in the API). One meaning per word; do not swap in generic synonyms.

| Term | Meaning | Do not confuse with |
|---|---|---|
| **paper** | One newspaper a reader configures and receives: sources, desk filing, schedule, editions, Atlas. Storage: `papers`; API wire keeps `/v1/profiles/{id}` and `profile_id` for compatibility. | **profile** = the account settings page `/profile`; **account** = the user and credentials (`/v1/me`). |
| **source** | A reader-owned configuration of one plugin: `sources` row (config JSON, write-only secrets) with worker fetch state in `source_state` (`health`, `consecutive_failures`, `next_fetch_at`, plugin `state`), linked to a paper by `paper_sources` (alias, desk, priority, treatment). | **plugin** = operator-installed code (`plugins/<id>/plugin.toml` + module). **Connected account** = an OAuth provider link (`connections`, e.g. Spotify), not a source. |
| **item** | One record a source yields (`items` row: source, URL, identity). | **item_version** = one immutable stored content revision of an item (`item_versions`); content/hash changes append a version. Kept marks pin the exact version. |
| **facts** | Typed measurements built by `backend/app/curated/facts/build.py::build_facts` from one item version (`ItemFacts`, picture facts); style rows and claims read `facts.*`. | Raw `payload` or body blocks; prose. |
| **source run** | One fetch attempt (`source_runs` row: status `ok`/`partial`/`failed`, typed error, duration, counts). | A compose job or edition. |
| **edition** | One immutable, dated publication of a paper (`editions`: sequential number, local date, page count, publication identity). Corrections compose a new edition; never edit one. | **Compose** = build plans/edition; **refresh**/`ingest` = fetch sources; **publication** = the single-INSERT act storing the edition. |
| **page plan** | Stored per-frame contract (`edition_page_plans`, `contracts/page_plan.py::PagePlan`; version owned by [composition engine](composition-engine.md)): primitives, order, provenance, reasons; the judge's record. | **wire** (reader plan, `ReaderPagePlan`) = projected, page-sliced, gzip plan served by `/v1/editions/{id}/plan` and `/plan/wire`, with judge fields dropped. |
| **frame** | A reading target with its own plan and geometry: `a4` and `phone`. | A page; one frame plan holds many pages. |
| **desk** | A paper's reader-facing editorial section: a `desks.json` record (`DeskRecord`), a `paper_sections` row per paper, the source section key on `paper_sources`, and claim codes such as `desk.kind`/`desk.topic`. A desk claims material and prints through a format. | **shelf** is not a filing folder; **section** below is the layout grammar. |
| **section** | The composition/layout grammar a desk prints through: `contracts/sections.py::SectionDef`/`SectionRule`, `edition_items.section_key`, a **stream** of column items. | Product prose says **desk**; use "section" only for layout/contracts (except existing code fields). |
| **shelf** | The reader's overview grid of page spreads/newspaper pages in Newspaper mode; also a layout row of cards in the block language. | Not a folder, source group or desk. |
| **stream** | The column items a section pours after its head (`SectionDef.stream`, `ColumnItem`). | Not a source feed, subscription or infinite scroll. |
| **More** | The back pages carrying residual eligible items after the body; a story is not given a second home, cuts continue as typed pointers. | Not a second feed or a desk. |
| **story** | Cross-source coverage grouped around a principal (`curated/editor/stories.py`), each member keeping its headline. | One **item**; a **cut** is the printed prefix of an article chosen at legal paragraph ends. |
| **mark** / **highlight** | An `item_highlights` row on one item version: block range, UTF-16 offsets, stored quote; `note` non-null makes it a **comment** (there is no comments table). | A notebook **note**; a mark is an annotation in the margin. |
| **note** | A long-form notebook document (`notes` row, UUID identity, never title identity). Keeps marks (`note_marks`) and sources (`note_sources`); a shared comment can be set aside per note (`note_aside_marks`). | The production `/notes` notebook; `/studies/notebook` is a dev-only fictional study. |
| **Atlas** | One paper's view of printed appearances from its editions (latest 60): a place is dated by first print, not follow. | A follow log or read history. |
| **archive** | `/archive` lists a reader's editions. **Saved reading** = owned item versions, highlights and notes. | The personal library is not one of these routes. |
