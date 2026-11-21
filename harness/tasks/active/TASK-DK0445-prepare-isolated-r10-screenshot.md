---
id: TASK-DK0445
title: "Prepare isolated r10 screenshot infrastructure"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-20"
updated: "2026-11-20"
---

## Goal
Prepare a safely isolated r10 screenshot runner and frontend snapshot for the final review.

## Non-goals
Do not start services or browsers, touch another agent's bundles, or modify product code and existing artifacts.

## Definition
- **Assumptions and readings:** The r10 handoff and review store make CURATED_FIXTURE_DIR the bundle authority. Port 5173 belongs to the user.
- **Questions asked:** None needed; the owner specified isolation and delegated the implementation.
- **Beyond the ask:** Make misaligned runner and station inputs visible and preserve the reference gallery.
- **Raw material:** The shoot runner, frontend review store, r10 handoff, and current working tree.
- **Method and tools:** Use environment overrides, a separate source snapshot, and synthetic browser doubles.
- **Independent proof:** Node syntax and isolated tests verify the selected bundle, target URL, and existing output guard without network or browser.
- **Rewritten ask:** Prepare a reproducible isolated r10 shoot with matching bundle inputs and no contact with existing services or artifacts.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** The final review runner and station read the same selected bundles at a separate URL.
- **Plausible failure:** A stale bundle or wrong endpoint produces an unbound claim; an output path aliases the original gallery.
- **Falsifier:** A synthetic double must observe the explicit endpoint and matching synthetic bundle, and the original lexical guard must reject the reference and its parents and children. Symlink aliases remain out of scope.

## Plan
1. Inspect the handoff, runner, and review store.
2. Add the smallest environment overrides and test with a synthetic browser double.
3. Prepare a separate frontend snapshot and record exact commands and limitations.

## Progress
- 2026-11-20: Read the handoff, runner, and station store; chose the existing CURATED_FIXTURE_DIR contract. Prepared a separate snapshot and ran synthetic checks without starting a service or browser.

## Recall
### 2026-11-20T04:08:35+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/agent-workflow/tools/shoot_r10.mjs`
- `/tmp/tdt-dk0445-shoot-sWtIretc/frontend` (snapshot, not final revision)
- `/tmp/test-dk0445.py` (synthetic probe)

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Runner accepts explicit bundle and origin and retains the reference guard. | `python3 /tmp/test-dk0445.py` | Two fake frames, three guarded paths, redacted invalid URL passed. | No real browser, service, source revision binding, symlink aliases, or image failures tested. |
| Runner syntax is valid. | `node --check harness-local/agent-workflow/tools/shoot_r10.mjs` | Passed. | Does not prove runtime behavior. |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- Final tree and bundle paths are pending. The full gate is not run: shared worktree database and frontend build artifacts require separate isolation. Shared node_modules may have other write paths despite the isolated Vite cache wrapper; no service has tested this snapshot.

## Terminal Status
- **Current state:** Infrastructure is prepared; no service, browser, screenshot, or final gate ran.
- **Next action:** Refresh the snapshot after integration, confirm safe dependency writes, use matching absolute bundle paths, and run the isolated shoot.
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
node --check harness-local/agent-workflow/tools/shoot_r10.mjs
python3 /tmp/test-dk0445.py
```

Do not treat these synthetic checks as the full verification gate.

## Deferred isolated startup and shoot

Run only after the final source snapshot and bundle agent's absolute directory are confirmed. The port is an example, not a reservation. `--strictPort` must fail if it is occupied. Use a separate output directory and a separate bundle directory for each Look. Do not write the bundle agent's directory.

```bash
REPO="$PWD"
SNAP=/tmp/tdt-dk0445-shoot-sWtIretc/frontend
BUNDLES=/absolute/path/from-bundle-agent
PORT=59431
OUT="$(mktemp -d /tmp/tdt-dk0445-shots-XXXXXXXX)"
# Terminal 1; stop only this process after the shoot.
(cd "$SNAP" && CURATED_FIXTURE_DIR="$BUNDLES" ./node_modules/.bin/vite --config vite.isolated.config.ts --configLoader runner --host 127.0.0.1 --port "$PORT" --strictPort)
# Terminal 2, from repository root, after the station is ready:
CURATED_FIXTURE_DIR="$BUNDLES" R10_BASE_URL="http://127.0.0.1:$PORT" node "$REPO/harness-local/agent-workflow/tools/shoot_r10.mjs" paper "$OUT" 'live-2026-11-16-desks,fullstory-2026-11-16-desks,heavy-2026-11-14-desks,watching-2026-11-15-desks'
```

Set `REPO`, `BUNDLES`, `PORT`, and `OUT` again in terminal 2, or export them from a shared shell. Select additional requested editions explicitly and repeat per Look. Never log private URLs, source content, or environment secrets. The station can display an absolute bundle path outside its repo; do not publish that page blindly. The default runner URL is still port 5173: always set `R10_BASE_URL`. The original gallery guard is lexical and does not protect symlink aliases. The snapshot wrapper relocates the Vite cache, but shared `node_modules` is not proven immutable at runtime; verify other dependency writes or use a private copy before starting. No command above has been executed as a service or shoot.
