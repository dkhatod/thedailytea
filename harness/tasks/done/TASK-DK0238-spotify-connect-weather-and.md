---
id: TASK-DK0238
title: "Spotify Connect, weather and paper status reach main in one reviewed merge"
owner: "Dhruv Khatod"
branch: "int/spotify-main"
base: "54bad31f"        # origin/main at merge time; the gate diffs main..HEAD, the PR content        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "onboarding"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

The Spotify Connect stack (`spotify-connect`, with `connected-accounts`, `spotify-plugin` and
`spotify-connect-ui` merged into it) reaches `main` through one reviewed pull request. Done means
`origin/main` contains the Spotify plugin, the connected-accounts sign-in, the connect UI and
migration `000000000022`, and the merge commit passed the repo gate on the merged revision.

## Non-goals

- No new Spotify features and no re-design of the stack: PRs #112-#115 are already reviewed and their
  code is taken as it stands.
- No migration renumbering here. `main` gains exactly one revision,
  `20261110_0900_0022_connections` (down_revision `000000000021`), so the chain stays linear.
- Not the integration branch. Landing `main` into `lane/integration` is separate work in another
  worktree, because the two sides collide on revisions `0019`-`0021`.

## Definition

- **Assumptions and readings:** A routine merge-and-land task, so one sentence per field. Reading:
  "merge the Spotify Connect work into main" means ONE pull request from a branch that carries the
  whole stack plus a merge of current `main`, because #112/#114/#115 are CLOSED and their content
  already lives on `spotify-connect` (PR #113 MERGED into that branch at 2026-12-02T03:57Z). `main`
  is shared, so it gains merge commits and never a force-push.
- **Questions asked:** None needed: the owner's D146 step 1 and AGENTS.md step 5 fix the shape (one
  PR, gate each task, `gh pr merge --merge`, no CI bypass).
- **Beyond the ask:** Prove the merge did not corrupt the two generated files (`openapi.json` and the
  typed client) by regenerating them and diffing; prove the migration chain applies from an EMPTY
  database, not merely that there is one head.
- **Raw material:** `git log origin/spotify-connect..origin/main` (the 6 commits `main` has and the
  stack lacks), `backend/migrations/versions/20261110_0900_0022_connections.py`,
  `frontend/src/lib/api/generated/client.ts`, the stack's own records
  `harness/tasks/active/TASK-C0004..C0007`.
- **Method and tools:** `git coworktree add` for an isolated worktree; `make verify-fast` and
  `make verify-full` (frontend and OpenAPI are touched); `make docs-drift` for the generated files;
  `alembic upgrade head` against a private disposable database; the `@smoke` Playwright subset to
  predict CI before opening the PR.
- **Independent proof:** CI on the pull request (backend, frontend, e2e smoke, Docker boot, gitleaks,
  zizmor), which runs on a fresh database and another machine, plus `make docs-drift`.
- **Rewritten ask:** "Open one pull request from a branch that holds the whole Spotify Connect stack
  merged with current `main`; show the gate green on that exact revision, the generated API files
  unchanged after regeneration, and one alembic head; merge it into `main` when CI is green."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

1. Worktree `int/spotify-main` from `origin/spotify-connect`; merge `origin/main`; resolve.
2. Gate: `make verify-fast`, `make verify-full`, `make docs-drift`, `alembic heads` and a from-empty
   `alembic upgrade head` on a private database, plus the `@smoke` e2e subset.
3. Gate this task READY_FOR_REVIEW with that evidence, open the PR, wait for CI, merge, record the URL.

## Progress

- 2026-12-02 04:10: worktree `../thedailytea-wt/int-spotify` from `origin/spotify-connect`
  (0128d7b5); `git merge origin/main` (54bad31f) applied with no conflicts; merge commit 41590f97.
- 2026-12-02 04:15: `make verify-fast` pass: ruff, pyrefly, import-linter, check_sizes (0 problems),
  2042 fast tests, 360 workbench tests, svelte-check 0 errors 0 warnings. `make docs-drift` no diff.
- 2026-12-02 04:20: `make verify-full` slow half first showed 75 failed / 216 errors, all
  `UndefinedTable` (`connection_states`, `weather_prefs`, `appearance_prefs`): the shared local test
  database `dailytea_test` sits at the integration head `000000000024`. A private empty database
  `dailytea_test_int1`, upgraded 000000000018 -> 000000000022 (34 tables), passes all 632 slow tests.
  Vitest 1471 pass. Playwright e2e: 657 pass, 10 fail (weather backdrop `.wash` is "none" in night
  mode; those specs and the components they exercise are byte-identical to `origin/main`).

