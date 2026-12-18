# edition-api-leak-1 — work log

**Wall clock:** 2026-12-18T01:58:59-05:00 → 2026-12-18T02:20-05:00 (21 min)   **Commands:** 20   **Guarded seconds:** unknown
**Tip at start:** 9c079cb3b   **Tip at end:** f97db94ae (this worklog/STATE commit is the lane tip)   **Files touched:** 1

## LOG

```jsonl
{"t": "2026-12-18T01:58:59-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "read docs/harness/HEAD.md, HOWTO-report.md, HOWTO-change.md, HOWTO-tooling.md, briefs/edition-api-leak-1.md, reviews/base-reds-3.json", "exit": 0, "why": "read"}
{"t": null, "stamp": "none", "cmd": "git fetch origin && git coworktree add -b lane/edition-api-leak-1 /tmp/wt-eal1 origin/land/final5", "exit": 0, "why": "setup"}
{"t": null, "stamp": "none", "cmd": "createdb rev_eal1_before && DATABASE_URL=... DATABASE_DIRECT_URL=... SECRETS_KEY=... uv run alembic upgrade head", "exit": 0, "why": "db"}
{"t": "2026-12-18T01:59:40-05:00", "stamp": "observed", "cmd": "TEST_DATABASE_URL=postgresql://.../rev_eal1_before uv run pytest backend/tests/test_edition_api.py --no-header -q  # before fix: 19 passed, 25 users / 21 profiles / 9 jobs left", "exit": 0, "why": "red-first"}
{"t": null, "stamp": "none", "cmd": "edit backend/tests/test_edition_api.py: add from tests.fixtures_db import _no_committed_row_leaks  # noqa: F401 - autouse fixture", "exit": 0, "why": "fix"}
{"t": "2026-12-18T02:00:07-05:00", "stamp": "observed", "cmd": "TEST_DATABASE_URL=postgresql://.../rev_eal1_after uv run pytest backend/tests/test_edition_api.py --no-header -q  # after fix: 19 passed, 0 rows in every public table", "exit": 0, "why": "green"}
{"t": null, "stamp": "none", "cmd": "TEST_DATABASE_URL=postgresql://.../rev_eal1_before uv run pytest backend/tests/test_edition_api.py --no-header -q  # existing polluted DB: 19 passed, counts unchanged 25/21/9/13/19", "exit": 0, "why": "green"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_test_architecture.py --no-header -q  # 12 passed", "exit": 0, "why": "owning"}
{"t": "2026-12-18T02:05:34-05:00", "stamp": "observed", "cmd": "make verify-changed BASE=9c079cb3b  # first run after size fix, TEST_DATABASE_URL unset: static green, 19 skipped, exit 2", "exit": 2, "why": "gate"}
{"t": "2026-12-18T02:06:16-05:00", "stamp": "observed", "cmd": ". /tmp/eal1_urls.sh && export TEST_DATABASE_URL=$TEST_AFTER && make verify-changed BASE=9c079cb3b  # 19 passed, 0 skipped, green", "exit": 0, "why": "gate"}
{"t": "2026-12-18T02:06:23-05:00", "stamp": "observed", "cmd": "make check-sizes-changed BASE=9c079cb3b  # 0 over budget, 0 over ceiling", "exit": 0, "why": "gate"}
{"t": "2026-12-18T02:06:34-05:00", "stamp": "observed", "cmd": "make verify-static-delta BASE=9c079cb3b  # PASS", "exit": 0, "why": "gate"}
{"t": "2026-12-18T02:07:23-05:00", "stamp": "observed", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 9c079cb3b  # no seam touches detected", "exit": 0, "why": "gate"}
{"t": "2026-12-18T02:07:35-05:00", "stamp": "observed", "cmd": "make tip-audit ARGS=--require-tip  # 82/84, suite receipt stale (lander's), scenarios STALE at 70d9988c8", "exit": 2, "why": "audit"}
{"t": "2026-12-18T02:08:09-05:00", "stamp": "observed", "cmd": "TEST_DATABASE_URL=postgresql://.../rev_eal1_mut uv run pytest backend/tests/test_edition_api.py --no-header -q  # opt-in line removed (mutation): 19 passed, 25 users / 21 profiles / 9 jobs returned", "exit": 0, "why": "mutation"}
{"t": "2026-12-18T02:09:37-05:00", "stamp": "observed", "cmd": "make walls-refresh  # scenarios wall re-read green in 5.8 s (49 cases); scripts/tip_stamps.json updated", "exit": 0, "why": "walls"}
{"t": "2026-12-18T02:09:49-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py  # census tip-audit consumers 151/101 -> 152/102, projection quotes updated; report/stamps skipped (dirty tree)", "exit": 0, "why": "rederive"}
{"t": "2026-12-18T02:17:46-05:00", "stamp": "observed", "cmd": "make walls-refresh  # sabotage wall re-read green in 177.1 s (60/60 guards bit) after census.json moved", "exit": 0, "why": "walls"}
{"t": "2026-12-18T02:18:05-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py  # every pin matches, 0 of 4 walls to re-read, report page --check green", "exit": 0, "why": "rederive"}
{"t": "2026-12-18T02:18:14-05:00", "stamp": "observed", "cmd": "make tip-audit ARGS=--require-tip  # 82/83, 1 red: suite green receipt (lander's), 0 of 4 walls stale", "exit": 2, "why": "audit"}
```

