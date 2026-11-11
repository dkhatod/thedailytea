---
id: TASK-DK0065
title: "Faster settings: pointerdown open + direct save"
owner: "Dhruv Khatod"
branch: "perf/source-settings-open"
base: "b558b979471de898a0188607f196ecd35df87065"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-24"
updated: "2026-10-31"
---

## Goal

The settings card opens on `click` and waits for a fresh BFF read (~87 ms
measured after TASK-DK0064), and a save round-trips GET + PUT (~2 cloud
round-trips) even though the browser already holds the complete config. Done
means: (1) the card opens on `pointerdown`, with a hover-intent prefetch
whose result is cached so a click after hover opens instantly, keyboard open
unchanged; (2) a JavaScript save issues only the PUT — the BFF read is
skipped because the client sends the whole non-secret config and the backend
`apply_update` remains the validation boundary; the no-JS form path keeps the
server-authoritative read-merge. Final user decision: no loading shell,
size transition, or opening animation. Wait for complete settings, then show
the real card; retain the prefetch, pointerdown and direct-save improvements.

## Non-goals

- No localStorage/IndexedDB persistence of settings (module cache only;
  server-rendered open path untouched).
- No optimistic toggles, no change to the backend PUT contract or
  `apply_update`, no OpenAPI regeneration.
- No change to the card's controls, internal mode-change motion, or save-result flow.

## Definition
- **Beyond the ask:** "Faster open" is really three events: hover (intent),
  press (pointerdown), release (click). A professional opens on press, not
  release, prefetches on intent, and never blocks the click on a fetch that
  hover already finished — with a short TTL cache invalidated on save, a
  `detail === 0` (keyboard) click fallback so the link still works without a
  pointer, and hover-prefetch gated to real hover media so touch and trackpad
  fly-overs don't spam the pooler. For save: the client's `config_json`
  branch of `updateFromForm` already carries the whole non-secret config;
  the GET exists only for the no-JS merge, so the JS save can PUT directly.
  The backend `apply_update` (schema validation, read-only vs stored,
  secret-in-config rejection) is the trust boundary — a direct PUT adds no
  new trust, since the same endpoint already accepts any client's valid
  config.
- **Raw material:** `+page.svelte:32-52` (openSettings: click → preventDefault
  → fetch → shallow goto with state); `HomeOverview.svelte:141-156` (gear
  link, `onclick={onsettings}`); `+page.server.ts:104-152` (save action:
  apiFetch GET → updateFromForm → apiFetch PUT); `schemaForm.ts:147-187`
  (updateFromForm: `config_json` wins when present and differs from
  `original_json`; secrets from `secret.<name>` / `clear.<name>`);
  `SourceSettingsCard.svelte:128-135` (enhance sets `config_json =
  pretty(config)`, `original_json = ''`); `app/core/sources/settings.py:94`
  (apply_update validation rules); invariants: no-JS form must keep working
  (native form posts controls, JSON-only fields survive via server-stored
  base), secrets write-only, `docs/auth-and-api.md` BFF conventions,
  progressive enhancement.
- **Method and tools:** TDD. Pure modules first, each with a failing
  vitest test: `src/lib/settings/prefetch.ts` (in-flight dedupe, TTL,
  per-source invalidate) and a `directUpdateFromForm`-style extractor in
  `schemaForm.ts` (JSON branch + `secret.*`/`clear.*` scan, no schema or
  stored config needed). Then wire: pointerdown/pointerenter handlers in
  `HomeOverview.svelte`, open-from-cache in `+page.svelte`, save branch in
  `+page.server.ts`. Playwright: hover-then-open, pointerdown open, keyboard
  open, JS save issues no settings GET, no-JS save unchanged. `make
  verify-fast` plus the settings e2e file as the gates.
- **Independent proof:** (1) vitest units pin TTL/dedupe/invalidate and the
  direct-update parsing (no GET possible: pure function returns the PUT body);
  (2) action-level Vitest spies assert one PUT and zero preliminary GETs for
  enhanced saves; native-form browser tests retain read-merge behavior;
  (3) Playwright asserts the card opens from hover+press and from keyboard
  Enter; (4) existing settings e2e (smoke subset) passes unchanged.
- **Rewritten ask:** Make the settings card respond to press, not release —
  prefetching on hover intent into a short-lived cache — and make a
  JavaScript save send the whole config straight to the validated PUT, with
  the no-JS read-merge path and every existing e2e behaviour preserved.

### Loading-shell experiment removed (2026-10-24)
The user initially approved a 6 px / 180 ms entrance with a loading shell.
After trying it, they disliked the height change as fields arrived and explicitly
selected “Remove it entirely.” Restored `SettingsPopup.svelte` and
`settingsMotion.ts` exactly to HEAD. No opening/loading animation remains.
A controlled-response e2e now asserts there is no dialog while the read is
pending and no entrance animation when the complete card appears.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `prefetch.ts` + vitest: per-source cache (TTL 60 s), in-flight dedupe,
   `invalidate(id)`, abortable; hover-eligible gate `(hover: hover)`.
