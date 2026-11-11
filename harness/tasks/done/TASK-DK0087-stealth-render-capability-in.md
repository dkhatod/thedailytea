---
id: TASK-DK0087
title: "Stealth render capability in fetch layer + AllEvents source"
owner: "Dhruv Khatod"
branch: ""
base: "bc6346acbf273df8e4b13c9e4c0cbe6f6dc77113"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "backend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-31"
updated: "2026-10-31"
---

## Goal

<One or two sentences. What does "done" mean? Be precise enough that the
final claim can be verified against it.>

## Non-goals

<What this task deliberately does NOT touch.>

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Prove the walled target actually returns content under
  stealth before building; place the browser in the shared fetch layer (not in
  a plugin) so the plugin boundary stays intact; bound the capability
  (timeout, single browser, typed failures); record the SDK contract change
  as an ADR (gated tier: backend/app/plugins/, backend/app/fetch/).
- **Raw material:** docs/plugins.md §2/§6; AGENTS.md invariant "Plugins import
  only the plugin SDK; network only via ctx.http"; live target
  https://allevents.in/blacksburg (403 Cloudflare wall via plain httpx and
  plain headless browser; 200 with Scrapling `solve_cloudflare=True`, 614KB
  server-rendered HTML with `li[data-eid]` event cards).
- **Method and tools:** Scrapling 0.5 `StealthyFetcher` (patchright-based
  Chromium + built-in Cloudflare interstitial solver) imported only from
  `app/fetch/render.py`; new SDK member `ctx.render` (SDK 1.1.0); first-party
  `all_events` plugin parsing the DOM with stdlib `html.parser`; PoC verified
  in a scratch venv; uv + pytest + make verify-fast.
- **Independent proof:** `make verify-fast` (ruff, pyrefly, import-linter,
  tests, svelte-check, scrub); plugin test that feeds captured allevents HTML
  and yields the expected event items; live PoC fetch (200, 1919 "event"
  occurrences) recorded in Progress.
- **Rewritten ask:** Add a worker-only stealth render capability to the shared
  fetch layer (Scrapling), expose it to plugins as `ctx.render`, add a
  first-party `all_events` plugin that yields `event@1` items for a configured
  city, and draft the ADR for the SDK contract change.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. ADR 0036: stealth render capability in the shared fetch layer.
2. SDK 1.1.0: `RenderedPage` + `FetchContext.render`; update member-set test.
3. `app/fetch/render.py`: RenderService wrapping StealthyFetcher (headless,
   solve_cloudflare, bounded timeout); thread through run_ingest/refresh/worker.
4. `plugins/all_events/`: manifest, config schema (city), DOM parser,
   `event@1` items (title, url, data-eid, starts_at, location).
5. Root pyproject: `scrapling[fetchers]`; Dockerfile: browser install layer;
   docs/plugins.md §2: document `ctx.render`.
6. Tests: render service (fake fetcher), plugin parser (captured HTML),
   ingest wiring; `make verify-fast`.

## Progress
- 2026-10-31: Completed. Docker multi-stage fix (runtime-stage apt deps), disable_resources speedup (~20s walled render), 19s container E2E, verify-fast + verify-full green (one onboarding e2e flake under full-suite load passed on two re-runs; no code changed since), 2 captures. Gate evidence: make verify-full on the final revision -> fast gates pass, slow tests 369 passed, vitest 951 passed, playwright 363/364 with 1 flake re-passed; docker build + in-container walled render 200/104 cards/19s.
- 2026-10-31: PoC in scratch venv. Plain httpx and plain headless browser:
  403 Cloudflare wall. Scrapling `StealthyFetcher.fetch(url,
  solve_cloudflare=True)`: 200, 614KB, events present. Steady-state render
  85-115s (browser launch + interstitial solve per call) — plugin timeout_s
  set to 180 as outer budget. Decision (owner): Scrapling over raw patchright;
  build the capability even though AllEvents-specific data could come from a
  paid API. Docker: browser must live in the runtime stage's /opt/ms-playwright
  (a fresh FROM does not inherit the build stage's apt libraries) and with
  disable_resources a cold walled render in the container takes ~20s, not
  minutes (subresource-free page loads also speed the CF solve).
  Note: Scrapling 0.5's stealth engine is patchright-based Chromium
  (`stealth_chrome`), not Camoufox; the Cloudflare-solve infra is the part we
  use.

## Recall
### 2026-10-31T20:57:15+00:00 plugins: INBOX
### 2026-10-31T20:57:35+00:00 fetch: none
### 2026-10-31T20:57:35+00:00 deployment: INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- docs/adr/0036-stealth-render-capability.md (proposed)
- backend/app/fetch/render.py (RenderService, the only Scrapling import)
- backend/app/plugins/sdk.py (SDK 1.1.0: RenderedPage + FetchContext.render)
- plugins/all_events/ (manifest, config schema, DOM parser)
- backend/tests/fixtures/all_events/listing.html (captured live render)
- backend/tests/test_fetch_render.py, backend/tests/test_plugin_all_events.py

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass (ruff, pyrefly 0 errors, import-linter, 1060 backend+harness tests, svelte-check 0 errors)
- kind: command_ran
  command: docker build -f backend/Dockerfile (arm64) + container render smoke
  result: pass (image builds; non-root render of https://example.com 200)
- kind: criterion_met
  criterion: A walled source is reachable through the shared fetch layer
  evidence: in-container RenderService.render("https://allevents.in/blacksburg") -> 200, 613744 bytes, 104 event cards, ~19s
- kind: criterion_met
  criterion: Plugins stay SDK-only; the browser lives in the fetch layer
  evidence: import-linter "Plugins import only the plugin SDK" passes; scrapling imported only in app/fetch/render.py
- kind: file_exists
  path: docs/adr/0036-stealth-render-capability.md

## Blockers
- none. Note: a walled render is slow-ish (~20s cold) and Cloudflare may
  re-wall or the card DOM may drift; both surface as typed failures on the
  one source, not worker crashes. The paid AllEvents API remains the fallback
  if the stealth route degrades (ADR-0036).

## Terminal Status
- **Current state:** Implemented and verified. verify-fast green; Docker image
  builds and renders a walled page end-to-end as the non-root worker user.
- **Next action:** Gate to READY_FOR_REVIEW with --full (Docker touched), then
  PR. Human: merge the ADR-0036 decision.
- **PR:** https://github.com/dkhatod/thedailytea/pull/91
- **Merge commit:** (pending)

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