## 1. Where I started, and why there

Read HEAD.md, the three HOWTOs, the brief, and `reviews/base-reds-3.json` (item 11: 19 passed on a
fresh DB `rev_br3_leftover` left 25 users / 21 profiles / 9 jobs, all 21 profiles with
`next_compose_at` NULL, which is what made `tests/scheduler_park.py` start parking NULL slots).
Then `backend/tests/fixtures_db.py` and `backend/tests/test_edition_api.py`.

**Brief premise corrected in one place:** the brief's worktree line says `git cowworktree add` —
there is no such git subcommand; the installed wrapper is `git coworktree add` (HOWTO-tooling
mandates the wrapper over `git worktree add`). Used `git coworktree add -b lane/edition-api-leak-1
/tmp/wt-eal1 origin/land/final5`.

**Second premise:** `test_edition_api.py` was exactly at its size budget (503/503 in
`scripts/size_budgets.json`), so the documented one-line opt-in import made it 504 and
`make verify-changed` went red on size (not on tests). `--write` refuses a raise, so the line was
paid for honestly instead (see §3).

## 2. The recon that paid, and the recon that did not

- `fixtures_db.py` docstring + body: `_no_committed_row_leaks` is an autouse pytest fixture that
  monkeypatches `request.module.make_user`, collects the ids it minted, and at teardown calls
  `sweep_user_rows`: `edition_cuts`, `edition_items`, `editions`, `jobs` then `sweep_users`
  (`profile_item_seen`, `profile_sources`, `profiles`, `item_versions`, `items`, `sources`,
  `sessions`, `users`). The four existing opt-ins import it by name with `# noqa: F401`; the
  module docstring says why it is opt-in (autouse would open a DB for every DB-less test).
- Every user in `test_edition_api.py` comes from the module-level `make_user` import (22 call
  sites, none via a fixture), so the monkeypatch intercepts all of them — no fixture extension
  needed, the smallest honest fix is the one-line import.
- `test_test_architecture.py` already lists `fixtures_db` in `FIXTURE_IMPORT_EXCEPTIONS` with the
  reason "`_no_committed_row_leaks`: opt-in, because autouse would open a db everywhere", so the
  arch guard needs no new row; it passes unchanged (12 passed).
- No test in `test_edition_api.py` asserts row counts across tests (grep for `count(`/`rowcount`/
  `select count` found none) — nothing to weaken or rescope.
- `backend/tests/db_server.py`: `TEST_DATABASE_URL` is commented out in `.env`; DB tests skip
  unless it is exported, and the DB must be migrated to head (`000000000043`) —
  `DATABASE_URL=... DATABASE_DIRECT_URL=... SECRETS_KEY=... uv run alembic upgrade head`.
