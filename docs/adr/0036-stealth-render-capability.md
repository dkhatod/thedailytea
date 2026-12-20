# ADR-0036: Stealth render capability in the shared fetch layer

- **Status:** accepted (owner, 23 November 2026, as the record of the code that ships; was: proposed)
- **Date:** 2026-10-31
- **Deciders:** dkat, agent (TASK-DK0087)
- **Related:** TASK-DK0087, docs/plugins.md §2/§6, AGENTS.md hard invariants,
  ADR-0014 (source secrets), `docs/plugins.md` (the item time axis an event needs)

## Context

Some valuable sources sit behind Cloudflare bot walls. The target that
triggered this — `allevents.in/<city>` — returns a 403 challenge page to
plain `httpx` and to a plain headless browser. Scrapling's stealth fetcher
(Camoufox-era; the 0.5 engine is patchright-based Chromium with a built-in
Cloudflare interstitial solver) gets through: a live PoC returned 200 with
614KB of server-rendered event cards.

The plugin boundary (AGENTS.md, docs/plugins.md) allows a plugin network
access only through `ctx.http`, the shared fetch client. A browser inside a
plugin would be a second network route and a boundary violation. The
capability therefore belongs in the shared fetch layer, exposed to plugins as
a new SDK member — which is a contract change this ADR records.

## Decision

We will add a worker-only render capability to the shared fetch layer:

1. `app/fetch/render.py` owns a `RenderService`. It is the only module that
   imports Scrapling. One render call performs one stealth fetch
   (`StealthyFetcher`, headless, `solve_cloudflare=True`, bounded timeout)
   and returns a `RenderedPage` — `{html, final_url, status}` — no more.
2. The plugin SDK (1.1.0) gains `ctx.render: Callable[[str], Awaitable[RenderedPage]]`
   as a fifth member of `FetchContext`. Plugins never import Scrapling.
3. `RenderService` is constructed by the worker and threaded into
   `run_ingest` / `refresh_profile_sources` the same way `http` is. The API
   process never constructs it.
4. A first-party `all_events` plugin consumes `ctx.render` for a configured
   city and yields `event@1` items (`external_id` is the site's stable
   numeric event id; payload carries `starts_at` and `location`). The type
   renders through the existing generic fallback; a dedicated frontend
   renderer is a follow-up.
5. The render budget is bounded by the plugin's manifest `timeout_s`
   (180s for `all_events`), handed to the service per call rather than
   duplicated as a module default; the verify-on-add wait is derived from the
   same manifest value. A cold render of the walled target measures ~20s with
   subresources disabled (`disable_resources`), ~5 minutes without them; no
   retry loop: a walled page is a typed `unreachable` failure on that one
   source.

## Consequences

### Positive
- Walled sources become reachable without a second network route.
- The browser lifecycle, timeout and failure typing stay in one audited
  module; plugins stay SDK-only.

### Negative
- **The SSRF guard is entry-point only.** `RenderService` rejects a
  non-http(s) scheme and a host that resolves to a private, loopback or
  link-local address, the same rule `GuardedTransport` applies. A browser then
  follows redirects on its own, so a redirect to a private address is *not*
  re-checked. That is safe today only because the URL comes from a
  schema-constrained city slug (`^[a-z0-9][a-z0-9-]*$`), never from free user
  input. A future plugin that renders a user-supplied address must add a
  redirect guard (or a proxy) first; this is a documented limitation, not a
  solved problem.
- Each render launches a browser: high memory, ~20s per call on the
  walled target. Steady-state cookie warmth across calls is not implemented
  (YAGNI for a low-frequency source).
- The single shared image (docs/ARCHITECTURE.md §5) carries the browser
  binaries for the API process too, which never uses them.
- Cloudflare's defenses and the site's terms of service are an ongoing
  arms race and a legal gray area. Breakage is expected; the paid
  AllEvents API remains the fallback path if this route fails in practice.

### Neutral
- `FetchContext` members go from four to five; `SDK_VERSION` moves to 1.1.0
  (existing manifests' `>=1.0,<2.0` range still matches).
- The manifest `capabilities` field is retired. The browser is a fetch-layer
  capability reached as `ctx.render`, not a declaration a plugin makes; nothing
  read the field, and all_events — the first plugin to need a browser — left it
  empty. See `docs/extension-seams.md`.
- `scrapling[fetchers]` becomes a backend dependency.

## Alternatives considered

- **Browser inside the plugin:** rejected — a second network route past
  `ctx.http`; violates the plugin boundary invariant.
- **Raw patchright with a hand-rolled CF wait:** rejected — Scrapling
  already ships the interstitial detection/solving machinery; the owner
  chose Scrapling explicitly.
- **AllEvents paid API (`developer.allevents.in`):** viable and legal;
  rejected for now — the owner wants the capability for future walled
  sources. Revisit if the stealth route breaks.
- **Dedicated worker image:** rejected — §5's single-image invariant is
  cheaper to break than to maintain; the cost is image size only.

## References

- Live PoC: `StealthyFetcher.fetch("https://allevents.in/blacksburg",
  solve_cloudflare=True)` → 200, 614KB (2026-10-31).
- https://scrapling.readthedocs.io/en/latest/
- docs/plugins.md §2 (interface), §6 (typed failures)
