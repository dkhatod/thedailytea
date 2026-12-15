# PostgreSQL design review: twenty years of material, one morning paper

**Proposal, not DDL.** Read [product boundaries](product-architecture.md) for intent, [data model](data-model.md) and [generated schema](schema.md) for today, and [ADR-0187](adr/0187-a-private-garden-with-reusable-public-work.md) for the ownership alternatives. Names below describe candidate relations, not new APIs or a mandate to create every table. Keep the existing `profile` term for a paper in SQL examples.

For physical choices, alternatives and an executable integrity check, see [PostgreSQL architecture](postgres-architecture.md). For a repository change, [choose one implementation slice](postgres-implementation-brief.md#choose-the-slice).

## Start with the return trip

A critic posts an essay with a photograph. After Hours receives but does not print it. Field Notes prints version A. The reader clips the doorway, comments on it and pins it to a board. The critic corrects the credit in B, then republishes A. After Hours unfollows and later follows only the critic’s reviews. Years later, a Notebook entry links to the doorway.

The reader should be able to open the original page, find the exact clipping and distinguish a qualification from a printing. The second A is a new revision, even if its bytes can be reused. The new follow cannot explain the first arrival. Try the same case with **no printing**: the clipping must still work after an eligible body expires. These are separate tests: an edition pin can hide a broken clipping.

## Adding a capability

Start with the reader’s question. [ADR-0188](adr/0188-preserve-evidence-at-the-decision-boundary.md) proposes a modular application, not a service per noun. One module writes each fact. Other modules use its typed commands or read contracts; owner-scoped SQL can still join across them. Put the transaction around the promise, not around each repository call. The names below describe responsibilities, not a required directory tree.

| Owner | Question it answers | What it must not decide |
|---|---|---|
| Acquisition | What did this route observe, when and under what access? | Which paper wants it |
| Material | Which exact version, asset and occurrence is this? | Whether two accounts may share it |
| Attribution | Who is credited, suggested or confirmed, and by whom? | Whether to follow them |
| Paper | Which instructions applied, what qualified and what is owed? | Physical fit |
| Publication | What printed, why and in which frozen rendition? | Whether anybody read it |
| Library | What did the reader keep, connect or write? | Whether an automatic match is a possession |
| Reading | What happened in a known context, subject to capture policy? | What represents the reader |
| Analysis | What was inferred from which inputs? | Access, reader intent or editorial authority |

Atlas, search and live collection views read these facts. They own their presentation and indexes, not the underlying history. A plugin supplies material through the SDK; it does not write another module’s tables. Keep synchronous invariants in one transaction. Rebuild optional views asynchronously from retained facts; if a change cannot be rediscovered, record the work durably in the same commit. A retry must be safe.

**Scaffold for a new capability.** Answer these questions in the change that introduces it, not in a parallel registry:

1. Which two histories need different reader-visible answers? Can existing evidence already distinguish them?
2. Who writes the missing fact? Name the reader, optional paper, subject, identity on retry and permissible transitions. Is each edge a reference, snapshot or independent copy?
3. What time applies, when did we learn it, and which rule or input revision was used? What becomes unknown on expiry, correction or clearing?
4. Which read path consumes it? Give its ordering, bounded access path, missing-data behaviour and a fixture proving the neighbouring paper is unchanged.

**Example: a live outfit board.** Reuse creator credits, a media predicate and ordered asset appearances. The board owns its filter and manual exceptions. Removing a match records an exclusion; pinning an image creates an explicit inclusion that outlives a rule change. Two placements can use different crops. Neither placement follows the creator or promises durable pixels. A deliberate clipping does. A second board for architectural details changes only the filter and selections, not ingestion or the renderer.

Use the same verbs across surfaces: **follow** asks for updates, **save** states what will be kept, **connect** records a reader’s relationship, **place** arranges a use, **publish** freezes an outcome. Show scope and consequence before a bulk edit. Never use a display label as a key.

## Where each fact lives

Use one transactional database. Keep compact identities, immutable versions and independently expiring payloads distinct. A **reference** follows an object, a **snapshot** identifies a particular state, and a **copy** can diverge. Choose one at each edge, not a global flag. A cache or search index never establishes access or historical truth.

```text
reader
├── creator ── confirmed channel connection ── source
├── source ── item ── version ── appearance ── asset
├── paper
│   ├── follow episode ── coverage revision ── qualification + matches ── version
│   ├── commitment ── qualifying evidence + fulfilment by inclusion
│   └── edition
│       ├── inclusion ── version
│       └── frozen rendition ── pages and placements
└── clipping ── preserved excerpt + exact origin
```

Lines indicate relationships, not cascades. Repeated names point to the same identities. Every reader-owned row carries `user_id`. Reference `(user_id, id)` through matching unique keys; include `profile_id` in paper-local links. For a version of a particular item, reference `(user_id, item_id, version_id)` together, not three unrelated IDs. Apply the same rule to a placement’s edition and a clipping’s original appearance. All repository calls require `user_id`; reject foreign identifiers as 404 even when a database constraint would also reject the write. Keep plugins behind the SDK.

### Acquisition, identity and material

| Relation | One row means | Write boundary and first access path to test |
|---|---|---|
| `sources` | One account’s configured input, not a person | Unique owner + plugin + normalized configuration identity. Keep fetch health here or on its acquisition route. Following in another paper cannot reset health. |
| `creators`, `creator_channels` | A personal profile; a confirmed connection to an outlet | Many to many, reversible. Seek by owner and creator. Keep published credits, suggested identities and private connections separate. Never infer every byline from a channel. |
| Acquisition observations | One meaningful delivery on an account route | Identify the delivery across retries, record observed time and source ordering evidence when available. Preserve route provenance and rights needed by retained uses. Compact unchanged polls into coverage evidence. |
| Credits and identity decisions | One role on a version or appearance; a separate reader resolution of that claim | Keep the published label even if unresolved. Distinguish by, featuring and about. Confirm or dismiss a specific match without mutating its claim. A model rerun cannot undo the reader’s choice. |
| `items` | One observed source record, or an independently captured object | Unique `(user_id, source_id, external_id)` for sourced items. Use a separate idempotency key for capture; no fake feed, required URL or subscription. Preserve publication time separately from discovery time. |
| `item_versions` | An immutable recorded state | Deduplicate delivery retries before comparing content. Serialize accepted changes per item; compare with the last committed version. Unique item + monotonic revision, not item + content hash. A retry of B adds nothing; A→B→A appends twice. Never update existing versions. |
| `version_bodies` | Reclaimable full content for one version | Candidate split for **new** storage. A protected version must also protect its required body and assets. Existing inline payloads are not mutable. Fetch bodies after narrowing candidate IDs. |
| `assets`, `appearances` | Original visual material; its use in a version at a locator | Keep credit and caption on the appearance. Reuse dimensions and safe crop evidence by compatible input. A personal crop and a measured poster treatment never modify the original. |
| `work_links` | Evidence that records are copies, adaptations or related coverage | Keep endpoints, kind, evidence and disposition. Group reversibly. A matching title, URL or embedding alone never merges identities. Defer canonical work IDs until split and correction semantics are proven. |

**Retry or correction?** Accept deliveries 1:A and 2:B. A retry of 1 after 2 is not a reversion; a fresh 3:A can be. A new fetch seeing unchanged bytes need not create a version. Use reliable upstream ordering where available; otherwise serialize acquisition per route and fence stale workers. Record observed order, not invented publisher chronology. A backfill is not a live correction merely because it finished later.

A chronological creator feed seeks on publication time plus a stable tie-breaker across connected channels, **before** limiting. Define the fallback for undated material and label it. Test per-outlet index seeks plus merge against an owner-scoped time index with membership filtering. Historical browsing may fetch older metadata where supported; never backdate personal discovery.

### Paper decisions and time

| Relation | One row means | Write boundary and first access path to test |
|---|---|---|
| `profile_sources` | Current paper membership | One row per paper/source. Return the link insertion result separately from source creation or restoration. Keep alias unique per paper. Serialize competing renames and bound conflict retries. |
| `follow_episodes` | A continuous interval of following | One open interval per paper/source; close on unlink, new identity on refollow. Never cascade history through the deletable current link. Distinguish account disablement from paper unlink. |
| `shelves`, `filing_intervals` | Paper-local hierarchy; dated home of a follow | Same-paper parent and home, one active home, reject cycles under concurrent moves. Keep section destinations separate. Historical labels need revisions or snapshots; do not reconstruct an old map from current names. |
| `coverage_revisions` | One immutable set of paper instructions for an episode | Stable rule IDs within the revision; typed predicates, priority, guarantee and section targets. Validate a small vocabulary, never reader SQL. Change future eligibility, not yesterday’s result. |
| `qualifications`, `qualification_matches` | A positive decision for an episode, input version, coverage revision and evaluated evidence; one reason per matching rule | Deduplicate retries on those inputs, then decision + rule. Use a stable evaluation identity even without a classifier. When a prior match ceases to apply, append a dated supersession linking the old decision to the new evaluation, even if it has no positive matches. Never silently create a second obligation. Record effective and observation time, live intake versus backfill. Seek `(user_id, profile_id, qualified_at, id)`. |
| Coverage intervals | What a route demonstrably supplied, and what the paper finished evaluating | Keep route windows separate from paper evaluation progress. Record half-open bounds, declared scope, completeness and supporting cursor or limitation. Compact adjacent equivalent intervals; preserve gaps past run pruning. |
| Editorial commitments | A particular promise to include qualifying work in a paper | Bind the applicable instruction and qualifying evidence to a stable obligation. Index outstanding promises by paper and due issue. Fulfil against actual inclusion, not a rehearsal, read or placement count. |
| `editions`, `edition_items` | One immutable publication; one printed inclusion in the curated path | Keep the [current writer’s distinction](../backend/app/services/curated_record.py): version, section, order and structured reasons on the inclusion; pages, continuations and treatments in the frozen plan. `profile_item_seen` summarizes first appearance, not attention or every printing. |

**Publish, don’t infer.** Commit the issue, inclusions, required material pins, reasons and fulfilled commitments together. Retry the same publication identity without a second issue. A feature continued across three pages is one inclusion, not three promises fulfilled. Preserve the grouping evidence used then; a later split of related works must not change yesterday’s count. A rehearsal fulfils nothing. If no permissible layout fits an Essential piece, surface the unsatisfied promise with a reason; do not silently count deferral as success. Catch-up is separate from fulfilment. Do not retain a lifetime rejection row for every ordinary candidate.

**When is zero true?** Intersect the episode and applicable rule window with verified supply and completed evaluation. Only a fully covered interval with no matches supports zero within that scope. A successful fetch of the latest 20 posts after a two-week outage does not close the gap. If a feed cannot attest to all published work, say “of the items received”. Keep enough evidence to answer after [run pruning](data-model.md); a status code alone is insufficient.

**Why not just first receipt?** For each of four periods a reader may be absent, following with no match, or following with rule A, B or both matching. There are 5⁴ = 625 possible histories. Current membership plus first matching period distinguishes only nine outcomes: no match or first match in periods 1–3 with either final membership, plus first match in period 4 with membership. Dated episodes and matches retain the distinction. This is a counterexample, not a storage benchmark.

Compare writing those decisions with replaying historical rules over versioned inputs. Replay needs surviving source facts, exact rules, classification outputs and coverage windows. Prefer dated positive decisions for facts Atlas must still show after pruning. Track covered intervals and outages separately; absence of a match is **unknown** without complete coverage. A qualification does not itself require another printing. Essential versus ordinary overlap, when to re-evaluate and correction thresholds remain editorial decisions; preserve both reasons without inventing precedence.

### Possessions, reader memory and derived views

| Relation | One row means | Write boundary and first access path to test |
|---|---|---|
| `saves` | A reader’s deliberate full-version pin or clearly identified reference | Keep optional verified edition origin; no automatic attribution to every paper. Index owner + saved date + ID. A successful full save requires available permitted material. |
| `clippings` | A durable text excerpt or selected visual detail | Store the selected material, exact version identity, locator, credit and comment. Verify the range or independently decodable crop bytes at capture; coordinates alone do not preserve pixels. Preserve [current mark semantics](data-model.md) until a reviewed replacement works without the body. |
| `notes`, `note_revisions`, `note_clippings` | Stable note, editable history, explicit citation | Prefer a portable document with typed attachments over a row per paragraph until independent block editing requires it. External sync later maps stable IDs and base revisions, not titles. Concurrent edits preserve both copies. |
| `collections`, typed membership tables, `board_placements` | A collection, explicit choices by supported target, layout of an inclusion | Keep manual choices separate from rule results. Deduplicate display by typed identity, not title. Index collection + order + stable ID. A board can place one image twice without two saves. |
| Personal connections | A reader’s typed edge with an optional personal label | Use checked endpoints for each supported pair. A label cannot grant access, establish authorship or turn suggestion into confirmation. Removing the edge leaves both endpoints intact. |
| Reading evidence | A reader’s interaction in a known context | Keep [edition/item evidence](../backend/app/repositories/reads.py) for edition opens; retain an independent origin for direct reading. Unknown origin stays unknown. Separate explicit status from inferred progress. A link out proves neither. |
| `reading_state` | Current resume position for a reader and version | Coalesce, don’t log scroll streams. Never use this row to attribute opens to papers. Recompute or clear affected state on forgetting; preserve other papers’ evidence. |
| `analysis_results` | A reusable extraction for specific inputs and processor configuration | Distinguish material-only from reader-context dependencies. Deduplicate active work by scoped input identity. Keep structured outputs and provenance. Per-paper ranking and publication remain separate decisions. |
| Atlas summaries and search indexes | Derived counts, neighborhoods and retrieval accelerators | Partition logically by owner, paper where applicable, time and evidence kind. Rebuild from permitted evidence; invalidate on correction or clearing. A summary cannot recreate discarded item-level evidence. |

### What Atlas may say

| Claim | Minimum evidence | Misleading substitute |
|---|---|---|
| Followed then | Episode covering the date | Today’s source list or first printing |
| Qualified then | Historical decision and applicable inputs | Today’s classifier |
| Printed here | Inclusion with stable source and edition identity | Matching today’s alias |
| Opened in this paper | Reading evidence with verified origin | Resume state for the same version |
| Clipped from this issue | Verified inclusion at capture | Latest printing of that version |
| Used in writing | Explicit citation | Similarity to a note |

If a clipping has no known issue, show the clipping without attributing it. Possible appearances are alternatives, not provenance. Give requested range, observed range, internal gaps and projection watermark separately. A failed detail read in the middle of a page is a gap even when pagination is complete.

### Preservation and clearing

| Operation | Required outcome |
|---|---|
| Publish a new compact edition | Freeze its reading order, text, page treatments and necessary media. Reopen with the publisher unreachable and inference disabled. Compare against the approved rendition before reclaiming anything; identify separately protected originals and unsupported enlargements. Never downconvert old editions in place. |
| Reclaim material | Explain which uses need the bytes, which survive independently and which become unavailable. Apply the storage budget only after accounting for obligations. An index is not disposable if it is the only evidence behind a promised answer: preserve the evidence separately or narrow the promise. |
| Read privately or forget | Suppress private capture at origin, including queued updates. Fence stale flushes and workers after clearing. Invalidate affected reader-derived results, not material-only analysis, clippings or publication history. |
| Access or rights change | Distinguish ordinary correction, unfollow, access expiry and a reviewed withdrawal requirement. Enforce applicable restrictions on serving, indexing, export and sharing without rewriting publication records. An unfollow alone is not withdrawal. |
| Restore | Before reopening access or workers, reconcile erasures, cleared activity and revoked grants newer than the backup against independently recoverable records. If unavailable, keep affected access closed and state the recovery limit. |

**Cleanup race:** lock the same retention target when saving and reclaiming. Either the pin wins and cleanup skips it, or reclamation wins and the save reports unavailable rather than promising a missing body. Retain the excerpt independently. For external blobs, stage and verify bytes before publishing references; retry orphan cleanup separately. Never let a foreign key to a small version header masquerade as protection for its bytes. Review every edge against the [retention registry](../backend/app/core/retention.py), including new asset and body references.

## Keep the morning path small

The [curated caller](../backend/app/services/curated_compose.py) passes its sources to [load_pool](../backend/app/repositories/editions.py), which selects latest versions and payloads without a historical SQL window. The [other compose path](../backend/app/services/compose.py) also requests seen history. A date limit bolted onto either risks losing late corrections, undated items and [older editorial fill](../backend/app/services/archive.py).

1. Compare a compact current-version pointer and paper qualification seeks against the existing latest-per-item query. Index the clock the actual policy uses. Keep source publication, acquisition, qualification and printing distinct.
2. Select eligible IDs and needed ranking facts first. Probe indexed seen item and canonical URL pairs for candidates. Keep a separate bounded, paged path for older unprinted material. No fixed top-N cutoff before mandatory coverage or a filter that could change the result.
3. Hydrate only required versions and measured picture facts. Rankers order with reasons, not network calls. Composition negotiates fit; a crop cannot force unsuitable material. Freeze the chosen treatment, not just a mutable recipe name. See [picture facts](picture-facts.md) and [ranker contract](composition.md#3-ranker-interface).
4. Commit publication and evidence consistently. Make background projection updates idempotent and report a watermark when behind. Reading an edition must not rerun inference or composition.

## Intelligence and future extensions

Use relational constraints for identity, authorization, ordering and frequent predicates. Keep versioned structured configuration or sparse plugin facts in validated JSONB. Promote a field when a real filter, join or integrity rule needs it. Keep reasons `{kind, code, params}`. Do not introduce a universal entity/attribute or unvalidated `(kind, id)` reference table.

- **Selective invalidation:** a headline correction changes headline measurement, not an unchanged picture’s dimensions. If a classifier consumed the headline, invalidate that result too. A model change does not refetch the publication. Compare exact retrieval and text search with scoped vector candidates plus reranking on remembered images, literal quotes and thematic queries. Measure relevance, RAM, index bytes and reprocessing cost. No vector extension is assumed.
- **Atlas:** distinguish historical classifications from today’s reinterpretation. Never connect points across a gap as if observed. Preserve visual anchors independently of similarity. Clearing private activity removes its projections and derived vectors, not deliberate clippings. A vector is sensitive and not rebuildable if its input is gone.
- **Agents and watches, later:** represent standing instructions separately from scoped authority, executions, evidence and idempotent actions. Bind the instruction revision, actor, resource scope, expiry, budget and approval requirement. Recheck permissions before effects, including retried execution; a retrieved page grants none. Use existing services, not raw SQL. A price watch needs dated, expiring offer evidence, not columns on every article. Keep expensive providers optional, user-managed and outside the pure ranker. Test a revoked task queued before revocation.
- **Sharing and sync, later:** separate access grants from frozen share contents. Verify expiry and revocation without exposing private joins. A live board is not a shared snapshot. Removing an external representation must not silently erase the original. Introduce these relations only with reviewed consumers.

Before any cross-account reuse, retain enough per-response evidence to check [ADR-0187](adr/0187-a-private-garden-with-reusable-public-work.md): reviewed route, credential and personalization status, rights basis and validity for this input and derivative. A plugin’s public default is not evidence. Unknown stays account-local; external processing requires separate permission.

## Qualification and adoption

Keep a simple Compose core with PostgreSQL, web, API and worker. Scale worker roles before adding mandatory services. A Pi-class installation should read, save and publish without an external agent. ARM compatibility, hardware targets and costs are unmeasured. Use isolated synthetic data, not a reader’s library.

| Experiment | Workload and independent check | Reject if |
|---|---|---|
| Lifetime | 120 sources: 1×300 + 9×40 + 30×8 + 80×1 = 980 arrivals/day. At 3,650 and 7,300 days: 3,577,000 and 7,154,000 arrivals. Two daily editions × 48 printed inclusions = 350,400 and 700,800 inclusions. Vary placements per inclusion independently. Vary revisions, pruning and retained media separately. | With the same recent window, ordinary composition loads lifetime payloads, or loses an old eligible fill, correction or Essential match. |
| Fan-out | At 7,154,000 single-version arrivals × 20 overlapping papers × 2 matches, expect 143,080,000 qualifications and 286,160,000 match rows if all qualify once. Compare 1, 3 and 20 papers, sparse and full matches, then change only one paper’s instructions. | A retry multiplies rows, another paper’s decisions change, or identical account-local material is reprocessed per paper. |
| Power reader | Separately test thousands of follows in an isolated profile with explicitly raised fixture limits, not production defaults. Current [defaults](../backend/app/config.py) are 200 sources and 20 papers per account. Include one prolific outlet, equal timestamps and deep pagination. | Missing or repeated IDs, cross-owner matches, or top results changed by applying filters after limiting. |
| Device and shared load | Record Pi model, RAM, storage, OS, cold build/boot, image sizes, peak memory, disk writes and throttling. Compare idle reads with simultaneous first publication and enrichment. Test one busy account beside many quiet readers, below and above the [scheduler batch](../backend/app/services/scheduler.py), with one and several workers. | OOM, missed predeclared deadlines, starvation, duplicate publication or inability to read a stored edition when optional inference is offline. |
| Isolation and recovery | Same URL with public and paid responses, two accounts, unlink/refollow, policy revocation, A→B→A, interrupted import, saved excerpt without a printed pin. Compare cache off/on and restore a backup including assets. | Any foreign row, changed immutable page, missing promised bytes or private inference surviving its clearing policy. |

Generate expected IDs, ordering, counts and gaps in a fixture manifest independent of the SQL under test. Compare outputs **before** timings. Register device-specific budgets before running. Report p50/p95, queue delay separately from execution, `EXPLAIN (ANALYZE, BUFFERS)`, rows and bytes read, spills, WAL, index/storage growth and inference calls. Measure cold and warm runs. No benchmark has passed by design alone.

### Acceptance fixtures

Run each pair against the consumer, not just its tables. Keep the fixture’s expected IDs independent of query results.

| Change one thing | Distinguishing answer |
|---|---|
| Reuse an old alias for another outlet; dismiss a same-name creator suggestion and rerun extraction | Original issue retains its source; the rejected credit stays rejected, the outlet’s item remains browsable. |
| Retry delivery 1:A after 2:B versus receive fresh 3:A | Latest stays B versus appending A. |
| Evaluate a complete quiet month versus a truncated recovery; fail the middle edition detail | Zero only for the verified window; both missing ranges are visible after pruning. |
| Print V in two papers and reprint it Friday; clip Monday, open only in B, forget A | No future clipping origin, no open inferred in A, B’s evidence survives. |
| Fail layout, rehearse, then publish a three-page continuation twice with the same retry key | Outstanding before publication; one issue, one inclusion and one fulfilment afterward. |
| Exclude an automatic board match, pin another, change the filter | The exclusion survives refresh; the pin survives loss of match. Neither action follows an outlet. |
| Clip without printing, expire body and original asset, break origin URL, restore | Exact cropped pixels and attribution remain readable without access to the full article. |
| Queue a progress update, clear activity, then release the worker; restore a backup from before clearing and revocation | No resurrected activity or grant; deliberate possessions and unrelated reader remain intact. |

### Adoption order

1. **Smallest vertical proof:** link one acquisition to two papers without resetting health. Change only B’s instructions, unlink and refollow A. Compare a compact episode, coverage and decision ledger with replay through expiry. Read the result through an Atlas-shaped query, including the unknown interval.
2. **Prove publication and custody:** extend the return trip through commitment, inclusion, verified reading origin, independent clipping, cleanup and restore. Run the no-print neighbour. Reconcile parallel source and Atlas work before choosing keys.
3. **Choose physical storage from measurements:** compare recent work against 1, 10 and 20 years of history, holding candidate IDs fixed. Measure fan-out separately from historical reads. Reject lifetime scans on the ordinary path. Add pointers, indexes or partitioning only against a demonstrated cost. Leave sharing, sync and optional intelligence behind their own reviews.

**Fresh development baseline.** Existing development rows need not survive. Build the candidate in a fresh, isolated catalog with synthetic fixtures; the current schema is a comparison, not a design constraint. Check the target against an explicit catalog manifest (keys, checks, triggers, grants, seeds and delete behaviour). Review intentional differences; require parity only for unchanged guarantees. Keep migration history and generated SQL untouched in this proposal. A reset is unnecessary for comparison. Never infer disposability from a database name: verify the instance, database, asset store and absence of other consumers before any teardown. Shared or production data needs a separate migration, verified restore and reconciliation of writes after cutover; switching URLs alone is not rollback.
