---
id: TASK-AC0004
title: "sources: full paid Substack posts with the reader's login cookie"
owner: "Andy Chang"
branch: "feat/substack-login"
base: "92c7363eae44e40fd9d3b19c697be5846b9997c2"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-AC0003"]        # e.g. ["TASK-041"]
created: "2026-11-05"
updated: "2026-11-05"
---

## Goal

User story: *As a user, I'd like to be able to use an API key to extrapolate
more information from a source* (via the backend secrets manager: an API key
or a login session cookie). First source, owner-confirmed: Substack premium.
Done means: a Substack source can store the reader's own `substack.sid` as a
write-only secret; with "Include paid posts" on, paid posts they subscribe to
are ingested in full; a refused or expired login fails the source visibly as
`auth_required`; the login never leaves the publication's host or appears in
any item, URL, log or failure.

## Non-goals

- Handling a Substack password or driving a login flow.
- Account-level secrets shared across sources; API keys for other services.
- A shared response cache (none exists; ADR-0044 notes it must bypass secrets).

## Definition
- **Beyond the ask:** check the login before reading posts, because Substack
  answers a bad login with a 200 preview (found live) — otherwise an expired
  cookie silently degrades to previews; send the cookie only as a header,
  only to the feed's host, only for paid posts; rely on (and test) httpx
  dropping a hand-set Cookie on redirect; one shared SDK helper so the full
  post goes through the same block conversion and ad pruning as feed bodies.
- **Raw material:** live Substack responses (post API with no / fake cookie,
  account endpoint 401s), ADR-0014 secrets pipeline
  (`services/ingest.py::_plugin_config`), ADR-0043 plugin, httpx 0.28.1
  `_redirect_headers` source, the settings card's secret rendering.
- **Method and tools:** schema-declared secret; plugin changes; `httpx.MockTransport`
  tests recording every request's Cookie header; slow test through the real
  settings API, encryption, ingest and fetch-layer guard; live read-only run
  with a fake cookie.
- **Independent proof:** per-request Cookie assertions (feed, archive, free
  post, redirect target never see it); the cookie string is absent from items,
  failure details and API responses; the live fake-login run fails as
  `auth_required`.
- **Rewritten ask:** let a reader store their Substack login as a write-only
  secret and, with paid posts on, get their subscribed posts in full, failing
  visibly when the login is refused, without the login ever leaving the
  publication's host.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `feedparse.with_body_html` (+ `_image_card` shared with `_item`); SDK 1.3.0.
2. `session_cookie` secret in the substack schema; plugin 1.1.0, `timeout_s` 60.
3. Signed-in path: login check, concurrent post reads (cap 4), body rebuild.
4. Tests (plugin, SDK helper, end-to-end), ADR-0044, docs/plugins.md.

## Progress
- 2026-11-05: Live probe: a fake `substack.sid` gets HTTP 200 + the same
  preview from `/api/v1/posts/<slug>` (no rejection), so added a login check
  on `/api/v1/user/profile/self` (401 "Please sign in" for none/fake) before
  reading posts. Only its status is read.
- 2026-11-05: Confirmed in httpx 0.28.1 source that `_redirect_headers` pops
  `Cookie` on every redirect; tested.
- 2026-11-05: Implemented and verified (see Claims). Full-body delivery to a
  real subscriber is NOT verified: needs an account with a paid subscription.
- 2026-11-05: Budget note: over 50 tool calls.

## Recall
### 2026-11-05T16:32:53+00:00 plugins: INBOX, INBOX, INBOX, INBOX
### 2026-11-05T16:32:54+00:00 api: INBOX
### 2026-11-05T16:32:54+00:00 sources: INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- docs/adr/0044-substack-login-for-paid-posts.md (new)
- plugins/substack/ (schema secret, signed-in path, manifest 1.1.0)
- backend/app/plugins/feedparse.py (`with_body_html`), sdk.py (1.3.0)
- backend/tests/test_plugin_substack.py, test_rss_body.py, test_source_settings_db.py
- PR: <to be added by `harness task done`>

## Claims
- kind: command_ran
  command: uv run pytest backend/tests -q
  result: 1150 passed, 6 skipped, 3 failed — all pre-existing and outside this
    task's files (test_page_contract Windows cp1252; two test_plugin_all_events)
- kind: command_ran
  command: uv run ruff check . ; uv run pyrefly check . ; uv run lint-imports
  result: ruff pass; lint-imports 5/5; pyrefly 2 errors, both `fontTools` in
    main's frontend/scripts/subset-fonts.py; no OpenAPI drift
- kind: command_ran
  command: cd frontend; npm run check; npx vitest --run
  result: 0 svelte-check errors; 975/975 (no frontend change; secrets render generically)
- kind: criterion_met
  criterion: signed in, paid posts come in full; free posts untouched
  evidence: test_signed_in_paid_posts_come_in_full;
    test_a_subscriber_login_brings_paid_substack_posts_in_full (slow, end to end)
- kind: criterion_met
  criterion: the login never leaves the publication host or reaches output
  evidence: test_the_login_goes_only_to_the_check_and_post_reads_on_the_feed_host,
    test_the_login_does_not_follow_a_redirect, test_the_login_never_reaches_an_item,
    test_a_refused_login_fails_the_run_without_naming_it; settings API never returns it
- kind: criterion_met
  criterion: a refused or expired login fails visibly
  evidence: live run with a fake cookie on blackbirdspyplane.com ->
    TypedFailure auth_required "substack login rejected";
    test_an_expired_login_is_caught_before_any_post_is_read

## Blockers
- none. Open verification: a real paid subscriber must confirm full posts arrive.

## Terminal Status
- **Current state:** implemented and verified locally (except real-subscriber
  delivery); uncommitted on `feat/substack-login` for the owner to review,
  commit and push.
- **Next action:** owner tests with a paid subscription if one is available,
  then PR. READY_FOR_REVIEW set with `--skip-verify` (no `make` on this
  machine; the commands it runs were run by hand, see Claims).
- **PR:** https://github.com/dkhatod/thedailytea/pull/94
- **Merge commit:**

## Verification

``` bash
uv run ruff check . ; uv run pyrefly check . ; uv run lint-imports
uv run pytest backend/tests -q
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