## Recall
### 2026-12-02T04:25:56+00:00 plugins: none
### 2026-12-02T04:25:56+00:00 schema: none
### 2026-12-02T04:25:56+00:00 api: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Branch `int/spotify-main`, merge commit `41590f97` (`git merge origin/main` into `0128d7b5`).
- `backend/migrations/versions/20261110_0900_0022_connections.py` -> head `000000000022`.
- ADR-0111 (design), ADR-0118 (connected accounts), `docs/spotify.md`.
- Private disposable database `dailytea_test_int1` (localhost) used for the slow half.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| claim | probe | result | not proved |
|---|---|---|---|
| The stack and current `main` merge with no conflict | `git merge origin/main` in `../thedailytea-wt/int-spotify` | merge commit `41590f97`; `git diff --name-only --diff-filter=U` empty | a clean text merge does not prove semantic correctness; the gates below carry that |
| `main` will hold exactly one alembic head after this PR | `uv run alembic heads` | `000000000022 (head)` | not checked against the cloud dev database |
| The chain applies from an empty database | `DATABASE_DIRECT_URL=postgresql://dailytea@localhost:5432/dailytea_test_int1 uv run alembic upgrade head` | `000000000018 -> ... -> 000000000022`, 34 tables | does not prove a downgrade path |
| The fast gate passes on the merged revision | `make verify-fast` | ruff `All checks passed`; pyrefly 0 errors; import-linter pass; `check_sizes` 0 problems; 2042 fast tests passed; 360 workbench tests passed; svelte-check 0 errors 0 warnings | does not run the slow tests |
| The slow tests pass against this branch's schema | `TEST_DATABASE_URL=postgresql://dailytea@localhost:5432/dailytea_test_int1 uv run pytest backend/tests harness/tests -q -m slow` | 632 passed | the SHARED `dailytea_test` database is at the integration head `000000000024`, so it fails with `UndefinedTable`; that environment is not repaired here |
| Regenerating the API files changes nothing | `make docs-drift` | exit 0: no diff in `openapi.json` or `frontend/src/lib/api/generated` | does not prove every new endpoint is exercised by a consumer test |
| The frontend unit suite passes | `cd frontend && npm run test:unit -- --run` | 1471 passed (140 files) | n/a |
| The CI e2e subset passes | `cd frontend && npx playwright test --grep @smoke` | 11 passed | CI runs on another machine with `npm ci` |
| The full local e2e suite is green apart from a known pre-existing set | `cd frontend && npm run test:e2e` | 657 passed, 10 failed, 1 skipped; all 10 are `weather.e2e.ts` / `shared-weather.e2e.ts` asserting `.wash` has a `background-image` while `body[data-time='night']` sets `background: none` | not re-proved on a clean `origin/main` worktree; the proof here is that the specs and the weather components are byte-identical to `origin/main` and the failure keys on the clock |
| The seam gate accepts the diff | `uv run harness/bin/harness.py check --fail-on-seam` | `seam gate passed: domains recorded or sensor-verified` | n/a |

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
- none. The 10 night-only weather e2e failures are pre-existing and out of scope.

## Terminal Status
- **Current state:** DONE. Merged into `main` at 2026-12-02T04:39:13Z with CI green on all five jobs.
- **Next action:** open the PR, wait for CI green, `gh pr merge --merge`, then `harness task done`.
- **PR:** https://github.com/dkhatod/thedailytea/pull/118
- **Merge commit:** 57f574d0b06a5b4fe64ce09b4947ad255e72548e

## Follow-up found at land time (pre-existing on main, not a blocker)

Ten Playwright specs fail between sunset and sunrise: `frontend/src/routes/home/weather.e2e.ts`
(all 8 backdrop cases) and `shared-weather.e2e.ts` (desktop and mobile). They assert
`.backdrop .wash` has a `background-image`, but `frontend/src/lib/weather/night-weather.css:1` sets
`body[data-time='night'] .backdrop .wash { background: none; }`, and
`frontend/src/lib/weather/AppearanceProvider.svelte:30` writes `data-time` from
`resolveTime(preference, solar, Date.now())` with no solar data mocked in those tests. The specs and
the components are byte-identical to `origin/main`, and neither spec carries `@smoke`, so CI never
runs them. They need either a pinned solar/time fixture or a day-only assertion.

## Verification

``` bash
make verify-fast
```
