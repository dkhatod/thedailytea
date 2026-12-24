# PostgreSQL implementation brief for agents

**Status (2026-12-13):** slices A, B (delivery identity/revisions, episodes, stage-1 qualifications), C (publication identity + single-insert), D (origins, Atlas identity/gaps, forget fence), E (verified capture, origin snapshot, exact kept versions), and F (facts versioning, job dedupe scoping, load_pool baseline) have landed on `feat/postgres-slices-a-f` with fail-before/pass-after consumer tests. Remaining brief items are the stage-2 pieces named in `postgres-architecture.md`'s status note — do not treat them as done.

**Goal:** Deliver the [PostgreSQL target](../postgres-architecture.md) incrementally when a feature needs it. Pick **one** relevant slice below. This is a reusable brief, not an instruction to implement the backlog, edit a shared checklist or replace a working path opportunistically.

**Architecture:** One writer per fact in a modular application. Services coordinate transactions, repositories own scoped SQL, plugins use the SDK. [Evidence stays with the decision](../adr/0188-preserve-evidence-at-the-decision-boundary.md); [reuse confers no rights](../adr/0187-a-private-garden-with-reusable-public-work.md). Both ADRs are proposed. Current contracts win until a reviewed change lands.

**Stack:** PostgreSQL 17, SQLAlchemy, Alembic, FastAPI behind SvelteKit. No new runtime service, extension or framework is implied.

## Start from a change, not a table