- Recon that bought nothing: looking for worklogs in the main checkout root (they live on the
  branch under `evidence/worklogs/lanes/`, not in the main worktree's checkout), and assuming
  `-p no:cacheprovider` was harmless (cost one 7 s exit-4 run).

## 3. Decisions, and what decided them

- **Opt in with the documented autouse import** (not a local cleanup copy): `fixtures_db.py` owns
  the sweep, and a local copy would be a second owner. Reversible in one line.
- **Keep 503/503 lines instead of raising the budget:** the helper `_auth_cookie` returned `raw`
  and all 19 callers discard it. Removing the dead `return raw` (and its annotation, because
  `-> None` pushed the one-line signature from 99 to 101 chars against the 100-char line limit)
  saved the line the opt-in import needed. No assertion, no test behaviour changed; ruff check,
  ruff format and pyrefly are clean. Cost to reverse: one line.
- **Do not touch `fixtures_db.py` or `test_test_architecture.py`:** neither needed a change; the
  arch test proves it.
- **Refresh the scenarios wall rather than leave it stale:** our one changed test file is 1 of the
  scenarios wall's 128 inputs; `make scenarios` last cost 6.1 s, cheap enough that the next lane
  should not inherit a STALE red.
- **No land-suite / verify-fast / verify-full**, per lane rules; the suite-green receipt stays
  the lander's (and `tip-audit --require-tip` names it).

## 4. Dead ends, with their price

- `pytest -p no:cacheprovider` → `ERROR: Unknown config option: cache_dir` (rc 4, 7 s). Dropped
  the flag.
- First `make verify-changed BASE=9c079cb3b` after the size fix exited 2 with 19 passed →
  0 passed / 19 skipped / indeterminate, because `TEST_DATABASE_URL` was not exported into the
  child `make tests`. 28.6 s lost; re-ran with the env exported → green 38.3 s (19 passed).
- First `make verify-changed` before the budget fix exited 2 at the static stage: `size:
  backend/tests/test_edition_api.py: 504 lines, budget 503` (15.9 s). Fixed by deleting the dead
  return value, not by editing `size_budgets.json`.
- The first `rederive.py` at the final step triggered its stamps refresh, which found the sabotage
  wall stale because `evidence/projection/census.json` is 1 of its 40 inputs; my 120 s execution
  timeout killed the wrapper while `make sabotage` was still running (~4 min spent, certificate
  never recorded). Re-ran `make walls-refresh` with a long timeout: 177.1 s, 60/60 guards bit.

## 5. What I could not find

Whether anything enforces a return annotation on private test helpers: ruff's select has no ANN
rule and pyrefly reported 0 errors, so an unannotated `_auth_cookie` is green today, but the
convention in this file is every helper annotated. A tool that printed "this helper's return is
discarded by all 19 callers" in one line would have made the budget decision obvious without
reading the whole file.

## 6. Where I waited

Waited 177.1 s for the sabotage wall re-read (`make wall-refresh` after the census move; `make
sabotage` 60 anchors), plus ~4 min on the first attempt that my 120 s program timeout cut off.
Otherwise: `make verify-changed BASE=9c079cb3b` green run 38.3 s (static 13.4 s + tests 22.7 s,
peak 1244 MB). `uv run` provisioned a venv in the worktree (no `.venv` there) before the probes.

## 7. What I would delete, and what I would keep

- **Delete:** the 100 %-budget trap on files that need a mandatory one-line import — a file at
  `budget == size` cannot take the documented opt-in without a side edit; a small growth allowance
  for imports would say that out loud instead of pushing a lane toward deleting code to fit.
- **Keep:** the opt-in autouse leak tracker and its documented reason in `FIXTURE_IMPORT_EXCEPTIONS`;
  it caught this leak in the same place it names.

## 8. What I would tell the next lane, in three lines

- Export `TEST_DATABASE_URL` to a migrated fresh DB before any `make verify-changed`/pytest DB run
  or the slow tests skip and the gate exits 2.
- Check `scripts/size_budgets.json` before adding a line to a test file: several are at 100 %.
- The leak proof is: fresh DB → run file → count every public table; before 25 users / 21 profiles /
  9 jobs, after 0 (only `alembic_version`).

## 9. Honest numbers

- Leftover rows removed per fresh-DB run: 25 users, 21 profiles, 9 jobs, 13 editions, 19 sessions,
  17 sources, 18 items, 18 item_versions, 14 edition_items, 14 edition_cuts, 14 profile_item_seen,
  17 profile_sources, 14 qualifications, 70 qualification_matches — **evidenced** (`rev_eal1_before`
  psql count vs `rev_eal1_after` all-zero).
- Mutation cost: one line removed returns the same 25/21/9/13/19 — **evidenced**
  (`rev_eal1_mut`, 19 passed in 2.62 s).
- Time lost: two avoidable exit-2 runs (7 s + 28.6 s ≈ 36 s) — **evidenced** (log mtimes and
  verify-changed's own wall line); one killed rederive wrapper (~4 min) — **evidenced** (process
  elapsed 01:58 -> 04:00 and the missing stamp in `scripts/tip_stamps.json`).
- Wall refreshes paid by this lane's cascade: scenarios 5.8 s + sabotage 177.1 s — **evidenced**
  (`walls-refresh` lines in `/tmp/eal1_walls.log` and `/tmp/eal1_walls2.log`; census moved because
  the new worklog is a tip-audit consumer, and census.json is a sabotage input).

## 10. Tools I did not use, and why

- `make find` — not_used (the change is one known file; `git grep`/reads answered every question)
- `make explain` — not_used (recipes read directly in Makefile)
- `make cost` — not_used (runs were 2.4–3.1 s for 19 tests; verify-changed receipt priced peak 1244 MB)
- `make verdict` — not_run (no suite in the lane)
- `make lanes` — not_run (no merge in the lane)
