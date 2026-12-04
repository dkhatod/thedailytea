---
id: TASK-DK0552
title: "Verify Docker self-hosting and rewrite README"
owner: "Dhruv Khatod"
branch: ""
base: "625561846a739c5816e041492ef7ecb879eb1f27"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "docs"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-04"
updated: "2026-12-04"
---

## Goal

Verify the Docker self-hosting path and give readers a concise, tested README.

## Non-goals

Do not disturb existing databases or change unrelated application behavior.

## Definition
- **Assumptions and readings:** Self-hosters need a local Docker path first; developers need a separate native path. Read Compose, example environment, CI and the deployment guide.
- **Questions asked:** The owner approved Docker self-hosting first, requested loopback IP addresses for Spotify, and approved fixing Docker and updating environment examples.
- **Beyond the ask:** Test a new instance and explain security, persistence, updates and limitations without overstating support.
- **Raw material:** Compose, Dockerfiles, example environment, existing setup scripts, deployment guide and a live isolated instance.
- **Method and tools:** Use an isolated Compose project, inspect logs and endpoints, then edit the README using no-ai-slop.
- **Independent proof:** Execute the documented commands against a fresh instance and run the documentation gate.
- **Rewritten ask:** Verify the complete Docker path and write an accessible, concise README for self-hosters and developers, with honest limitations.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** A first-time self-hoster starts the app and reads a paper.
- **Plausible failure:** Containers boot but incorrect database URLs or a stopped worker prevent use.
- **Falsifier:** Use a fresh isolated database and follow the README through the real web and worker path.

## Plan
1. Inspect existing deployment settings and create an isolated Docker instance.
2. Test startup and a reader journey; record limitations.
3. Fix the origin and storage failures; add Docker smoke coverage.
4. Repeat the reader journey on fresh storage, update the README, and run the full gate.

## Progress
- Built and started a separate Compose project with fresh Postgres and browser access at 127.0.0.1. Signup failed with 403; the worker inherited the API healthcheck and reported unhealthy. Rewrote the README to state these limits and moved developer details to a dedicated guide.

## Recall
### 2026-12-04T23:28:53+00:00 deployment: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-12-04T23:50:03+00:00 ci: RULE-004, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `README.md`
- `docs/development-setup.md`
- `compose.yaml`, `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/docker-server.mjs`
- `.env.docker.example`, `scripts/docker-smoke.sh`, `.github/workflows/verify.yml`
- `/tmp/tdt-readme-check/build.log`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The app profile builds, migrates and starts in isolation. | `docker compose --env-file /tmp/tdt-readme-check/.env -p tdt-readme-check --profile app up -d --build` | API readiness returned 200; migration exited 0. | Signup and edition creation. |
| Local browser signup fails. | Browser POST to `http://127.0.0.1:13009/register` | 403 cross-site form rejection. | Other deployment origins. |
| Worker health is misleading. | `docker inspect tdt-readme-check-worker-1` before shutdown | API health probe failed against worker. | Actual job processing. |
| Documentation checks pass. | `make verify-docs` | 172 harness tests passed; scrub and seam check passed. | Application behavior. |
| A fresh Docker reader can create and read an edition. | Browser signup and first paper at `http://127.0.0.1:13019` | A real feed yielded 10 items and first composition succeeded; edition remained after restart. | Other sources and public HTTPS deployment. |
| Origin checks and storage work in a fresh Docker stack. | `PUBLIC_ORIGIN=http://127.0.0.1:13029 COMPOSE_PROJECT_NAME=tdt-final-check ./scripts/docker-smoke.sh` | Same-origin validation, cross-origin rejection, spoofed header rejection and writable stores passed. | Full security audit. |
| Docker services use persistent restart policies. | `PUBLIC_ORIGIN=http://127.0.0.1:13029 COMPOSE_PROJECT_NAME=tdt-final-check ./scripts/docker-smoke.sh` | Postgres, API, web and worker use unless-stopped. | A host reboot or automatic Docker daemon startup. |
| Targeted checks pass. | `node --check frontend/docker-server.mjs && bash -n scripts/docker-smoke.sh && git diff --check` | All passed; Compose config and local Markdown links also passed. | Full or fast verification gates, which the owner waived. |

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
- None known for the verified local Docker path.

## Terminal Status
- **Current state:** Docker fixes and fresh reader journey verified; owner waived full and fast Make gates.
- **Next action:** Commit the task files and changes.
- **PR:** None.
- **Merge commit:** None.

## Verification

The owner waived `make verify-fast` and `make verify-full`. Docker smoke, a fresh reader journey, syntax, Compose config and link checks passed as listed above.