1. Read [root rules](../../AGENTS.md), the affected directory’s rules and the [topic map](../README.md). Locate the real caller and all alternate writes on **your checkout**. Paths below are starting points, not permanent public interfaces. Compare [today’s invariants](../data-model.md) and [generated catalog](../schema.md) to the target. Look for an existing implementation before creating a second writer.
2. Select the smallest slice with a reader-visible payoff. For a UI-only change with sufficient evidence, use the existing read path. If evidence is missing, display unknown or label a mock; do not infer a fact from a name, timestamp or nearby item. A feature lacking approval is not permission to build its storage.
3. Check [seams](../extension-seams.md) and [trigger rules](../../harness/harness.toml) **before editing**. Resolve approval for changed intent, public contracts, retention, dependencies or security. A `spec` trigger stops work until accepted ADR and human review. Proposed ADRs are not approval. Coordinate a single migration head across parallel work. Check it before writing and before integration with `uv run pytest -q --durations=10 backend/tests/test_migration_graph.py`.
4. Name the command, writer, transaction, retry identity, output and forbidden neighbour. Compare the [key proof](../postgres-architecture.md#executable-key-proof) if changing relationship keys. For a new capability use the [four design questions](postgres-design-2026-12.md#adding-a-capability). Keep rationale in its topic owner, not a new task log.

## Choose the slice

| If the request touches… | Start here | Depends on |
|---|---|---|
| Adding, restoring, checking or removing sources | [A. Membership](#a-membership) | Existing source and link |
| Import, revisions, historical rules or Atlas gaps | [B. Evidence](#b-evidence) | A for follow history; ingestion can be proved separately |
| Essential, composition or edition history | [C. Publication](#c-publication) | B for qualifying promises; inclusion fixes need no new ledger |
| Reading, Atlas, forgetting | [D. Origins](#d-origins) | Actual inclusion for attributed reads, no qualification dependency |
| Saving, clipping, notes, boards or creators | [E. Library](#e-library) | Exact material for capture; no paper or follow required |
| Ranking, projections, performance or delegated actions | [F. Derived work](#f-derived-work) | Only the facts actually consumed; optional capabilities stay gated |

## A. Membership

**First independently useful change.** No new table is needed to tell whether a second link was inserted. Check for the parallel `refactor/postgres-foundation` work (proposed ADR-0150) before duplicating it. Its separation of verification from membership does not alone protect fetch health.

- [ ] In [source checks](../../backend/tests/test_source_check_db.py) extend the same-paper retry case. Use one reader, two papers A/B, a second reader and a source already linked to A with a nonzero failure count. Record A’s alias, choices, health and outbound check count. Add the source to B with verification requested, then retry B. Assert the response **and** both persisted links and actual outbound count.
- [ ] Reproduce the mismatch through [the API](../../backend/app/api/v1/sources.py). Trace `_follow` in [the service](../../backend/app/services/sources.py) and `link`, `create_or_unarchive` in [the repository](../../backend/app/repositories/sources.py). Deriving membership from source creation loses B; deriving verification from the corrected membership flag can run a destructive first check on a shared source.
- [ ] Return the link insertion result with the effective alias inside the transaction. Derive lifecycle and link outcomes from the winning write, not a preflight read. Treat active reuse as a no-op on shared health. Only an eligible creation or reviewed restoration can request first verification. Preserve existing wire fields unless separately approved. Keep account-wide restoration policy out of a paper-link fix.
- [ ] Check the matrix below, race two identical adds in separate sessions, and assert one link, stable alias and no duplicated initial check. Foreign IDs return 404. Repeat the regression with verification disabled. A stale verification result must not archive a subsequently restored source.

| Before | New account source | New paper link | Already following here | Initial check if requested |
|---|---|---|---|---|
| Unknown | yes | yes | no | eligible |
| Active, only A follows, now add B | no | yes | no | no |
| Active, retry B | no | no | yes | no |
| Archived, restoration permitted | no | depends on dormant link | no | eligible on restoration only |

Focused loop from the repository root with `TEST_DATABASE_URL` pointed at a dedicated test catalog. These are slow tests; `verify-fast` excludes them:

```sh
uv run pytest -q --durations=10 backend/tests/test_source_check_db.py backend/tests/test_source_plugin_add_db.py backend/tests/test_source_manager_db.py
```

## B. Evidence

- [ ] For delivery identity, follow [ingest](../../backend/app/services/ingest.py) → [batch writer](../../backend/app/services/ingest_store.py) → [pool](../../backend/app/repositories/pool.py). Test one batch, two competing sessions, delayed duplicate 1:A after 2:B and genuine 3:A. Expect B after retry and then revision three. Compare the persisted order, not just the hash helper. Include an older backfill that must not take over current.
- [ ] For episodes, inventory `profile_sources` writes including [library unlink](../../backend/app/repositories/library.py) and [onboarding](../../backend/app/services/onboarding_setup.py). Atomically open/close only on a real link transition. Do not cascade history from a deleted link. Start legacy evidence at the earliest supportable fact, not an invented follow date. Check an unlink/refollow and two overlapping rules.
- [ ] For evaluation, use one actual input version and fixed rule revision. Persist both matches once, change only B’s instructions, then supersede a prior match with a negative evaluation. Read as-of then and now. Prune disposable run details; distinguish a verified empty interval from a truncated recovery. Ensure retry and replay cannot inflate counts. Compare stored decisions and historical replay before selecting the physical plan.
- [ ] Prove through the consumer that another owner, source, paper, revision and evaluation cannot supply a valid-looking match. Add database-level negative tests in addition to the API’s 404. Do not settle overlapping Essential precedence as a side effect of the schema.

## C. Publication

- [ ] Trace both [compose](../../backend/app/services/compose.py) and [curated intake](../../backend/app/services/curated_compose.py) through [edition reads](../../backend/app/repositories/editions.py), [curated record](../../backend/app/services/curated_record.py) and [writer](../../backend/app/services/edition_writer.py). Keep one curated inclusion separate from its frame-specific plan. Check legacy and current readers independently.
- [ ] Seed an old Essential, ordinary recent candidates, a late correction and a continuation crossing pages. Force a fit failure, rehearse and then publish. Only the successful publication fulfils an eligible promise. Check actual rendered order and reasons, not just planned IDs. A promise is not permission to force material into a page.
- [ ] Interrupt before commit, retry after commit, race a second publisher and edit coverage during planning. Require no partial issue, no duplicated fulfilment, no unpinned required bytes and no stale unreviewed output. Reopen the previous issue with optional inference disabled. Do not invent a catch-up policy.

## D. Origins

- [ ] Start with [reads](../../backend/app/repositories/reads.py), [paper memory](../../backend/app/repositories/paper_memory.py) and [editor memory](../../backend/app/repositories/curated_history.py). Decide whether the question is reader-wide resume or paper-specific evidence. Do not repurpose one as the other. Check the parallel `feat/paper-atlas` evidence adapter if present; never match history by current alias.
- [ ] Print V in A and B. Open only in B, clip Monday, reprint Friday, reuse the old alias, drop a middle edition response. Assert B-only attribution, no Friday origin for Monday, no reassignment and an explicit gap. An unattributed capture stays unattributed. Forget A without changing B.
- [ ] With capture approval, test private mode and clearing across queued writes and materialized results. Prove a late worker cannot recreate cleared evidence and an unrelated save still opens. No raw activity stream.

## E. Library

- [ ] For capture, begin at [highlights](../../backend/app/repositories/highlights.py) and the [retention registry](../../backend/app/core/retention.py). Test both printed and never-printed material. Verify the selected bytes and exact origin at capture. Race saving against cleanup in both orders. The loser must not promise a missing body.
- [ ] For independent preservation, remove access to the original URL and expire the unprotected body and asset in a synthetic fixture. Restore and open the note: compare excerpt or decoded crop and credit. Preserve current mark protection until the replacement passes and retention changes are approved.
- [ ] For attribution or boards, use two creators with the same name, one dismissed association, one manual pin, one automatic exclusion and two crops of one image. Re-run analysis and change the filter. Inspect the resulting creator feed and ordered board; no implicit follows, duplicate saves or overwritten correction. Implement only the relationship the request needs.

## F. Derived work

- [ ] Capture the baseline query plan and expected ordered IDs before optimizing. Run the relevant [workload pair](postgres-design-2026-12.md#qualification-and-adoption) with identical recent candidates, cold and warm. Compare database work, application memory and wall time, including ingestion cost. No new index just because it appears in the design.
- [ ] For projections, replay a duplicate and an out-of-order update, then rebuild with one missing input. Check visible gaps, watermark, privacy scope and unchanged authoritative records. A changed headline must not recompute unchanged image dimensions.
- [ ] For future reuse or delegation, require separate review. Test same URL with private and public responses, cache disabled, permission revoked after enqueue, and crash after a committed action. No unapproved cross-account cache, telemetry, external processing or agent authority.

## Land one change safely

- [ ] Write the smallest failing consumer test first, run it before/after and inspect the actual response or artifact. For DB work exercise real PostgreSQL in an isolated test catalog, not SQLite or the developer’s configured application database. A skipped database test is not a pass. Include a second owner and a same-owner wrong-parent case.
- [ ] For schema changes, coordinate [migrations](../../backend/migrations/versions/), [models](../../backend/app/models/) and repository writers. Expand → populate only known facts → compare reads → switch one consumer → remove compatibility only after rollback review. Fresh disposable development catalogs may start empty. No reset is required. Never infer that a shared database or media directory is disposable.
- [ ] Verify empty install and supported upgrades against isolated catalogs. Check constraints, triggers, grants, seeds, deletes and migration graph. Confirm the schema generator’s **direct** database target is disposable and at the intended head before running `uv run python scripts/gen_schema_doc.py` and `uv run python scripts/gen_schema_doc.py --check`. Update [current guarantees](../data-model.md) only for behaviour now live. Never hand-edit the generated SQL.
- [ ] Run focused tests with `--durations=10`; then `make verify-changed BASE=<sha>` for the change ([tooling](../tooling.md)). CI owns full validation. For seam changes run `uv run harness/bin/harness.py check --fail-on-seam --base main` including branch commits; use the actual integration ref if different. For substantive docs run `make verify-docs BASE=main` with the same substitution.
- [ ] Hand off the observed behaviour, changed owners, fixture counts, exact commands, remaining gaps, measured trade-offs and rollback boundary. If new writes cannot be represented in the old path, require reconciliation before reverting. Do not mark the entire architecture implemented because one slice passed.
