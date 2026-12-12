# User flows

> **Partly expired (13 November 2026).** These sections describe the previous composition
> direction and are kept only until the code changes: §2 scheduled compose and §3 reading
> an edition. See `docs/curated-edition-design.md` §13.

| | |
|---|---|
| **Status** | Interaction sequences. §§2–3 are historical; see [the engine](composition-engine.md) for publication and reading. |
| **Audience** | New team members, frontend devs, integration testers. |
| **Role** | Shows how a user action moves through web, api, worker, and DB. |

Each flow is a sequence diagram. Actors are:

- **User (browser)** — the person.
- **web (SvelteKit)** — serves pages and proxies calls.
- **api (FastAPI)** — auth, CRUD, enqueue.
- **worker** — background jobs. No HTTP surface.
- **plugin** — code the worker loads.
- **Postgres** — data, job queue, sessions.

The schema these flows touch is in `docs/schema.md`. The invariants are in
`docs/data-model.md`.

---

## 1. Signup and onboarding

Signup creates the account and session. An un-onboarded user reaches the
onboarding page, where they can preview and confirm a shared default starter
set. One onboarding transaction creates that user's paper and source links,
marks the user onboarded, and queues a compose. The worker refreshes sources
independently, then composes an edition even when one or more sources fail.

``` mermaid
sequenceDiagram
    autonumber
    participant U  as User (browser)
    participant W  as web (SvelteKit)
    participant A  as api (FastAPI)
    participant DB as Postgres
    participant Wk as worker
    participant P  as RSS plugin

    U->>W: Open /onboarding
    W->>A: GET /v1/onboarding/catalog
    A-->>W: Starter sources
    W-->>U: Preview default paper and ask for confirmation
    U->>W: Confirm create my paper
    W->>A: POST /v1/onboarding {skip_setup: true}
    A->>DB: BEGIN; lock user
    A->>DB: INSERT/SELECT profiles (front_page, default schedule)
    A->>DB: INSERT sources and profile_sources (user-owned)
    A->>DB: INSERT compose job; UPDATE users.onboarded_at
    A->>DB: COMMIT
    A-->>W: 202 {profile_id, job_id}
    W-->>U: Preparing your first paper

    Wk->>DB: Claim compose job
    par Per-source refresh (failure stays local)
        Wk->>P: Fetch source A
        P-->>Wk: Items or typed failure
        Wk->>DB: Store items and source run state
    and
        Wk->>P: Fetch source B
        P-->>Wk: Items or typed failure
        Wk->>DB: Store items and source run state
    end
    Wk->>DB: Compose immutable edition with available items
    W->>A: GET /v1/jobs/{job_id} (poll)
    A-->>W: pending/running/succeeded/failed
    W->>A: GET /v1/profiles/{profile_id}/editions
    A-->>W: First edition exists
    W-->>U: Open the first edition in the reader (/papers/{profile_id}/editions/{number})
```

**Why this matters for review.** Onboarding writes the profile, links normal
source records, enqueues a job, and sets `onboarded_at` in one transaction.
Test that transaction, retry idempotency, user scoping, and partial-source
failure behavior. A failed compose must not leave onboarding half-written.

---

## 2. Scheduled compose

The worker polls `profiles.next_compose_at`. When a paper is due, the worker
enqueues one ingest job for the paper a lead time before compose, then runs
the compose job at the slot. A slot missed while the worker was down gives one
`catchup` edition, run now, and no backfill (docs/composition.md §7).

``` mermaid
sequenceDiagram
    autonumber
    participant Wk as worker (scheduler tick)
    participant DB as Postgres
    participant P  as plugin
    participant N  as Internet

    Wk->>DB: SELECT profiles WHERE next_compose_at - lead <= now() (live, FOR UPDATE SKIP LOCKED)
    loop per due profile
        Wk->>DB: INSERT jobs (ingest, run_at = slot - lead, dedupe per slot)
        Wk->>DB: INSERT jobs (compose, run_at = slot, dedupe per slot)
        Wk->>DB: UPDATE profiles.next_compose_at = next slot
    end

    loop per source of the ingest job (concurrent, under a deadline)
        Wk->>DB: claim ingest (skip sources fresh inside the lead window)
        Wk->>P:  fetch(ctx, config)
        P->>N:  HTTP GET (via shared fetch layer)
        N-->>P: response
        P-->>Wk: items or typed failure
        Wk->>DB: INSERT items, item_versions, source_runs
    end

    Wk->>DB: claim compose (at the slot)
    Wk->>DB: SELECT latest version per candidate
    Wk->>Wk: composer (pure)
    Wk->>DB: BEGIN
    Wk->>DB: INSERT edition, edition_items, edition_cuts, profile_item_seen
    Wk->>DB: COMMIT
```

**Why this matters for review.** The compose job **does not wait** for fresh
ingest. A slow source degrades its own slot. The edition still ships. This is
the "fail small" principle, made concrete.

**When the paper is late or missing**, the home page says why. SvelteKit reads
`GET /v1/profiles/{id}/status` and shows at most one message: the press is
stopped, the paper cannot be printed (with a reference), this edition failed
(with the next slot and a link to generate now), or the paper is running late.
A catch-up edition carries a "Late edition" note. Codes and precedence:
docs/composition.md §5; decision: ADR-0044.

---

## 2a. Add a Substack, then generate now

Adding a source writes configuration only; the API never fetches. The fetch
happens in the worker when the user asks for an edition. See ADR-0009. The
compose job, its queue and the edition endpoints are TASK-DK0003's.
On Sources, the settings card remains interactive without JavaScript. Its native
form posts changes for server validation.

