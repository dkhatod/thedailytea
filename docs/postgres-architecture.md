---
governs: backend/migrations/versions/ backend/app/repositories/
verified: 2026-12-13
---

# PostgreSQL architecture: what must be true at commit

**Proposed target, PostgreSQL 17 — partially landed.** This began as a design for new work, not the live schema. Slices now implemented and proved through their consumers (see `data-model.md` §8 and `decisions.md`): per-paper membership + follow episodes, version revisions with locked/fenced stores, publication request identity with single-INSERT editions, stage-1 qualification evidence (printed/cut only), paper-scoped origins with frozen-id Atlas identity and honest clipping attribution, the reads clearing-generation fence, verified highlight capture with origin snapshots, and exact kept-source versions. Still proposed only: coverage revisions, evaluated/supply windows with attested completeness, version-body custody splits, library boards/creator discovery, projections with watermarks, lifetime/fan-out qualification runs, and any cross-account reuse. Anything not in that landed list must still be read as proposal, not operational fact. [Current storage](data-model.md) · [Reader scenarios and workload gates](postgres-design.md) · [Implementation brief](postgres-implementation-brief.md). Decisions: [private reuse](adr/0187-a-private-garden-with-reusable-public-work.md) and [evidence ownership](adr/0188-preserve-evidence-at-the-decision-boundary.md).

A reader follows the same critic in two papers. Acquire once, evaluate twice, print in one, clip without printing in the other. The database must accept those four facts together. It must reject a perfectly valid rule from the wrong paper, even when both papers belong to the same reader. That second case drives the key design below.

## Decisions and what would change them

