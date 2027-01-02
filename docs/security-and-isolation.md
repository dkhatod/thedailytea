---
governs: backend/app/fetch/address.py backend/app/fetch/guard.py backend/app/fetch/client.py backend/app/fetch/render.py backend/app/fetch/scope.py pyproject.toml
verified: 2027-01-01
---

# Security and isolation

Because The Daily Tea fetches arbitrary user-supplied URLs and loads operator-installed source plugins, security relies on hard transport, import, proxy, and query boundaries rather than trusting URLs or plugin code.

For auth cookies, password hashing, CSRF headers, and API error formats, see [auth and API](auth-and-api.md) and [API errors](api-errors.md). For plugin manifest rules and `ctx.http`, see [plugins](plugins.md).

## Boundary map

```mermaid
flowchart LR
    B["Browser"] --> SK["SvelteKit proxy<br/>(Origin + httpOnly cookie)"]
    SK -->|internal only, no CORS| API["FastAPI<br/>(require_same_origin, user_id scope)"]
    API --> REPO["Repositories<br/>(foreign resource → 404)"]
    P["Plugins<br/>(thedailytea_sdk.sdk only)"] --> HTTP["ctx.http / ctx.render"]
    HTTP --> G["Fetch guard<br/>(DNS pin + 5 MiB + 5 redirects)"]
    G --> NET["Public Internet only"]
```

## Outbound fetch security (SSRF and DNS rebinding)

A pre-flight regex on a URL is vulnerable to TOCTOU DNS rebinding (a hostname resolving to a public IP during validation and a loopback or metadata IP when the socket opens). `backend/app/fetch/` closes that gap at the transport layer:

- **Address validation (`fetch/address.py`):** Every resolved address must satisfy `ip.is_global and not ip.is_multicast`, after unwrapping IPv4-mapped IPv6 addresses. Private, loopback, link-local, and cloud metadata ranges (`169.254.169.254`) are rejected with `BlockedDestinationError`.
- **Socket-level IP pinning (`fetch/guard.py::PinnedNetworkBackend`):** Resolves once, validates every returned address, and opens the TCP connection directly to the validated IP.
- **Redirects and body caps (`fetch/guard.py::GuardedTransport`):** Every redirect hop re-enters `_check` (`MAX_REDIRECTS = 5`). Response bodies stream under a hard cap (`DEFAULT_MAX_BYTES = 5 MiB`, `ResponseTooLargeError`) and timeout (`DEFAULT_TIMEOUT_S = 10.0 s`).
- **Browser-render interception (`fetch/stealth.py::_page_setup`, `fetch/render.py::RenderService`):** When a plugin uses Scrapling/Playwright, every browser route is intercepted via `page.route("**/*", handler)` and aborted if `_check_public` (`fetch/render.py::_check_public`) fails. Both the entry URL and `final_url` are validated through `RenderService._check`.
- **Per-host rate budget:** Token bucket `HOST_BURST = 8`, `HOST_RATE_PER_S = 32`, `HOST_CONCURRENCY = 16`. Deferred requests return `429` with `Retry-After` and `X-Tea-Host-Budget: deferred`.

Proof tests: `backend/tests/test_fetch_ssrf.py`.

## Fetch policy: stealth default vs. safe opt-out

- **Default (`stealth`):** Uses browser-like headers and the guarded stealth client. It may bypass `robots.txt` and attempt `solve_cloudflare=True` on declared `render=true` plugin paths, stealth recipes, and stealth discovery.
- **Opt-out (`safe`):** Per-account setting (`PUT /v1/me/fetch-policy` with `{"mode":"safe"}`) that restores an honest `User-Agent`, enforces `robots.txt` (returning synthetic `403` with `X-Tea-Fetch-Policy: robots-disallowed`), applies `Crawl-delay` pacing, and disables `ctx.render` and Cloudflare solving.
- **Unchanged in both modes:** SSRF protection, DNS pinning, redirect limits, body caps, timeouts, and per-host budgets remain hard. Neither mode bypasses authentication, paywalls, or logins.
- **Provisional API exemption (`fetch/scope.py`):** Canonical `https` endpoints for Spotify OAuth/API, MusicBrainz `ws/2/`, and ListenBrainz fresh-releases are exempt from `robots.txt` in safe mode. Arbitrary user URLs are never exempt.

## Plugin SDK and module import boundaries

Static architectural boundaries are enforced by **20 `[[tool.importlinter.contracts]]`** in `pyproject.toml` (`root_packages = ["app", "tools", "harness", "thedailytea_sdk"]`), including the seven-package DAG in [architecture](ARCHITECTURE.md#logical-packages-split-ready):

- **Plugin isolation:** `app.plugins` (the host) cannot import `app.{services,repositories,models,api,core,db,config}`; the standalone SDK `thedailytea_sdk` imports no `app`, `tools` or `harness`; plugin folders import only the SDK public modules. Network access goes exclusively through `ctx.http` (checked statically by `make ext ARGS="check"` as `direct_http`).
- **Entry-point layering:** `app.api`, `app.main`, and `app.worker` cannot directly import `repositories` or `models`; routes call services, and services call repositories.
- **Invisible dynamic edges:** `tools/test_visibility/tests/test_seam_paths.py` complements `import-linter` by scanning the visibility library for filesystem-path loading and product imports that have no `import` statement.

## Tenant isolation and browser proxy boundary

- **No CORS, internal-only API:** The browser communicates only with SvelteKit. FastAPI sits on the internal network behind the SvelteKit proxy, which forwards the `Origin` header and `httpOnly` session cookie. FastAPI re-verifies `Origin` on every state-changing request (`require_same_origin`).
- **`user_id` scoping and `404` responses:** Every repository query takes `user_id`. Accessing another reader's edition, job, paper, picture, or cut-out returns **`404`, never `403`**, so existence of foreign resources is never leaked.
- **Write-only secrets:** Plugin secret fields and instance credentials are encrypted with `SECRETS_KEY` (environment-only). API responses report only whether a secret is set.
- **No content or secret logging:** Failure details, telemetry spans, and backups omit secrets and item content.

## Honest limits

- **Plugins are operator-trusted, in-process async code.** Static import and `direct_http` checks are guardrails, not an OS or subprocess sandbox. The `fetch()` contract is shaped so subprocess isolation can be added later without breaking plugins.
- **Static checks cannot trace arbitrary dynamic imports or raw sockets.** Review third-party plugin code before placing it in `PLUGINS_DIR`.
- **Single-operator trust model:** Whoever controls the host server and `SECRETS_KEY` can read the database.
