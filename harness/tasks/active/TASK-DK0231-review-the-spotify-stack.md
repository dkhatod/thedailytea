---
id: TASK-DK0231
title: "Review the Spotify stack against plugin conventions and size budgets"
owner: "Dhruv Khatod"
branch: ""
base: "26a6d1999a3921202e81d04404a923d3ac25953f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

Report whether the four-PR Spotify stack follows main's plugin conventions and
whether any file breaches a size budget. Done means every claim has a command
or file probe, and the report separates inherited debt from defects introduced
by the stack.

## Non-goals

The review itself was read-only: no Spotify credentials or network calls to
Spotify. Consolidation and the push were owner-directed handoff steps after
the review.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** "Main's conventions" means docs/plugins.md, the
  SDK/manifest/host code and the first-party plugins at origin/main. The four PRs
  are open and stacked, so the stack's real product is the tip
  (origin/spotify-connect-ui), not its base. "Over the limit" means a file above
  its recorded budget in scripts/size_budgets.json; the 700/1900 ceiling is a
  separate measure and is reported too.
- **Questions asked:** asked the owner how to scope stacked PRs; they chose a
  read-only audit of the whole stack at the tip.
- **Beyond the ask:** measure each stack commit against the budget file, test the
  gate with a known oversize file, check the hard invariants at the consuming
  surface, and flag ADR-number and budget-raise drift that a file-by-file read
  would miss.
- **Raw material:** origin/main plugin code and ADRs; the diff of all four PRs;
  the gate output and size_budgets.json at four refs; GitHub PR base/head state;
  the tests that exercise connection scoping and the plugin fetch path.
- **Method and tools:** git worktrees via git coworktree add; gh pr list for
  PR state; docs/plugins.md as the contract; check_sizes.py, make verify-docs
  and make verify-fast as gates; ffgrep for boundary checks.
- **Independent proof:** the size gate and verify gates run on the stack tip and
  on main; a planted 701-line file must fail the gate; the report must name the
  revision and result for every claim.
- **Rewritten ask:** audit the whole open Spotify PR stack at its tip against
  main's plugin contract and size budgets, prove each finding with a command,
  separate inherited breaches from new ones, and change no code.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Establish the PR chain and worktree revisions.
2. Compare the stack's plugin, manifest, auth, host and test code to main's contract.
3. Run size and verify gates on main, base and tip; probe the gate with a known defect.
4. Record claims and report findings with revision and limits.

## Progress
- 2026-12-02: established the four-open-PR chain; created worktrees at main, spotify-connect, spotify-plugin and spotify-connect-ui; owner chose whole-stack scope.

## Recall
### 2026-12-02T02:50:46+00:00 plugins: none
### 2026-12-02T02:50:46+00:00 api: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- PRs #112, #113, #114, #115 (dkhatod/thedailytea); worktrees
  `thedailytea/spotify-connect{,-main}`,
  `thedailytea/spotify-plugin-review`, `thedailytea/spotify-connect-ui-review`.
- Backup: `harness-local/scratch/dailytea-before-spotify-022-20261201-215819.dump`
  (taken in the main checkout, before the local dev DB upgrade).
- Captures: ee199323 (inherited scrub), f83aacee (stack base), edf8d91d
  (budget ratchet), 7323c883 (DB setup).

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The four PRs are open and stacked, not merged into spotify-connect | `gh pr list --state all --json number,state,headRefName,baseRefName` | #112→main, #113→spotify-connect, #114→connected-accounts, #115→spotify-connect-ui; all OPEN | Review approvals or later merges |
| One branch now carries the whole stack | `git branch --no-merged` on `spotify-connect`; `git log -3 --oneline` | no unmerged Spotify branches; tip `1cdfd5e2` | Remote PR state after push |
| The plugin keeps the SDK boundary | `uv run lint-imports`; read `plugins/spotify/spotify/__init__.py` imports | 5 contracts kept; only `app.plugins.*` and stdlib imported | Dynamic imports and code outside the plugin folder |
| Python fast gates pass on the tip | `uv run ruff check .`; `uv run pyrefly check .`; `uv run pytest backend/tests harness/tests -x -q -m 'not slow'` | ruff 0, pyrefly 0 errors, 1966 passed / 53 skipped | Playwright e2e and the size gate |
| Workbench, unit UI and type gates pass | `uv run pytest scripts/composition_workbench/tests -q`; `npm run test:unit -- --run`; `npm run check` | 360 passed, 1458 passed, svelte-check 0 errors | Browser-rendered Playwright flows |
| DB-backed scoping tests pass on a fresh head-022 database | `pytest backend/tests/test_connections_db.py backend/tests/test_spotify_ingest_db.py -q` with `TEST_DATABASE_URL` on a disposable migrated DB | 53 passed | Your dailytea_test at revision 024; no real Spotify app |
| Slow backend/harness tests pass on a fresh head-022 database | `pytest backend/tests harness/tests -q -m slow` with a disposable migrated DB | 617 passed | Cloud Postgres and browser suites |
| Size gate is green after the ratchet reversals | `python3 scripts/check_sizes.py`; `git diff origin/main...HEAD -- scripts/size_budgets.json` | 0 problems; budget file byte-identical to `origin/main` | Slow and browser suites after the ratchet commit |
| verify-docs is red from inherited scrub findings | `make verify-docs` at main and tip | same 7 `/home/post/` findings at both refs | Findings about real personal data |
| ADR-0111 is claimed by two branches | `git ls-tree -r --name-only <ref> docs/adr/` | spotify: 0111-connected-accounts; lane/news-n2: 0111-columns-are-data | Merge order and final number |
| Local dev DB is upgraded to the stack head | `psql -d dailytea -Atc 'select version_num from alembic_version'` | 000000000002 → 000000000022; two new tables | App startup with your real `SECRETS_KEY` |
| Final gates pass on the consolidated branch | `make verify-fast`; `make verify-docs`; `npm run test:unit -- --run` | exit 0, 0, 0; backend 1971 passed / 53 skipped; Vitest 1460 passed; svelte-check 0 errors | OpenAPI drift and Docker boot still run in CI |
| DB and browser suites pass | slow pytest on a fresh head-0022 DB; `npm run test:unit -- --run`; two Playwright files | 621 slow passed; 1460 Vitest passed; 20 e2e passed | No real Spotify account; no full Playwright suite |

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
- None blocking the single-PR handoff. Slow DB tests and the full Playwright
  suite were proved before the ratchet commit and were not re-run after it;
  no `TEST_DATABASE_URL` is available here.
- `dailytea_test` remains at 024; a fresh disposable DB was used for proof.

## Terminal Status
- **Current state:** all review findings fixed; ratchet reversals merged; the
  stack consolidated onto `spotify-connect` at `1cdfd5e2`; final gates re-run
  green; owner approved one push to PR #112.
- **Next action:** accept PR #112; close #113-#115 as redundant.
- **PR:** #112
- **Merge commit:** `1cdfd5e2`

## Verification

``` bash
make verify-fast
make verify-docs
cd frontend && npm run test:unit -- --run
```