2. `schemaForm.ts` + vitest: extract the JSON-branch update builder
   (config from `config_json`, secrets from `secret.*`/`clear.*`), callable
   without fields/stored config; `updateFromForm` delegates.
3. `+page.server.ts`: save action branches — direct PUT when the client sent
   a changed `config_json`, else the current GET + merge.
4. `HomeOverview.svelte` + `+page.svelte`: open on `pointerdown` (button 0,
   no modifiers), `detail === 0` click stays the keyboard path, hover-intent
   prefetch (120 ms dwell) feeding the open, cache invalidated on save.
5. Playwright: hover-prefetch → instant open; pointerdown open; keyboard
   open; JS save = PUT only; no-JS save unchanged. `make verify-fast`,
   settings e2e, captures, gate.

## Progress
- 2026-10-24: User requested review after repeated failed diagnostics/edits.
  Confirmed pointer-click default navigation with a new failing route-read assertion;
  prevented it, repaired commented-out hover click, replaced latency-dependent abort
  test, and corrected cache lifetime/cancellation races plus secret replacement
  precedence. Full gate passed (941 Python/harness, 488 Vitest, 161 Chromium e2e).
  Added four action error/redirect cases afterward; focused action tests 7/7.
- 2026-10-24: Implemented the user-approved animated shell, then removed it on
  explicit user feedback: height changes were more annoying than the wait.
  Chromium shell tests passed; WebKit revealed a separate post-save Tab-focus
  assertion failure. It persists with both popup/motion files restored to HEAD.
  Diagnosed WebKit focus afterward: document.hasFocus() was false because Tab
  moved to browser chrome, not the paper behind the modal. Corrected the oracle
  to permit browser chrome, reject focused background content, and require
  Shift+Tab to return to the modal. WebKit settings suite now passes 19/19.
  This explicit review/extension supersedes the original tool-call budget;
  do not reintroduce placeholders or opening motion without new user approval.

## Recall
### 2026-10-24T03:15:13+00:00 frontend: RULE-009, INBOX, INBOX, INBOX, INBOX
### 2026-10-24T03:46:29+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/settings/prefetch.ts` and `.test.ts`: warm reuse, TTL,
  deduplication, navigation/save invalidation and cancellation ownership.
- `frontend/src/routes/home/page.server.test.ts`: seven direct/native action checks.
- `frontend/src/routes/home/settings.e2e.ts`: open/abort/no-shell regressions.
- Local command evidence: `/tmp/tdt-final-full.log`, `/tmp/tdt-final-webkit.log`.
- Memory captures: a65a9cfd-1f84-4e53-951d-4e2956687732,
  8dc198f5-b531-4f48-9cd7-a2b63140f430, ed5c8999-8b9b-4f9d-8307-12978870057f,
  75c95024-e485-4a0e-9f92-60161b502b3f, 36602fbf-fdaa-47e5-992c-4c620dda2f49.

## Claims
- kind: command_ran
  command: make verify-full
  result: pass (941 Python/harness passed, 6 skipped; 492 Vitest; 162 Chromium e2e)
- kind: command_ran
  command: cd frontend && npx playwright test src/routes/home/settings.e2e.ts --browser=webkit
  result: pass (19/19, including corrected browser-chrome focus oracle)
- kind: criterion_met
  criterion: no loading shell or opening/resize animation
  evidence: popup and motion files match HEAD; controlled-response no-shell e2e passes
- kind: criterion_met
  criterion: enhanced saves skip the BFF GET and preserve secret replacement semantics
  evidence: page.server.test.ts and schemaForm.test.ts
- kind: criterion_met
  criterion: hover/press share a read; release does not cause a full navigation
  evidence: prefetch.test.ts and settings.e2e.ts route-read/focus/scroll checks

## Blockers
- none

## Terminal Status
- **Current state:** Implementation and review fixes verified. Loading-shell
  experiment removed at user request. Ready for gated review.
- **Next action:** User review of the faster, non-animated open/save flow. Manual
  Firefox check remains necessary; this environment cannot launch Playwright Firefox.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:** Not merged.

## Verification

``` bash
make verify-full
cd frontend && npx playwright test src/routes/home/settings.e2e.ts --browser=webkit
```

Svelte autofixer: no issues for the route and restored popup. HomeOverview retains
its pre-existing draft-restoration effect advisory. Active LSP reports no current
errors, with four checks unconfirmed; compiler/production-suite evidence is above.
Docker boot and OpenAPI drift are CI checks, not executed by the local full target.
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
