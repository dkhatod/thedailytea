# ADR-0009: Substack sources, the fetch layer, ingest, and refresh-before-compose

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed; "a Substack is an `rss` source" is superseded by
  ADR-0043 (Substack has its own `substack` plugin). The fetch layer, ingest
  and refresh-before-compose decisions stand.
- **Date:** 2026-10-12
- **Deciders:** achang252024S (review: team)
- **Related:** TASK-AS0001, TASK-DK0003, docs/plugins.md §2-6,
  docs/composition-engine.md, docs/auth-and-api.md §4, ADR-0007

## Context

Two MVP stories: "add a Substack creator so their posts appear in my paper"
and "trigger generation manually so I get an immediate paper". TASK-DK0003
owns composition, the job queue, `POST /v1/profiles/{id}/editions`,
`GET /v1/jobs/{id}` and the edition reads; it excludes ingest and the reader
UI. Before this change nothing fetched: the RSS plugin was a stub, the fetch
layer was empty, and there was no way to add a source. The change touches the
gated `plugins/`, `fetch/`, `repositories/` and API seams. No schema change.

## Decision

1. **A Substack is an `rss` source.** `POST /v1/sources/substack` accepts a
   handle, a `*.substack.com` host, or a URL (custom domains too), normalizes it
   to `https://<host>/feed`, and creates — or un-archives — one `rss` source
   tagged `substack`, linked to the paper under an alias derived from the name
   (`demo`, then `demo-2` on collision). No Substack-specific plugin.
2. **The API never fetches.** Adding a source writes configuration only.
3. **Refresh before a manual compose.** `app.services.refresh.
   refresh_profile_sources` ingests every enabled, unmuted source of a paper
   concurrently, one transaction per source, and stops at a deadline (20 s).
   The worker's `work_tick` (from TASK-DK0003) calls it for each claimed
   compose job before `ComposeService.compose`, after committing the claim
   and its read, so no transaction is held open across the fetch. A source
   over the deadline is cancelled and the compose uses what the pool holds
   (composition §1: compose does not wait). When the scheduler lands it
   should switch scheduled slots to lead-time ingest and keep this for
   `manual` only.
4. **Ingest fails small** (`app.services.ingest.run_ingest`). Plugin
   exceptions, timeouts and transport errors become a typed failure on the
   `source_runs` row and a health change (`degraded` after 1-2 consecutive
   failures, `failed` from 3). The host maps `httpx` errors to `timeout` /
   `unreachable`, so plugins import nothing but the SDK.
5. **Versions append on change only**, using the existing
   `app.composition.versions` rule, with `content_hash_version = 1`.
6. **Canonical URL v1** is written at ingest (`app.core.sources.canonical`):
   lowercase scheme and host, drop default port, fragment, `utm_*` and common
   click IDs, strip a trailing slash; `canonical_url_version = 1`.
7. **Shared fetch layer v1** (`app.fetch`): 10 s timeout, 5 MB cap on the
   *decoded* body, at most 5 redirects, and an SSRF guard that resolves the
   host on every hop and rejects any non-global address.
8. **RSS parsing** uses the standard library and refuses documents that
   declare entities. No new dependency.
9. **Stand-ins**, marked `STAND-IN` in code: `GET /v1/profiles/default`
   (get-or-create the user's first paper) until onboarding creates papers. Its
   schedule is weekdays 07:00 in the user's own timezone, the format
   `compute_next_compose_at` reads, so edition dates are the user's.
10. **Worker fixes made while integrating DK0003:** the job payload (`jsonb`)
   is read as the dict psycopg returns, not passed to `json.loads` (every job
   failed `bad_payload`); `work_tick` runs on `app.db.event_loop_factory()`
   so the worker works on Windows.

## Consequences

### Positive
- A user can follow a Substack and get its posts in an edition made on
  demand. Verified with the real worker process and the live astralcodexten
  feed: "generate now" → 20 posts fetched → edition No. 1 with 5 items.
- The scheduler story can reuse `run_ingest` for lead-time ingest.

### Negative
- DNS-rebinding window: the guard resolves, then the connection resolves
  again. Pinning the checked address needs a custom connection pool.
- No per-host rate limit, retry or response cache in the fetch layer yet; no
  conditional GET, because the SDK cannot let a plugin write `ctx.state`
  (an SDK change needs its own ADR).
- A `GET` that creates a row (`/v1/profiles/default`) is a stand-in shape.
- Two authenticated-route dependencies exist: `api.deps.current_user` (this
  ADR) and `require_user` in `api/v1/editions.py` (DK0003). They behave the
  same; merging them is a small follow-up.
- "Generate now" waits for the fetch (up to 20 s) inside the job, so the
  worker handles one paper's fetch at a time.

## Alternatives considered

- **Ingest jobs queued at "generate" time, compose released when they finish:**
  needs job-kind and payload decisions inside DK0003's queue; the in-job
  refresh keeps the two tasks independent.
- **Fetch when the source is added:** the API would fetch from the internet
  (ARCHITECTURE.md §5 forbids it).
- **A dedicated Substack plugin:** nothing Substack-specific is needed beyond
  the feed URL.
- **defusedxml:** a new dependency; the stdlib parser plus the explicit
  entity refusal covers the known XML attacks here.

## References

- `backend/app/services/{sources,ingest,refresh,papers}.py`, `backend/app/fetch/`
- `plugins/rss/`
- `backend/tests/test_substack_db.py` (slow), `test_fetch.py`, `test_plugin_rss.py`,
  `test_sources_rules.py`
