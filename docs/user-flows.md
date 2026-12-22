---
governs: backend/app/api/v1/onboarding.py backend/app/api/v1/onboarding_shapes.py backend/app/services/onboarding.py backend/app/services/onboarding_prepare.py backend/app/services/onboarding_setup.py backend/app/services/jobs.py backend/app/core/job_keys.py backend/app/worker.py
verified: 2026-12-22
---

# User flows

**TL;DR:** how a user action moves through web, API, worker and database; publication and reading live in [composition-engine.md](composition-engine.md).

| | |
|---|---|
| **Status** | Interaction sequences. Publication and reading live in [the engine](composition-engine.md). |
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
    Wk->>DB: Compose immutable edition: number, then date = the paper's calendar day now, then INSERT edition, edition_items, edition_cuts, plans and wire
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
removed); each call captures one UTC instant from `app.services.clock` for the
schedule restore (`services/onboarding_repair.py::restore_default_paper_schedule`),
next slot and compose enqueue ([Time and the press clock](composition-engine.md#time-and-the-press-clock));
`POST /v1/onboarding` unlinks only displayed, unticked sources from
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

## 2a. Add a Substack, then generate now

Adding a source writes configuration only; the API never fetches. The fetch
happens in the worker: a manual press on an **empty** pool refreshes first (an
empty edition must never print), a press on a non-empty pool composes the pool
as it stands and queues a background `ingest` job for the refresh (ADR-0009
am. 01). The edition names sources whose stories or pictures are still owed in
`source_snapshot`. The compose job, its queue and the edition endpoints are
TASK-DK0003's. `work_tick` resolves one UTC instant (`app.services.clock`) and
reads one `SchedulerPolicy` (`app.core.scheduler_policy`) per tick; scheduled
slots, catch-up grace and `next_compose_at` are in
[Time and the press clock](composition-engine.md#time-and-the-press-clock).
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
    A->>DB: get-or-create default paper; INSERT/revive sources; INSERT paper_sources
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
    Wk->>DB: ComposeService.compose: edition, items, cuts, plans, wire (one tx)
    Note over Wk,DB: the background ingest job then fetches due sources, skips source_state.next_fetch_at deferrals, and its failures stay on the source

    B->>W:  GET /home?job=<id>
    W->>A:  GET /v1/jobs/{id}, GET /v1/profiles/{id}/editions
    A-->>W: succeeded + newest edition
    B->>W:  GET /papers/{id}/editions/{number} (the "Read it" link)
```

---

## 4. Admin content read

Admins can read any user's content through scoped admin routes. The baseline
has no `audit_log` table; ordinary and admin user-route reads are not logged
this way.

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
    A->>DB: SELECT papers WHERE user_id = {id}
    A-->>W: JSON
    W-->>Adm: rendered list
```

**Why this matters for review.** This is the scoped admin path. Direct
database access by the operator is documented plainly and is not covered by
any application log.

---

## 5. Account deletion

Deletion is an explicit ordered erase. It removes editions before pool rows, because of
the `RESTRICT` rule on `edition_items`.

``` mermaid
sequenceDiagram
    autonumber
    participant U  as User (browser)
    participant A  as api (FastAPI)
    participant DB as Postgres
    participant Wk as worker

    U->>A: delete account (ordered erase service; no anonymous keepsake)
    A->>DB: BEGIN
    A->>DB: DELETE notes, marks, note_sources, highlights, reads, clearings
    A->>DB: DELETE qualification_matches, qualifications, publication_requests
    A->>DB: DELETE edition_cuts, edition_items, page_plans, wire, editions
    A->>DB: DELETE paper_sources, paper_sections, papers
    A->>DB: DELETE source_state, source_runs, recipes, connections, states
    A->>DB: DELETE item_versions, items, sources, jobs, prefs, sessions
    A->>DB: DELETE users
    A->>DB: COMMIT
```

**Why this matters for review.** The order matters. A naive delete of items
first would fail against `edition_items.item_version_id RESTRICT`.
`app.services.account_erase.ERASE_ORDER` owns the order; `account_export`
exports the decided packet scope without secrets or other accounts.

---

## 6. How to use this file

- **New team members.** Read this after `docs/ARCHITECTURE.md`. It shows how
  the parts move.
- **Frontend devs.** Flows 1 and 2a are the ones you implement against. The
  diagrams show exactly what the API returns and when.
- **Backend devs.** Flows 1, 2a, 4 and 5 show the transactions. Any change to
  those transactions needs a matching test.
- **Agents.** When a task touches an endpoint or a job, find the flow here
  first. It tells you which tables change and in what order.
