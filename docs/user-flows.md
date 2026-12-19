---
governs: backend/app/api/v1/onboarding.py backend/app/api/v1/onboarding_shapes.py backend/app/services/onboarding.py backend/app/services/onboarding_prepare.py backend/app/services/onboarding_setup.py backend/app/services/jobs.py backend/app/core/job_keys.py backend/app/worker.py
verified: 2026-12-18
---

# User flows

**TL;DR:** how a user action moves through web, API, worker and database; §§2–3 are historical (retired 13 Nov 2026) and current publication/reading lives in [composition-engine.md](composition-engine.md).

| | |
|---|---|
| **Status** | Interaction sequences. §§2–3 are historical (retired 13 November 2026, [§13](curated-edition-design.md)); see [the engine](composition-engine.md) for publication and reading. |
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

Signup creates the account and session. Until `users.onboarded_at` is set, login
redirects into onboarding. Opening `/onboarding` **prepares** the first paper
with a GET that writes — `GET /v1/onboarding/paper`, idempotent like
`GET /v1/profiles/default` — and shows the shared source manager over it, with
the starter set already followed. The reader unticks what they do not want and
presses "Create my paper". `POST /v1/onboarding` takes that selection, unlinks
the unticked sources from this paper, marks the user onboarded and queues a
compose job in one transaction; the edition itself is built later by the
worker. The worker refreshes every source independently under the
first-edition budget, then composes the edition from whatever arrived; a source
that fails records its own failure and does not stop the edition.

`skip_setup` is a request-shape field, not a mode: `OnboardingRequest`
(`backend/app/api/v1/onboarding_shapes.py`) requires the literal `true` and
forbids unknown keys. The web client always sends it; the handler never
branches on it. Without it the request is rejected, and it changes nothing
after validation. `selection` is optional in the shape; the welcome screen
always sends `{shown, selected}` (the ids it displayed and the ticked subset).

``` mermaid
sequenceDiagram
    autonumber
    participant U  as User (browser)
    participant W  as web (SvelteKit)
    participant A  as api (FastAPI)
    participant DB as Postgres
    participant Wk as worker
    participant P  as plugin

    U->>W: Open /onboarding
    W->>A: GET /v1/onboarding/paper (prepare; a GET that writes)
    A->>DB: BEGIN; SELECT user FOR UPDATE
    A->>DB: SELECT or create first paper (My paper, curated engine, weekday 07:00 schedule in the user's timezone; an unconfigured paper is brought onto the same name and schedule, its legacy layout column left inert)
    A->>DB: INSERT 6 Substack publication starters once, if the paper never had a source
    A->>DB: reconcile 8 configured defaults idempotently while onboarded_at is null (14 total)
    A->>DB: COMMIT
    A-->>W: {profile_id, name}
    W->>A: GET /v1/profiles/{profile_id}/sources
    A-->>W: Paper sources, all pre-checked
    W->>A: GET /v1/onboarding/catalog (suggestions for the Add field; static)
    A-->>W: Starter catalog
    W->>A: GET /v1/plugins (configured-plugin cards)
    A-->>W: Loaded plugins
    W-->>U: Welcome: the source manager over the prepared paper
    U->>W: Untick sources, press Create my paper
    W->>A: POST /v1/onboarding {skip_setup: true, selection: {shown, selected}}
    A->>DB: BEGIN; SELECT user FOR UPDATE; prepare again (a no-op when setup already did)
    Note over A,DB: only while onboarded_at is null
    A->>DB: unlink (shown - selected) from this paper; sources are not archived and other papers are untouched
    A->>DB: SELECT latest compose job for the onboarding dedupe key (user, profile)
    alt job is active or succeeded
        A->>A: reuse job_id
    else no job, or it failed or is dead
        A->>DB: INSERT compose job (dedupe key: compose:{user}:{profile}:onboarding; payload: trigger manual, first_edition true; run_at now)
    end
    A->>DB: UPDATE users SET onboarded_at = COALESCE(onboarded_at, now()); COMMIT
    A-->>W: 202 (200 when the job was reused) {profile_id, job_id}
    W-->>U: 303 to /onboarding?profile=...&job=... (preparing scene)

    Wk->>DB: Claim compose job
    Note over Wk: trigger manual refreshes before composing; first_edition selects the longer refresh budget and pays for pictures
    par Per-source refresh (failure stays local)
        Wk->>P: fetch(ctx, config) for source A
        P-->>Wk: Items or typed failure
        Wk->>DB: INSERT items, item_versions, source_runs (the failure is stated on the source)
    and
        Wk->>P: fetch(ctx, config) for source B
        P-->>Wk: Items or typed failure
        Wk->>DB: INSERT items, item_versions, source_runs
    end
    Wk->>DB: Compose immutable edition: number, then date = the paper's calendar day now, then INSERT edition, edition_items, edition_cuts, profile_item_seen
    W->>A: GET /v1/jobs/{job_id} (poll)
    A-->>W: pending/running/succeeded/failed
    W->>A: GET /v1/profiles/{profile_id}/editions
    A-->>W: First edition exists
    W->>A: GET /v1/profiles/{profile_id}/sources (run rows feed the progress count)
    W-->>U: Open the first edition in the reader (/papers/{profile_id}/editions/{number})
```

