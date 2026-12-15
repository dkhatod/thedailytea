# The Daily Tea — database explainer

Local reference (harness-local, not committed). Use this to walk other
developers through how the DB is set up, what each part means, and how data
moves through it. The committed sources of truth are `docs/schema.md` (DDL +
ER), `docs/data-model.md` (invariants, retention), and `docs/user-flows.md`
(full sequence diagrams). When in doubt, those three win over this file.

---

## 1. The 30-second version

The Daily Tea is a **finite, user-configured newspaper**. Each user owns one
or more *papers* (profiles). Every paper is a frozen daily snapshot of the
user's *sources*, with a stored explanation for **every item a reader did and
did not see**.

The whole schema is organized around four ideas:

1. **One user owns everything.** Every tenant-owned table carries `user_id`;
   links between your tables are composite FKs so a cross-tenant link is a
   foreign-key violation, not a bug we hope tests catch.
2. **Content is versioned, editions are frozen.** `items` are stable
   identities, `item_versions` are append-only content, and `editions` are
   immutable snapshots. Nothing in history is ever rewritten.
3. **Transparency is data, not UI.** Inclusion ("why am I here?") and cuts
   ("why was I left out?") are stored as structured JSON reasons at compose
   time.
4. **The worker owns its own state.** Fetch bookkeeping lives in `source_state`
   and the job queue in `jobs` — never mixed into user-owned rows.

Single engine: **PostgreSQL 17+**. The schema leans on Postgres features
(`FOR UPDATE SKIP LOCKED`, composite FKs, `ON DELETE SET NULL (col_list)`,
JSONB, partial indexes, advisory locks), so there is no SQLite path.

---

## 2. The shape of the data

```mermaid
flowchart LR
    subgraph IDENTITY["Identity"]
        U[users] --- S[sessions]
        I[invites]
        IS[instance_settings]
    end

    subgraph PAPERS["Papers (per user)"]
        P[profiles] --- PS[profile_sources]
    end

    subgraph POOL["Sources & the pool"]
        SRC[sources] --- SS[source_state]
        SRC --- SR[source_runs]
        SRC --- IT[items]
        IT --- IV[item_versions]
    end

    subgraph EDITIONS["Editions (frozen)"]
        E[editions] --- EI[edition_items]
        E --- EC[edition_cuts]
        SEEN[profile_item_seen]
    end

    subgraph INSTANCE["Instance-level"]
        J[jobs]
        PL[plugins]
        WH[worker_heartbeat]
        AL[audit_log]
    end

    U -->|owns| P
    U -->|owns| SRC
    PS -->|links| SRC
    EI -->|shows| IV
    EC -->|explains| IV
    E -->|first shown in| SEEN
```

Reading it: a **user** owns **sources** and **papers**. A paper links a subset
of the user's sources. Fetching fills the **pool** (`items` →
`item_versions`). Composing a paper reads the pool and writes one frozen
**edition** plus its included and cut entries. `profile_item_seen` remembers
what a paper has already shown so items don't reappear.

---

## 3. The five groups and what they mean

### 3.1 Identity — `users`, `sessions`, `invites`, `instance_settings`

