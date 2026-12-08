---
id: TASK-DK0461
title: "The generate-now slow test fails at HEAD"
owner: "Dhruv Khatod"
branch: ""
base: "016d4002fb1f9d0c6466a237243dd3e1c6392cfd"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-23"
updated: "2026-11-23"
---

## Goal

Name the cause of the red slow test
`backend/tests/test_generate_now_db.py::test_generate_now_fetches_the_substack_and_shows_its_posts`
with a probe, then make the file green without weakening it. Done means: the cause is named with
a commit, a clean HEAD checkout passes on a migrated database, and the next red names the units
that printed and the engine that printed them.

## Non-goals

No product change. No edit under `backend/app/`. No change to the legacy composer or the curated
engine. No new composer selector. No edit to `backend/tests/conftest.py`, `backend/tests/db_server.py`
or another lane's test. No `make verify-*` and no commit. OakNova gates.

## Definition

- **Assumptions and readings:** two owners can make this test red: the test (legacy display
  units) and the product (a composer change). The note at
  `harness-local/agent-workflow/handoffs/2026-11-21-r11-manager-resume-1.md:46` is a guess: it
  names no probe and no assertion. I read "fails at HEAD" as "fails on a clean checkout of HEAD
  after the shared test database is migrated to head", because the file's own docstring says it
  needs `TEST_DATABASE_URL`, so the database state is part of the reproduction.
- **Questions asked:** one, to OakNova on `curated` at 2026-11-23 (also
  `harness-local/inbox/oaknova.md`): when the curated engine becomes a paper's default, does this
  placement assertion move to page plans, or does it stay legacy-scoped and fail? Recommendation:
  keep it legacy-scoped behind a named precondition, because the product at HEAD still defaults to
  the legacy composer and the engine flip is another lane's decision. No answer yet; the change
  does not depend on the answer.
- **Beyond the ask:** test the test. A `next()` that finds nothing is the worst kind of red: no
  message, 40 lines of traceback, and the reader learns to skip the file. So prove two mutations
  fail here and that each names its cause: a curated paper, and a paper with no teaser.
- **Raw material:** my repro `/tmp/staletest-repro.log`; the earlier gate runs
  `/tmp/oak-c-slow.log:14-90` and `/tmp/oak-g-slow.log:45-109`; the curated row writer
  `backend/app/services/curated_compose.py:303-340`; the legacy placement contract
  `backend/app/composition/plan.py:139-146`; `docs/page-contract.md` §3, ADR-0020, ADR-0089 §5;
  the schema default `backend/migrations/versions/20261111_1000_0019_composer_engine.py:43`.
- **Method and tools:** reproduce under `memguard.sh`; a clean worktree at HEAD with its own
  head-migrated database and `PYTHONPATH`, checked by printing `app.worker.__file__`; mutation
  experiments on the test file; `git log -S` for the behaviour change.
- **Independent proof:** the prior gate logs come from another session and show the same failure
  mode (`StopIteration` at the teaser lookup) with none of this task's code; and the clean-worktree
  run at `1a14f1a1` passes while `app.worker.__file__` is the worktree's own file.
- **Rewritten ask:** Name the cause of the red generate-now slow test with a probe, not a guess.
  Confirm whether it fails at HEAD on a migrated database. If the product is right, harden the
  test so the next red names the units printed and the engine that printed them. Do not weaken it.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** the slow suite and the person who runs it. A red must name its cause.
  A green must mean the Substack's two posts printed, and a front-page teaser points at the page
  where the full story prints (`docs/page-contract.md` §3, ADR-0020).
- **Plausible failure:** (a) environment: an unmigrated `oak_test` makes every database test error
  with `UndefinedTable`, and nothing says the schema is the cause; (b) the test: `next()` with no
  match raises `StopIteration` and says nothing; (c) the product: a curated paper's rows carry no
  page and an empty display by design (ADR-0089 §5), so the placement assertion cannot hold.
- **Falsifier:** run the file on a clean worktree at HEAD with its own head-migrated database;
  with `composer='curated'`, confirm the failure names the engine; run it unmutated and confirm
  green. A valid case that must pass is the default paper, whose composer is `legacy`.

## Plan
1. Reproduce under `memguard.sh`; read the assertion and the failing line.
2. Run the same file on a clean HEAD worktree with its own database, and prove the imported `app`
   is the worktree's.
3. Search the history for the commit that changed the asserted behaviour.
4. Harden the assertion with a named precondition; prove it with a curated mutation.
5. Re-run the file and `-m slow -k generate_now`; ruff check and format.

## Progress
- 2026-11-23: created. The brief's own repro is red on an unmigrated database: `oak_test` had 0
  tables in `public`, so all 4 tests errored with `relation "users" does not exist`. I migrated
  `oak_test` to head (`alembic upgrade head`); the file went 4 passed.
- 2026-11-23: clean worktree at `1a14f1a1`, own database `oak_stale_head`: 4 passed, and
  `app.worker.__file__` is `/tmp/stale-head/backend/app/worker.py`.
- 2026-11-23: the real historical red is `/tmp/oak-c-slow.log:85`: `StopIteration` at the teaser
  lookup, so the edition had no `brief`/`rail` item. Cause mechanism proved by mutation: a
  curated paper's rows carry no page and no display
  (`backend/app/services/curated_compose.py:335`, introduced by `dfea20a1`).