| Choose | Instead of | Reason and reconsideration test |
|---|---|---|
| One database, typed relations, module-owned writes | Database per feature or paper | Publication, pins and fulfilment must commit together. Separate workers first if enrichment delays publishing. Split storage only with measured contention and an explicit recovery protocol. |
| Reader-owned identities, shared within an account | Global material catalog | Equal URLs can deliver different rights and bytes. Measure duplicate processing, not just row counts, before considering the gated public cache. |
| Bounded history at decisions | Mutable current state alone or a universal event log | Time-dependent answers survive rule edits without recording every poll or scroll. Replay is a contender only where all required inputs survive and it wins the [comparison](postgres-design.md#qualification-and-adoption). |
| Narrow current reads beside immutable history | Scan all versions and deduplicate on every compose | A pointer costs an extra write but bounds repeated lookups. Keep the existing indexed latest lookup if measured total cost wins. |
| Typed keys for joins; versioned JSONB for a coherent document | Generic edges or one row per layout fragment | The database can enforce a version’s parent. The renderer consumes a whole frozen plan. Extract a field only for a real constraint or measured query. |
| Database metadata plus independently retained payloads | Mandatory object service or permanent inline bodies | Start with PostgreSQL bodies and the existing media facility where it meets durability needs. A cache URL is not custody. Move bytes out only with verified publication, restore and garbage collection. |

Do **not** pre-create unused modules. The first dependency chain is source → paper membership → dated evidence → consuming query. The library can add independent clipping without taking a dependency on paper membership or Atlas.

## Key conventions

Use existing UUID identities for externally addressed objects. Preserve current primary keys where sound. A scoped target such as `profiles(id, user_id)` can be referenced in that order; do not add a reversed duplicate index solely for notation. Lead hot **query** indexes with the equality scope they actually use. Every reader-owned row has a non-null `user_id`. A request supplies the authenticated owner separately from resource IDs; every repository query filters by that owner. Validate foreign identifiers as 404, never by exposing constraint errors. Workers carry the same scope.

For a child that stores two related IDs, prove the **pair**, not just each ID. Either derive one through a join or reference a matching composite unique key. For optional composite edges use a separate typed link row with non-null endpoints, or check all optional parts together; a nullable component can bypass a normal composite FK. Give referencing columns an index when deletion or reverse traversal needs one; PostgreSQL does not create it automatically.

Use `timestamptz` for instants, `[start, end)` for intervals, `bigint` for monotonically allocated local revisions. Keep the issue’s local date and applicable timezone separate from UTC instants. A timestamp orders neither retries nor simultaneous edits: use stable IDs for page ties, explicit revisions for causality. Preserve an unknown publication date; if browsing falls back to discovery, expose that basis. Corrections can move a live result between pages: freeze the result generation for stable exports; restart a stale live cursor rather than claiming snapshot consistency.

## Target keys and writes

In this section `U` = user, `P` = profile, `S` = source, `I` = item, `V` = version. Keys are logical identities, not an instruction to duplicate all these columns on every row. Each row below names its writer. Shared configuration belongs to acquisition; a second paper writes only its own choices.

| Writer | Authoritative identity and constraint | How it changes |
|---|---|---|
| Acquisition | `sources(U, plugin_id, config_hash)` unique including archived rows; route delivery unique within `(U,S,route)` by stable delivery key | Distinguish source creation, restoration and link insertion. Preserve fetch health on reuse. A delivery key identifies a retried observation, not its content hash. |
| Material | Sourced `items(U,S,external_id)`; a capture has its own owner-scoped retry key. Require exactly one origin mode. `item_versions(I,revision)` unique, `(V,I,U)` addressable | Lock item before assigning the next revision. Append changed accepted state; update an optional current pointer in that transaction, never the old version. Backfill must not move current backward. |
| Material | `version_bodies(V,U)` at most one retained full payload; `appearances(V,locator)` tie asset, credit and caption to a use | Retain compact headers while referenced. A pin protects actual bytes, not just a header. A derived crop has independent custody when promised. |
| Paper | An open `follow_episode` is unique per `(U,P,S)`; a coverage revision belongs to an episode and a rule to one revision | Keep `profile_sources` for current settings during transition. Create/close its episode in the same transaction. No FK from durable history to that deletable link. Never run two independent membership writers. |
| Paper | `evaluation(coverage_revision,V,evidence_key)` unique within the bound scope. Rule matches unique per evaluation and rule from that same revision | Store positive decisions and explicit supersessions where previous positives stop applying. Bind a non-null stable evidence key to the actual evaluated inputs, not run time. A retry is not a new evaluation. |
| Paper | Supply windows per route; evaluated windows per episode and revision | Advance only for contiguous proven work. Record holes independently. Completeness is relative to the declared supply scope. Never infer it from the maximum timestamp. |
| Publication | Stable publication request per `(U,P,request_key)`; unique `(P,number)`. Inclusion belongs to one edition and exact version. Fulfilment binds a commitment to an eligible inclusion in that paper | A matching retry returns the prior outcome; reject reuse of the key for different intent. Commit plan, inclusions, reasons, pins, seen summary and fulfilment atomically. One inclusion may occupy several pages. |
| Reading | Edition evidence keyed by `(U,edition,I)` against actual inclusion; separate direct-reading context and `(U,V)` resume state | Prefer a verified inclusion ID for new origins. A same-version reprint cannot establish origin. Forget by context and invalidate only dependent summaries. |
| Library | Explicit collection choice unique per collection and typed target; placement ID independent of membership. Citation references a specific preserved selection | Include/exclude overrides a live rule. Deleting a placement cannot delete a possession. A note revision can cite something that never printed. |
| Attribution and analysis | Published credit on version or appearance; separate reader disposition on a particular claim and candidate. Analysis keyed by authorized scope, input fingerprint, processor/configuration and output contract | Preserve claims through reprocessing. Material-only results have no reading dependency. Reader-context results carry the relevant clearing generation. No processor writes a reader decision. |

### Executable key proof

This standalone fragment compresses IDs to integers and collapses the episode into its revision for clarity. It models **only** the key problem, not production DDL. It demonstrates why the shared `source_id` is present on a decision and why a rule match repeats `revision_id`. The leading tenant and paper checks in the application remain mandatory. Run the block as a unit with `psql -X -v ON_ERROR_STOP=1` in an isolated scratch database. Success prints `accepted=2 rejected=5` and rolls back. A missing constraint must make the block fail.

```sql
BEGIN;
CREATE TEMP TABLE proof_revision (
  owner_id int, paper_id int, source_id int, revision_id int,
  PRIMARY KEY (owner_id, paper_id, source_id, revision_id)
);
CREATE TEMP TABLE proof_version (
  owner_id int, source_id int, version_id int,
  PRIMARY KEY (owner_id, source_id, version_id)
);
CREATE TEMP TABLE proof_rule (
  owner_id int, paper_id int, source_id int, revision_id int, rule_id int,
  PRIMARY KEY (owner_id, paper_id, source_id, revision_id, rule_id),
  FOREIGN KEY (owner_id, paper_id, source_id, revision_id) REFERENCES proof_revision
);
CREATE TEMP TABLE proof_decision (
  owner_id int, paper_id int, source_id int, revision_id int, version_id int, evidence_key int,
  PRIMARY KEY (owner_id, paper_id, source_id, revision_id, version_id, evidence_key),
  FOREIGN KEY (owner_id, paper_id, source_id, revision_id) REFERENCES proof_revision,
  FOREIGN KEY (owner_id, source_id, version_id) REFERENCES proof_version
);
CREATE TEMP TABLE proof_match (
  owner_id int, paper_id int, source_id int, revision_id int, version_id int, evidence_key int, rule_id int,
  PRIMARY KEY (owner_id, paper_id, source_id, revision_id, version_id, evidence_key, rule_id),
  FOREIGN KEY (owner_id, paper_id, source_id, revision_id, version_id, evidence_key) REFERENCES proof_decision,
  FOREIGN KEY (owner_id, paper_id, source_id, revision_id, rule_id) REFERENCES proof_rule
);
INSERT INTO proof_revision VALUES (1,10,7,1),(1,20,7,2),(1,10,7,3),(2,30,7,4);
INSERT INTO proof_version VALUES (1,7,100),(1,8,101),(2,7,102);
INSERT INTO proof_rule VALUES (1,10,7,1,11),(1,20,7,2,22),(1,10,7,3,33);
INSERT INTO proof_decision VALUES (1,10,7,1,100,1),(1,20,7,2,100,1);
INSERT INTO proof_match VALUES (1,10,7,1,100,1,11),(1,20,7,2,100,1,22);
DO $$
DECLARE bad text; accepted int; rejected int := 0;
BEGIN
  FOREACH bad IN ARRAY ARRAY[
    'INSERT INTO proof_decision VALUES (1,10,7,1,102,1)', -- foreign version
    'INSERT INTO proof_decision VALUES (1,10,7,1,101,1)', -- wrong source
    'INSERT INTO proof_decision VALUES (1,10,7,2,100,1)', -- wrong paper
    'INSERT INTO proof_match VALUES (1,10,7,1,100,1,33)', -- different revision
    'INSERT INTO proof_match VALUES (1,10,7,1,100,2,11)'  -- no such evaluation
  ] LOOP
    BEGIN
      EXECUTE bad;
      RAISE EXCEPTION 'invalid association accepted: %', bad;
    EXCEPTION WHEN foreign_key_violation THEN rejected := rejected + 1;
    END;
  END LOOP;
  SELECT count(*) INTO accepted FROM proof_match;
  IF accepted <> 2 OR rejected <> 5 THEN RAISE EXCEPTION 'unexpected counts'; END IF;
  RAISE NOTICE 'accepted=% rejected=%', accepted, rejected;
END $$;
ROLLBACK;
```

**Do not blindly copy this wide primary key into the hottest table.** Compare it against a compact local decision ID plus enforced parent bindings. For example, a match can carry `(U,decision_id,revision_id,rule_id)` if scoped decision and rule targets both enforce the same globally identified revision. Check the extra parent indexes too. Reject a smaller encoding if it accepts any invalid association above. Keep the source check through the version’s item or an equivalently enforced scoped relation, not an unverified duplicated source column.

## Concurrency and failure boundaries

Start with short transactions under PostgreSQL’s default Read Committed isolation. Multi-statement reads do not share a snapshot there. Capture one consistent input manifest for composition in one statement or a short repeatable-read transaction. Never hold a transaction through a network call, layout search or model execution. Revalidate the manifest and authority at commit. Use stable lock order for multiple targets; retry an entire idempotent command on serialization failure or deadlock, with a bound. Do not retry arbitrary integrity failures.

| Race | Serialization point and losing outcome |
|---|---|
| Two follows, or follow versus unlink | Lock the scoped paper before checking a possibly absent link. Use unique `(P,S)` and a partial unique index on open episodes. Check historical overlap under the same lock for imports; open uniqueness alone is insufficient. Editing a shared source must follow the same lock order across all participating papers. |
| Concurrent shelf moves | Serialize topology changes on that paper, validate the proposed ancestor chain after taking the lock. A same-paper FK cannot prevent a cycle. |
| Stale fetch after lease turnover | Compare route generation and delivery identity before appending, then lock affected items in stable ID order. Reject stale completion. A genuinely new A after B remains valid. |
| Rule edit during composition | Pin the selected revision and a paper input generation. Lock the paper at final commit. On a changed generation discard and replan unless the reviewed policy explicitly freezes earlier instructions. A rehearsal cannot consume a promise. |
| Two editions claim one commitment | Lock outstanding commitments in order, validate paper and qualifying evidence, enforce at most one effective fulfilment per promise. The loser replans. A genuine reprint needs its own editorial decision. |
| Pin versus cleanup | Lock the same retained target; check obligations again under lock. If reclaimed first, fail the save explicitly. For external bytes publish a verified immutable object before committing its reference; fence deletion by object generation and retry orphan removal. |
| Clear versus delayed inference | Increment the affected scope’s generation and invalidate results in one transaction. Reject stale writes at commit and filter stale generations at read. A restore must also pass the [recovery gate](postgres-design.md#preservation-and-clearing). |

For each command, document one lock order before it spans modules. Prefer a single parent lock plus uniqueness over global serialization. A worker claim is not a publication receipt: a crash after commit must be harmless on redelivery.

## Read paths to earn with measurements

These are candidate B-tree shapes, not a migration checklist. Reuse an existing index when it serves the query. In each comparison record rows visited versus returned, total heap and index bytes, WAL per input and p95 under a concurrent writer. Inspect a real owner-scoped plan with `EXPLAIN (ANALYZE, BUFFERS)` on synthetic fixtures.

| Consumer | Candidate access path | Counterexample to test |
|---|---|---|
| Morning paper | Outstanding commitments by `(U,P,due_at,id)` for open rows, recent decisions by `(U,P,qualified_at DESC,id DESC)`, separately paged older fill. Probe scoped seen item and canonical URL/transform pairs before hydrating bodies. | An old Essential, a late correction and an undated item must survive. Do not apply a global limit before eligibility. |
| Creator feed | Per-outlet `(U,S,browse_at DESC,I DESC)` seeks merged by a single total order versus owner/time scan with credit filter. Seek on both time and ID; deduplicate joined credits before limiting. | A prolific outlet crowds out a sparse one; two credits on one version; equal times across page boundaries. |
| Atlas | `(U,P,composed_at DESC,id DESC)` issue headers plus batched inclusions; episode and evaluation windows for the requested interval. Project only allowed evidence. | A missing middle issue, renamed outlet and two printings of one version. A watermark is not proof of no gaps. |
| Reopen and clear | Fetch by scoped edition/inclusion keys without reranking. Traverse reverse retention and derivation edges for the affected scope only. | Clear A while B retains the same version. Never scan every reader’s activity or drop B’s pins. |

For the [fan-out experiment](postgres-design.md#qualification-and-adoption), compare stored positives, replay and a hybrid retaining compact decisions with reusable material facts. Keep expected IDs and reasons identical. Track write amplification **per acquisition and per paper**, not only time per query. Do not partition by date until measured pruning or maintenance benefits outweigh the cost: PostgreSQL 17 requires partition keys in partitioned-table unique constraints, which can undermine global retry identity.

## Adoption boundary

Keep the current generated schema authoritative until each reviewed migration lands. A disposable development baseline can skip importing old rows, not proving constraints, authorization or restore. Never edit an applied migration to make the proposal look current. Record intentional schema differences, backfill only provable facts, and remove a compatibility read only after the new consumer passes the same fixture and rollback is understood. See the [implementation brief](postgres-implementation-brief.md) for individual slices.