| Table | Meaning |
|---|---|
| `users` | The account. Unique username (lowercase, 3+ characters, `admin` reserved), optional unique email, password hash, **timezone** (drives the paper's local date), `interests` (≤50), role. |
| `sessions` | Hashed bearer token per browser, with expiry and last-seen. Deleted on expiry/revocation. |
| `invites` | Hashed invite token, creator, expiry, used-by. **Instance-level** — not part of any user's scoped data. Deleting a user nulls `created_by`/`used_by` (SET NULL) so the "who joined via which invite" record survives. |
| `instance_settings` | Key/value JSONB: signup mode, default quotas. Populated from env vars on first start. |

This is the only group where a `user_id` can legally be NULL (`invites` is
instance-wide). Everything below hangs off `users.id`.

### 3.2 Papers — `profiles`, `profile_sources`

A *paper* (also called a profile) is **one configured newspaper**.

- `profiles`: name, `schedule` (weekdays + local time) with a generated
  `schedule_schema` column, `next_compose_at` (the worker polls this),
  `layout` JSON with generated `layout_schema`, `archived_at`.
- `profile_sources`: the links, with **alias** and priority (1–5), muted
  flag. Layouts reference *aliases, never source IDs*, so layout JSON stays
  portable.

Why a separate links table: **a source serves many papers at once.** The
user follows a feed once; three of their papers can all use it.

### 3.3 Sources and the pool — `sources`, `source_state`, `source_runs`, `items`, `item_versions`

This is the ingestion side.

| Table | Meaning |
|---|---|
| `sources` | What the **user** owns: plugin, name, config, encrypted secrets, tags, enabled, `config_hash`, external-processing flag, `archived_at` (soft delete — history never loses its source). |
| `source_state` | What the **worker** owns, 1:1 with `sources`: health, consecutive failures, next fetch time, and the plugin's opaque state blob. The one table **without `user_id`** — it's reached only via `source_id` and cascades from `sources`. Deliberate, documented exception (ADR-0005). |
| `source_runs` | One row per fetch attempt (success, counts, error). Audit trail for ingestion; old runs are pruned, latest per source kept. |
| `items` | **Stable identity**: unique on `(source_id, external_id)`. "The article from this feed with this ID" — forever. |
| `item_versions` | **Append-only content**: one row per observed change (new content hash). Type, schema version, title, URL, payload, `canonical_url`, hashes. A changed article adds a row; it never updates one. |

The config/state split matters: a fetch every 15 minutes updates only the
narrow `source_state` row, so `sources.updated_at` keeps meaning *the user
changed something*.

Deduplication is by **canonical URL**, stored at compose time on
`profile_item_seen` — that's how the same article arriving from a site feed
and an aggregator shows up once.

### 3.4 Editions — `editions`, `edition_items`, `edition_cuts`, `profile_item_seen`

The newspaper itself. **This group is the frozen part of the system.**

- `editions`: one per (paper, day). Sequential number, local date, compose
  time, trigger (`schedule` | `manual` | `catchup`), status (`ready` |
  `partial`), **frozen layout**, **frozen source snapshot** (health and
  failure reasons at compose time), composer version. The snapshot is why
  "why is my paper degraded today?" is answerable months later.
- `edition_items`: the *included* entries — section, position, item version,
  resolved display, structured reasons. Its FK to `item_versions` is
  **`ON DELETE RESTRICT`**: retention can never delete anything an edition
  shows. The database enforces this, not the code.
- `edition_cuts`: the *cut* decisions — with **title and URL snapshots** and
  structured reasons. Its FKs are `ON DELETE SET NULL`, so a "why was this
  cut?" record survives pool pruning without pinning the pool. Cut rows are
  written sparingly: only actionable exclusions get a row (`cut_cap`,
  `cut_claimed_by_section`, `duplicate_of`); high-volume automatic ones
  (`cut_window`, `cut_seen`) are counted on the edition instead.
- `profile_item_seen`: per (paper, **item**) — the first edition, time, and
  canonical URL. Keyed per item, not version, so a silently edited article
  doesn't reappear. A row means "shown in a stored edition", not "read".

**Reasons** are one versioned JSON shape:
`{kind: rule|cap|window|seen|decision_model, code, params}` — a JSONPath
CHECK in the database rejects anything else. A ranker that returns an item
without a reason is rejected.

### 3.5 Instance-level — `jobs`, `plugins`, `worker_heartbeat`, `audit_log`

The worker's plumbing, not tenant data.

| Table | Meaning |
|---|---|
| `jobs` | The job queue: kind, payload, state, run time, attempts, lock owner, dedupe key (so ticks never double-enqueue). Kinds: `ingest_source`, `compose_profile`, `retention`, `delete_account`. Claimed with `FOR UPDATE SKIP LOCKED`. Terminal rows are pruned. |
| `plugins` | Written at worker startup: ID, version, manifest, load status, error. |
| `worker_heartbeat` | One row per worker, last beat. Stale rows are deleted. |
| `audit_log` | Append-only admin action record (actor, action, target, time — never content). The actor reference is SET NULL, so the row outlives the admin. |

---

## 4. The cross-cutting rules (what the shape *means*)

These are the invariants; a change to any of them is a spec-tier change
(ADR required).

### 4.1 Tenancy is enforced by the database

- Every tenant-owned table carries `user_id`.
- Parent references are **composite FKs** `(child_parent_id, child_user_id)`
  → `UNIQUE (parent_id, user_id)` on the parent. The 5 `UNIQUE (id, user_id)`
  constraints are load-bearing: a composite FK needs a two-column key, and the
  PK alone can't serve it.
- Consequence: linking one user's paper to another user's source is a
  **foreign-key violation**, not a missing test.
- Account deletion is one scoped `DELETE ... WHERE user_id = $1` per table
  with a "zero rows left" post-condition.
- Exception: `source_state` (worker-owned, cascades from `sources`).

### 4.2 Immutability

`editions` and `item_versions` are never updated. The only updates to a
frozen edition are the three documented retention edges
(`edition_cuts.item_version_id`, `edition_cuts.source_id`,
`profile_item_seen.first_edition_id`), all `ON DELETE SET NULL` — the pointer
can be lost, `user_id` cannot.

### 4.3 Retention: every append-only table has a stated policy

Owned by `backend/app/core/retention.py` (the registry) and run as a
`retention` job.

| Table | Policy |
|---|---|
| `item_versions` | prune when no edition references it; **never the latest version of an item** |
| `edition_cuts` | prune older than the window (default 30 days) |
| `jobs` | prune terminal rows older than the dedupe window |
| `source_runs` | keep the most recent run per source |
| `worker_heartbeat` | delete stale rows |
| `audit_log` | keep (append-only, small) |
| `invites` | delete expired **unused**; used rows are kept as the audit record |
| `profile_item_seen` | keep by default; prune is opt-in insurance |
| `sessions` | delete expired/revoked |

Guard rails: the prune floor sits above the longest permitted window; the
RESTRICT FK on `edition_items` makes it *impossible* to prune anything an
edition shows; a compose that loses the race against retention retries once.

### 4.4 Derived values carry their version

`profiles.schedule_schema` / `layout_schema` are generated columns;
`item_versions` and `profile_item_seen` carry `content_hash_version` /
`canonical_url_version`. Changing a normalization rule is then a backfill
with a known scope, not a guess. `updated_at` is maintained by a
`set_updated_at()` trigger on the six mutable tables, so it can't drift.

---

## 5. Flows

### 5.1 The life of one article

```mermaid
flowchart TD
    A[plugin fetches feed] --> B[source_runs: one row per attempt]
    B --> C{content hash changed?}
    C -- no --> Z1[nothing new]
    C -- yes --> D["item_versions: NEW row\n(append-only)"]
    D --> E[compose: paper's schedule fires]
    E --> F{seen? in window? fits section?}
    F -- in --> G["edition_items row + reasons"]
    F -- out --> H["edition_cuts row or counter + reasons"]
    G --> I["profile_item_seen row\n(canonical URL stored)"]
    H --> J(edition frozen)
    I --> J
    J --> K[retention may prune pool rows later;\nSET NULL edges keep the cut record readable]
```

### 5.2 Onboarding (condensed — full version in `docs/user-flows.md` §1)

```mermaid
sequenceDiagram
    actor U as User
    participant A as api
    participant DB as Postgres
    participant W as worker

    U->>A: POST /v1/onboarding (username, paper, sources)
    A->>DB: BEGIN — users, profiles, profile_sources, sources, jobs
    A->>DB: COMMIT (one transaction)
    A-->>U: "preparing" page
    W->>DB: claims ingest_source jobs (SKIP LOCKED)
    W->>DB: items + item_versions appear
    W->>DB: claims compose_profile
    W->>DB: editions + edition_items (+ cuts) written, profile_item_seen updated
    U->>A: poll → edition ready
```

### 5.3 The daily tick (condensed — `docs/user-flows.md` §2)

The worker polls `profiles.next_compose_at` and `source_state.next_fetch_at`.
Fetch is independent of compose: a failing source writes a `source_runs`
error and the paper composes with what it has (status `partial` if degraded,
with the failure snapshot frozen into the edition).

### 5.4 Account deletion (condensed — `docs/user-flows.md` §5)

```mermaid
flowchart LR
    A[POST /v1/account] --> B[jobs: delete_account]
    B --> C["scoped DELETE per table\n(order: editions before pool,\nbecause of RESTRICT)"]
    C --> D["source_state, audit_log.actor_id\nfall away via SET NULL / CASCADE"]
    D --> E[post-condition: zero rows left for user_id]
```

---

## 6. Where to look for what

| Question | Go to |
|---|---|
| Exact DDL, current | `docs/schema.md` §3 — **generated** from the live DB by `scripts/gen_schema_doc.py`; `make schema-doc ARGS=--check` compares it (manual: no CI step runs it). Never hand-edit. |
| Why a constraint/relationship exists | `docs/data-model.md` §8 (invariants) |
| Full interaction sequences | `docs/user-flows.md` (5 flows) |
| Retention registry (code) | `backend/app/core/retention.py` |
| The one migration that builds everything | `backend/migrations/versions/20261012_1200_0001_initial_schema.py` (baseline `000000000001`; see ADR-0005) |
| Plugin contract (what fetchers return) | `docs/plugins.md` |
| Decisions that shaped this | `docs/adr/0001`–`0005` (0003 superseded by 0005) |

## 7. One-liners for the whiteboard

- "An edition is a photograph, not a window: it shows the paper as it was,
  with the weather report (source health) printed in the corner."
- "`items` are people, `item_versions` are their diary, `editions` are
  newswires that quoted them."
- "Cross-tenant access is not untested, it's *unexpressible* — the composite
  FK rejects it."
- "If it's append-only, it has a retention policy in the registry. No
  exceptions, or we say why."