- 2026-11-23: added a named precondition before the teaser/story lookup. The curated mutation now
  reads `'First post' printed as [None], with no front-page teaser ... composer_version is
  'curated/3'`.
- 2026-11-23: `oak_test` was migrated to head so the shared database is usable again; the
  clean-worktree `/tmp/stale-head` and `oak_stale_head` were removed after the logs were kept at
  `/tmp/staletest-head.log` and `/tmp/staletest-repro2.log`.

## Recall
### 2026-11-23T03:45:52+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/tests/test_generate_now_db.py` (one hunk, +10 lines).
- Clean-HEAD runs: `/tmp/staletest-head.log`, `/tmp/staletest-repro2.log`.
- Prior gate logs that show the real failure mode: `/tmp/oak-c-slow.log`, `/tmp/oak-g-slow.log`.

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| The test does not fail at HEAD on a migrated database. | `git worktree add --detach /tmp/stale-head 1a14f1a1`; `PYTHONPATH=/tmp/stale-head/backend TEST_DATABASE_URL=...oak_stale_head python -m pytest -q -p no:randomly -m slow backend/tests/test_generate_now_db.py`, `app.worker.__file__` = `/tmp/stale-head/backend/app/worker.py` | 4 passed in 0.66s, peak 192 MB, exit 0 | One commit pair (`016d4002`, `1a14f1a1`) and one database host at head. Another HEAD, or a database left at an older revision, is untested. |
| The first red in this session was the environment, not the test. | `TEST_DATABASE_URL=postgresql://dkat@127.0.0.1:55492/oak_test` then `psql ... -Atc "select count(*) from information_schema.tables where table_schema='public'"` on `oak_test` | 0 tables; all 4 tests failed or errored with `UndefinedTable: relation "users" does not exist` in 2.57s, before any assertion ran | Why `oak_test` lost its schema. It is a disposable database, so the cause may be a previous run or a manual reset; I did not find it. |
| The historical red at the gate was `StopIteration` at the teaser lookup, not a display-unit mismatch message. | `sed -n '14,90p' /tmp/oak-c-slow.log` | `/private/tmp/oak-gate/backend/tests/test_generate_now_db.py:85: StopIteration`, raised by `next(... "unit" in ("brief","rail"))`; the same in `/tmp/oak-g-slow.log:109` | I cannot name the revision or configuration of `/tmp/oak-gate` on 22 Nov: the worktree has been re-pointed since, so the exact red state is lost. |
| The commit that changed the asserted behaviour for curated papers is `dfea20a1`. | `git log --oneline -S'"display": {}' -- backend/app/services/curated_compose.py`; `sed -n '303,340p' backend/app/services/curated_compose.py` | one commit, `dfea20a1`; `item_rows` writes `"display": {}`, and the docstring cites ADR-0089 §5: a row without a page is not a placement | That this change is what made the 22 Nov gate red. It is the only code path that produces a page-less row; the gate's configuration is lost. |
| The product did not regress for the default paper: `profiles.composer` still defaults to `legacy`. | `psql ... -Atc "select column_default from information_schema.columns where table_name='profiles' and column_name='composer'"`; `backend/migrations/versions/20261111_1000_0019_composer_engine.py:43` | `'legacy'::text` | That no lane flips the default next; r11 plans the curated engine, so this test will need a decision then. |
| The hardened assertion still passes the valid case and fails the two defects with a message. | `TEST_DATABASE_URL=...oak_test memguard.sh 2500 600 uv run pytest -q -p no:randomly -m slow backend/tests/test_generate_now_db.py`; then a mutation setting `profiles.composer='curated'` for the paper | valid case: 4 passed; curated mutation: `AssertionError: 'First post' printed as [None], with no front-page teaser ... composer_version is 'curated/3'` at line 90 | The "no teaser" mutation (a legacy edition without a brief) was not run; the curated mutation covers the same assertion with the same message path. |
| The file passes with the surrounding slow selection. | `TEST_DATABASE_URL=...oak_test memguard.sh 2500 600 uv run pytest -q -m slow -k generate_now` | 4 passed, 3626 deselected, peak 234 MB, exit 0 | The rest of the slow suite. I did not run it: other lanes share the tree and the database. |

## Blockers
- none

## Terminal Status
- **Current state:** Implementation complete and green; awaiting OakNova's gate.
- **Next action:** OakNova reviews the hunk, answers the composer-default question, and runs the gate.
- **PR:** none — the brief forbids commits; the manager commits.
- **Merge commit:**

## Verification

``` bash
TEST_DATABASE_URL=postgresql://dkat@127.0.0.1:55492/oak_test harness-local/agent-workflow/memguard.sh 2500 600 uv run pytest -q -p no:randomly -m slow backend/tests/test_generate_now_db.py   # 4 passed
TEST_DATABASE_URL=postgresql://dkat@127.0.0.1:55492/oak_test harness-local/agent-workflow/memguard.sh 2500 600 uv run pytest -q -m slow -k generate_now   # 4 passed, 3626 deselected
PYTHONPATH=/tmp/stale-head/backend TEST_DATABASE_URL=postgresql://dkat@127.0.0.1:55492/oak_stale_head .venv/bin/python -m pytest -q -p no:randomly -m slow backend/tests/test_generate_now_db.py   # clean HEAD 1a14f1a1: 4 passed
uv run ruff check backend/tests/test_generate_now_db.py        # All checks passed
uv run ruff format --check backend/tests/test_generate_now_db.py  # 1 file already formatted
```
