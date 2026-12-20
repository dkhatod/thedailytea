# Decision guide

**Status:** Topic index, not authority. Use the [task map](README.md#start-by-task) for implementation references.

## How to resolve a decision

1. Search from the repository root, e.g. `git grep -in 'printed_words_by_item' -- docs/adr`. For new, untracked records also check the working directory. Cite file paths, not just numbers: two records use **0014**.
2. Read the status header. “Was: proposed” is history. Implementation does not promote a draft. [Amendment 16](adr/0088-amendment-16-one-judge-of-the-editions-shape.md), for example, is a tracked draft.
3. Search for later references to the record and check what they replace. [ADR-0013](adr/0013-rss-extraction-settings-and-config-identity.md) retains extraction semantics even though ADR-0014 replaces its API and UI decisions. A later number alone does not establish precedence.

## By topic

Search terms are in backticks. Status is the ADR header's claim, checked in the file.

### Identity and scoping

- Repository queries are scoped by `user_id` at construction —
  [ADR-0002](adr/0002-repository-scoping.md), accepted. Search: `user_id`, `scoping`.
- Login, logout, throttling and the Origin check —
  [ADR-0007](adr/0007-login-logout.md), accepted. Search: `login`, `Origin`.
  Contract detail: [`auth-and-api.md`](auth-and-api.md).

### Ingestion and sources

- Substack sources, the fetch layer, ingest, refresh-before-compose —
  [ADR-0009](adr/0009-substack-sources-ingest-and-refresh.md), accepted (note its
  own partial supersession in the Status line). Search: `refresh-before-compose`.
- Per-source RSS extraction settings and config identity vs settings —
  [ADR-0013](adr/0013-rss-extraction-settings-and-config-identity.md), accepted in
  part (API/UI superseded by ADR-0014). Search: `extraction`, `config identity`.
- Schema-driven source settings and write-only secrets —
  [ADR-0014](adr/0014-source-settings-and-secrets.md), accepted. Search: `write-only secrets`.

### Storage

- The database schema has one source of truth —
  [ADR-0004](adr/0004-schema-single-source-of-truth.md), accepted. Search: `single source of truth`.
- Ownership split, scoped indexes, URL dedupe, queue hygiene —
  [ADR-0003](adr/0003-schema-ownership-scoping-dedupe.md), accepted but superseded
  in part by [ADR-0005](adr/0005-baseline-squash-and-invariant-fixes.md). Do not
  cite ADR-0003 whole. Contract detail: [`data-model.md`](data-model.md), [`schema.md`](schema.md).

### Editorial

- An edition is a sequence of desks; a source's desk is per paper —
  [ADR-0092](adr/0092-an-edition-is-a-sequence-of-desks.md), accepted. Search: `desk`, `per paper`.
- Settings history: [v5 cutover](adr/0126-paper-settings-is-the-v5-surface.md), proposed; [stated topics](adr/0134-a-stated-topic-claims-a-section-and-breadth-prices-a-story.md), proposed; [section room, hiding and order](adr/0138-a-reader-states-a-sections-room-hiding-and-order.md), accepted. For new work start with [the reader’s decisions](product-architecture.md#paper-settings-decisions-under-pressure).
- Sources belong to a paper — [ADR-0140](adr/0140-sources-belong-to-a-paper.md), accepted.
- One stated story address is one editorial placement —
  [ADR-0145](adr/0145-one-stated-story-address-is-one-editorial-placement.md), accepted.
- Recognising a source without sharing editorial choices —
  [ADR-0149](adr/0149-recognize-a-source-without-sharing-editorial-choices.md),
  **proposed** implementation decision. [Reader intent](product-architecture.md#ownership) is settled; the ADR is not accepted.

### Composition

- The curated engine sets the pages; the reader draws them —
  [ADR-0088](adr/0088-the-curated-engine.md), accepted. The [curated-only cutover](adr/0088-amendment-09-curated-only-cutover.md) is accepted direction. [Compose dispatch](../backend/app/services/compose.py) composes curated only (S2 backend): it ignores a stored `composer` flag until S3 drops it and refuses a draft layout or sketch with a structured reason. Old stored editions stay inert; S2b frontend and the S3 file/schema deletion remain.
- Staged grammar; the reader's path is law —
  [amendment-06](adr/0088-amendment-06-the-staged-grammar.md), accepted.
- The edited paper: one ledger, front and back, scored breaks —
  [amendment-10](adr/0088-amendment-10-the-edited-paper.md), accepted 1 Dec 2026,
  except §1 minutes ownership, superseded by
  [amendment-12](adr/0088-amendment-12-what-the-paper-printed.md), accepted: one
  counter, `contracts.minutes.printed_words_by_item`. Search: `printed_words_by_item`.
- The page negotiates with its material; choices state reasons —
  [ADR-0121](adr/0121-the-page-negotiates-with-its-material.md), accepted.
  Edition invariants are checked once, last —
  [ADR-0117](adr/0117-edition-invariants-are-checked-once-last.md), accepted.
- A section is a record a paper owns —
  [ADR-0100](adr/0100-sections-are-records.md), accepted; priced rows in
  [amendment-01](adr/0100-amendment-01-a-section-is-a-row-with-its-price.md), accepted.
  The page can draw anything — [ADR-0122](adr/0122-the-page-can-draw-anything.md),
  accepted; vocabulary in [`drawing-vocabulary.md`](drawing-vocabulary.md).

### Reader

- Reader state: preferences, reads, highlights —
  [ADR-0014](adr/0014-reader-state.md), accepted (same number as the source-settings
  ADR; filenames differ). Search: `reader-state`.
- A page end measures its remaining air —
  [ADR-0142](adr/0142-a-page-end-measures-its-remaining-air.md), accepted.
- A title opens the story it prints; a contents row states its page —
  [ADR-0147](adr/0147-a-title-opens-the-story-it-prints.md), accepted.
- Contents must describe the settled paper —
  [ADR-0141](adr/0141-contents-must-describe-the-settled-paper.md), **Draft**: treat
  as unresolved until its header changes. Search: `settled paper`.

### Notebook

- A note is identified by its id, never by title —
  [ADR-0025](adr/0025-a-note-is-identified-by-its-id.md), accepted.
- Pin mutations reconcile by intent, not overwrite —
  [ADR-0031](adr/0031-notebook-mutation-reconciliation.md), accepted.
- The comment gutter places cards from measured geometry —
  [ADR-0146](adr/0146-the-comment-gutter-places-cards-from-measured-geometry.md), accepted.
  Search: `notebook`, `comment gutter`.

### Security and operations

- Write-only source secrets — [ADR-0014](adr/0014-source-settings-and-secrets.md),
  accepted (above). Plugin boundary and network rule: [`plugins.md`](plugins.md).
- Connected accounts and the Spotify plugin —
  [ADR-0118](adr/0118-connected-accounts-and-the-spotify-plugin.md), **proposed**.
- Instance app credentials live in the database, encrypted —
  [ADR-0128](adr/0128-instance-app-credentials-live-in-the-database.md), **proposed**.
  Do not cite either proposed ADR as the operating rule. Deployment and testing
  contracts: [`testing-and-deployment.md`](testing-and-deployment.md).

### Sources, evidence and the harness

- One account source can belong to several papers — [ADR-0150](adr/0150-separate-source-lifecycle-from-paper-membership.md), accepted. Search: `paper membership`, `source lifecycle`.
- PostgreSQL redesign direction — [ADR-0187](adr/0187-a-private-garden-with-reusable-public-work.md) (private garden, reusable public work) and [ADR-0188](adr/0188-preserve-evidence-at-the-decision-boundary.md) (evidence at the decision boundary), accepted as governing direction; capabilities remain unimplemented until their slice lands. Search: `qualification`, `as-of`.
- The harness is a package discovered by data — [ADR-0189](adr/0189-the-harness-is-a-package-discovered-by-data.md), **proposed** staged; concepts have homes — [ADR-0190](adr/0190-concepts-have-homes.md), **proposed** staged. Search: `concept`, `harness shape`.
- The merge gate asks for evidence about this change — [ADR-0191](adr/0191-the-merge-gate-asks-for-evidence-not-a-suite-run.md), [ADR-0192](adr/0192-evidence-qualifies-by-content-not-by-sha.md) and [ADR-0194](adr/0194-absence-is-unknown-and-vacuity-is-not-a-block.md), accepted and advisory; a shot must prove it rendered the plan measured — [ADR-0193](adr/0193-a-shot-must-prove-it-rendered-the-plan-that-was-measured.md), **proposed**. Search: `verdict`, `qualifying`.
- An instrument prints its denominator — [ADR-0195](adr/0195-an-instrument-prints-its-denominator.md); a context file states only what a gate pins or points at — [ADR-0196](adr/0196-a-context-file-states-what-a-gate-pins-or-points-at-the-owner.md); the reader gets a projected split plan — [ADR-0197](adr/0197-the-reader-gets-a-projected-split-precompressed-plan.md); a merge resolution is audited against every lane — [ADR-0198](adr/0198-a-merge-resolution-is-audited-against-every-lane-it-lands.md), accepted. Search: `denominator`, `CONTEXT.md`, `plan wire`, `merge audit`.

## Documents that are not ADRs

The [curated design](curated-edition-design.md) records who proposed each choice at the time. Its `(owner)` and `(proposed)` tags are not ADR statuses. Check the linked records and the [current contract](README.md#start-by-task).