``` mermaid
sequenceDiagram
    autonumber
    participant B  as Browser
    participant W  as SvelteKit (/home)
    participant A  as FastAPI
    participant DB as Postgres
    participant Wk as worker
    participant P  as rss plugin

    B->>W:  POST ?/addSubstack {handle}
    W->>A:  POST /v1/sources/substack (session cookie, Origin)
    A->>DB: get-or-create default paper; INSERT/revive sources; INSERT profile_sources
    A-->>W: 201 {source_id, alias, feed_url, created}

    B->>W:  POST ?/generate
    W->>A:  POST /v1/profiles/{id}/editions
    A->>DB: INSERT jobs (compose, dedupe per paper + slot)
    A-->>W: 202 {job_id}
    W-->>B: 303 /home?job=<id> (meta refresh while pending)

    Wk->>DB: claim compose job
    Wk->>P:  refresh_profile_sources: fetch each source (deadline 20 s)
    P-->>Wk: items or typed failure
    Wk->>DB: per source: INSERT items, item_versions (on change), source_runs
    Wk->>DB: ComposeService.compose: edition, items, cuts, seen (one tx)

    B->>W:  GET /home?job=<id>
    W->>A:  GET /v1/jobs/{id}, GET /v1/profiles/{id}/editions
    A-->>W: succeeded + newest edition
    B->>W:  GET /papers/{id}/editions/{number} (the "Read it" link)
```

---

## 3. Reading an edition

Reads only touch `editions` and its rows. The reading path never queries the
pool. This is deliberate: retention can prune the pool without changing what a
user sees.

``` mermaid
sequenceDiagram
    autonumber
    participant U  as User (browser)
    participant W  as web (SvelteKit)
    participant A  as api (FastAPI)
    participant DB as Postgres

    U->>W: GET /papers/{slug}/editions/{n}
    W->>A: GET /v1/profiles/{id}/editions/{n}
    A->>DB: SELECT edition
    A->>DB: SELECT edition_items JOIN item_versions
    A->>DB: SELECT edition_cuts
    A-->>W: JSON
    W->>W: render from frozen layout
    W-->>U: HTML (fully readable without JS)
```

**Why this matters for review.** A past edition renders identically years
later, even if sources change, plugins update, or the pool prunes. The frozen
layout and the `RESTRICT` FK are what make that true.

### 3a. Browsing past editions

The reader's "Past editions" control opens a sidebar in place. It does not
navigate away. The reader load returns the newest page of editions (newest
first) alongside the edition, so the sidebar works without JavaScript. Each row
links to `/papers/{paper_id}/editions/{number}`. When the paper has more
editions than one page, the sidebar says it shows the newest N.

The old `/edition/{edition_id}` URL still works. It reads the edition by id,
then redirects to the canonical reader path.

``` mermaid
sequenceDiagram
    autonumber
    participant U as User (browser)
    participant W as web (SvelteKit)
    participant A as api (FastAPI)

    U->>W: GET /papers/{paper_id}/editions/{n}
    W->>A: GET /v1/profiles/{id}/editions?limit=100
    A-->>W: {items: newest first, next_cursor}
    W-->>U: reader HTML + the sidebar list
    U->>W: opens "Past editions" (in place; no navigation)
    U->>W: GET /papers/{paper_id}/editions/{m}
```

---

## 4. Admin content read

Admins can read any user's content. Every read through an admin route writes an
`audit_log` row. Ordinary user-route reads are not logged this way.

``` mermaid
sequenceDiagram
    autonumber
    participant Adm as Admin (browser)
    participant W   as web (SvelteKit)
    participant A   as api (FastAPI)
    participant DB  as Postgres

    Adm->>W: GET /admin/users/{id}/papers
    W->>A: GET /v1/admin/users/{id}/profiles
    A->>A: role check (admin)
    A->>DB: SELECT profiles WHERE user_id = {id}
    A->>DB: INSERT audit_log (actor_id, action=content_read, target_type, target_id)
    A-->>W: JSON
    W-->>Adm: rendered list
```

**Why this matters for review.** This is the visible, logged path. The
unlogged path is direct database access by the operator, which the docs state
plainly. The log does not pretend to cover that.

---

## 5. Account deletion

Deletion is an explicit job. It removes editions before pool rows, because of
the `RESTRICT` rule on `edition_items`.

``` mermaid
sequenceDiagram
    autonumber
    participant U  as User (browser)
    participant A  as api (FastAPI)
    participant DB as Postgres
    participant Wk as worker

    U->>A: DELETE /v1/me
    A->>DB: INSERT jobs (delete_account, dedupe per user)
    A-->>U: 202

    Wk->>DB: claim delete_account
    Wk->>DB: BEGIN
    Wk->>DB: DELETE editions (cascades to edition_items, edition_cuts)
    Wk->>DB: DELETE items (cascades to item_versions, profile_item_seen)
    Wk->>DB: DELETE sources, profiles
    Wk->>DB: DELETE sessions, invites
    Wk->>DB: DELETE users
    Wk->>DB: COMMIT
```

**Why this matters for review.** The order matters. A naive delete of items
first would fail against `edition_items.item_version_id RESTRICT`. The job
encodes the order.

---

## 6. How to use this file

- **New team members.** Read this after `docs/ARCHITECTURE.md`. It shows how
  the parts move.
- **Frontend devs.** Flows 1 and 3 are the ones you implement against. The
  diagrams show exactly what the API returns and when.
- **Backend devs.** Flows 1, 2, and 5 show the transactions. Any change to
  those transactions needs a matching test.
- **Agents.** When a task touches an endpoint or a job, find the flow here
  first. It tells you which tables change and in what order.