**Why this matters for review.** Onboarding is two idempotent calls, not one:
`GET /v1/onboarding/paper` writes the paper, its default schedule and its 14
starter links — the 6 Substack publication starters followed once, if the paper
never had a source, and the 8 configured defaults reconciled idempotently on
every prepare while `onboarded_at` is null (a source the reader removes stays
removed); `POST /v1/onboarding` unlinks only displayed, unticked sources from
this paper, reuses an active or successful onboarding compose, queues one
otherwise, and sets `onboarded_at` in the same transaction. The onboarding
job's dedupe key carries `slot=onboarding`
(`compose:{user}:{profile}:onboarding`); its payload carries only `profile_id`,
`trigger=manual` and `first_edition=true` — the worker would parse a payload
`slot` as an ISO datetime. The first edition's pool is empty, so the worker
refreshes before composing (ADR-0009 am. 01), and the edition's date is the
paper's local calendar day at compose time, not the request time. Test the
prepare/creation split, retry idempotency, the selection bounds (a selected id
outside `shown`, or a shown id not on the paper, is a 404), user scoping, and
that a failing or slow source leaves its own run row and still lets the edition
ship. A failed compose leaves the prepared paper and its links in place and
shows the retry action; it does not strand the user.

---

## 2. Scheduled compose

The worker polls `profiles.next_compose_at`. When a paper is due, the worker
enqueues one ingest job for the paper a lead time before compose, then runs
the compose job at the slot. A slot missed while the worker was down gives one
`catchup` edition, run now, and no backfill (`docs/composition-engine.md`).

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
`docs/composition-engine.md`; decision: ADR-0044.

---

## 2a. Add a Substack, then generate now

Adding a source writes configuration only; the API never fetches. The fetch
happens in the worker: a manual press on an **empty** pool refreshes first (an
empty edition must never print), a press on a non-empty pool composes the pool
as it stands and queues a background `ingest` job for the refresh (ADR-0009
am. 01). The edition names sources whose stories or pictures are still owed in
`frozen_sources`. The compose job, its queue and the edition endpoints are
TASK-DK0003's.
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
    alt pool is empty (first edition) or first_edition job
        Wk->>P:  refresh_profile_sources: fetch each source (deadline 300 s, no grace)
        P-->>Wk: items or typed failure
        Wk->>DB: per source: INSERT items, item_versions (on change), source_runs
    else pool holds items (ADR-0009 am. 01)
        Wk->>DB: enqueue background ingest job (slot "manual")
    end
    Wk->>DB: ComposeService.compose: edition, items, cuts, seen (one tx)
    Note over Wk,DB: the background ingest job then fetches due sources, skips source_state.next_fetch_at deferrals, and its failures stay on the source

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
