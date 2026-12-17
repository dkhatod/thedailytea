# s3-qualifications-test — work log

**TL;DR:** restored the qualifications DB coverage at the curated write path
(`backend/tests/test_qualification_evidence_db.py`, 5 slow tests, mutation-red on a bypassed
`record_qualifications` and a broken `as_of`). The blind inventory is not on this base — it lives
on `land/final5`; at the merge, 18 − 2 stale + 1 `edition_limits` = 17 rows (no `qualifications`
row: the restored test imports it). Checks green except the lander's stale `suite_green` receipt.

**Wall clock:** 2026-12-17T01:13:19-05:00 → 2026-12-17T01:35:00-05:00 (~22 min)
**Commands:** 21   **Guarded seconds:** 340 s (verify-changed tests; 326 s of it capacity wait, 11 s tests) + 129 s (sabotage wall re-read)
**Tip at start:** 94c96136d   **Tip at end:** db1fe0082 (code + derived; this log commit follows)   **Files touched:** 2 code/state + 3 derived + this log

## LOG

```jsonl
{"t": "2026-12-17T01:13:19-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git show 8abaa7ce6:backend/tests/test_evaluation_db.py; git show origin/land/final5:scripts/tests/test_blind_inventory.py", "exit": 0, "why": "recon"}
{"t": null, "stamp": "none", "cmd": "TEST_DATABASE_URL=... uv run pytest backend/tests/test_qualification_evidence_db.py -q (mutation 1: bypass record_qualifications)", "exit": 1, "why": "red-first"}
{"t": null, "stamp": "none", "cmd": "TEST_DATABASE_URL=... uv run pytest backend/tests/test_qualification_evidence_db.py -q (mutation 2: as_of decided_at >= :at)", "exit": 1, "why": "red-first"}
{"t": null, "stamp": "none", "cmd": "TEST_DATABASE_URL=... uv run pytest backend/tests/test_qualification_evidence_db.py -q", "exit": 0, "why": "green"}
{"t": "2026-12-17T01:25:34-05:00", "stamp": "observed", "cmd": "git commit (restored qualifications test + STATE)", "exit": 0, "why": "commit"}
{"t": null, "stamp": "none", "cmd": "git coworktree add --detach /tmp/wt-s3q-probe HEAD; touch qualifications.py; uv run python scripts/verify_changed.py --plan --base HEAD", "exit": 0, "why": "plan probe"}
{"t": null, "stamp": "none", "cmd": "TEST_DATABASE_URL=... make verify-changed BASE=94c96136d", "exit": 0, "why": "gate"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 94c96136d; uv run python scripts/static_delta.py --base 94c96136d; uv run harness/bin/harness.py check --fail-on-seam --base 94c96136d", "exit": 0, "why": "checks"}
{"t": null, "stamp": "none", "cmd": "TEST_DATABASE_URL=... uv run pytest backend/tests/test_curated_compose_db.py backend/tests/test_edition_readable_404_db.py -q", "exit": 0, "why": "neighbors"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_impact_base.py scripts/tests/test_verify_changed.py scripts/tests/test_verify_changed_selection.py -q", "exit": 0, "why": "neighbors"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "derive"}
{"t": "2026-12-17T01:28:48-05:00", "stamp": "observed", "cmd": "git commit scripts/tip_stamps.json (scenarios wall re-read at 9c34a90d5)", "exit": 0, "why": "derive"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (clean tree at 0863f9ea9)", "exit": 0, "why": "derive"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "checks"}
{"t": "2026-12-17T01:30:57-05:00", "stamp": "observed", "cmd": "git commit evidence/projection/census.json (tip-audit consumers records 31 -> 32 at this worklog)", "exit": 0, "why": "derive"}
{"t": "2026-12-17T01:33:20-05:00", "stamp": "observed", "cmd": "rederive -> make sabotage (129.0 s, 47/47 BITE) -> git commit scripts/tip_stamps.json", "exit": 0, "why": "derive"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (clean tree at db1fe0082)", "exit": 0, "why": "derive"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip (clean tree at db1fe0082)", "exit": 1, "why": "checks"}
```

## 1. Where I started, and why there

The brief named `lane/legacy-composer-s3-pass2` @ `94c96136d`; I created `/tmp/wt-s3q` with
`git coworktree add -b lane/s3-qualifications-test` (the base had no origin branch; fetch printed
nothing). Recon read the two reviews, the deleted `test_evaluation_db.py` at `8abaa7ce6`, the live
curated write path (`ComposeService.compose` → `edition_writer.write_edition` →
`EditionWriteRepo.record_qualifications`), `QualificationRepo.as_of`/`history`, migration 0038 and
`test_curated_compose_db.py`. **Brief premise correction:** the blind inventory
(`scripts/tests/test_blind_inventory.py`, `scripts/blind_pins.json`, `impact.blind_files`) is NOT
on this base — it lives only on `origin/land/final5` @ `90565a148` (18 rows, `BLIND_PINNED = 18`),
which is the trial-merge target. This branch's declared-edge mechanism is the earlier `data` rung
in `harness/harness.toml` (one row: `evidence/projection/census.json`). So the requested row edits
cannot be made on this branch; the arithmetic lands with the lander (below). I did the part that
is ours: the restored test imports `QualificationRepo`.

## 2. The recon that paid, and the recon that did not

- **Paid:** `git show 8abaa7ce6:backend/tests/test_evaluation_db.py` (301 lines, 4 tests) gave the
  guarantees to retarget: per-paper decisions for one version, no inflation on recompose, priority
  change mints a new key while `as_of` answers then vs now, DB pair rejects.
- **Paid:** `git show origin/land/final5:scripts/tests/test_blind_inventory.py` + `impact.is_blind`
  showed a **test importer closes a blind path** (`not graph.importers_of(path)`; the test's own
  `test_blind_files_names_the_unreached_and_skips_declared_imported_and_tests` proves it). Our
  restored test's import of `app.repositories.qualifications` therefore removes the planned
  `qualifications.py` pin row on the merged tree (fan-in 1 by `scripts/impact.py`).
- **Paid:** `git log` showed `backend/app/core/edition_limits.py` was rehomed from
  `app/composition/` by S2 `34db05e0c`; its app importers died with S3 `18c1489d0`, so it is the
  one genuinely blind new path at the merged tree (pin it there, or delete it in a later lane).
- **Did not pay:** looking for a `test_qualification*` neighbour / `make verify-changed --plan`
  target in `Makefile`; the plan mode is `scripts/verify_changed.py --plan`, not a make target.

## 3. Decisions, and what decided them

- **Retarget, don't resurrect the old test byte-for-byte:** the old `_paper(..., layout=...)` and
  `ComposeService` legacy layout are gone; the curated path takes a profile + one `rss` source with
  feed payloads (`test_curated_compose_db.py`'s `paper()` shape). Kept the guarantees, changed the
  setup. Cost to reverse: small (test-only).
- **Real Postgres, marked `slow`:** `DISTINCT ON`, JSONB reasons, `ON CONFLICT DO NOTHING` and
  composite FKs are Postgres behaviour; the existing `session` fixture + disposable DB is the
  cheapest honest proof (5 tests, ~7 s). Cost to reverse: none.
- **Commit per compose** in the test (like the deleted test's `_compose`) so `decided_at` (server
  `now()`) differs between editions and the as-of boundary proof is real; imported
  `_no_committed_row_leaks` so committed rows are swept.
- **Do not bring final5's blind inventory into this branch:** it is a merge-time file and the
  reviews record the duplicate declared-edge implementation as a lander conflict; out of scope
  here. Restored test importer is the clean fix for `qualifications.py`.

## 4. Dead ends, with their price

- Trying to locate `scripts/blind_pins.json`/`test_blind_inventory.py` in this worktree: ~4
  commands/minutes before `git log --all` showed they exist only on final5 and its lane children.
- First `verify-changed` run was static-red on pyrefly (7 errors from a sloppy
  `dict[uuid.UUID, object]` helper annotation); fixed by typing `QualificationView`, amended the
  commit. Cost: one ~7 s static run + re-run.

## 5. What I could not find

No *test-level* pin or budget changed from adding a test file: `check_sizes --changed` measured
the one new file at 404 lines under the 700 ceiling, `EXPECTED` stayed 167, reachable counts
stayed `{'live': 301, 'manual': 9, 'one-shot': 1, 'orphan': 0}`, and the census universe stayed
94. The census *tip-audit* consumers record did move 31 → 32 (total 70 → 71) because this
worklog names `tip-audit` (the census counts files naming the page), so that one derived pin was
committed. I could not run `test_blind_inventory` on this tree because the file does not exist at
`94c96136d`; a scratch merge onto final5 was deliberately not attempted (lander-owned landing
conflict).

`rederive` at the clean tip re-read the `scenarios` wall (stale when the new test file landed;
`make scenarios` green in 6.6 s, 49 cases) and, after the census commit, the `sabotage` wall
(`make sabotage` green in 129.0 s, 47/47 guards bit, 47 files touched and restored, tree
unchanged) — each recorded in `scripts/tip_stamps.json`. A later clean run at `db1fe0082` reports
census / EXPECTED / reachable unchanged, report `--check` green and 0 of 4 walls stale.
`tip-audit --require-tip` is 69/70 at `db1fe0082`, tree clean, 0 of 4 walls stale, with only the
`suite_green` receipt stale (read at `197a98ec507a`) — the lander's land-suite step, never run in a
lane.

## 6. Where I waited

`make verify-changed`'s test stage waited ~326 s for CPU capacity (4/4 held by other lanes;
`memguard` queue at position 2), then ran 5 tests in 11 s (peak 259 MB). `make lane-start` also
queued ~250 s. Total guarded seconds 340 s, of which ~326 s is waiting, not compute.

## 7. What I would delete, and what I would keep

- **Delete:** `backend/app/core/edition_limits.py` if no curated consumer wants the page ceiling
  (its S3-deleted consumers were legacy composer only; `config.py` still documents the setting);
  until ruled, pin it with a "dead after S3" reason at the merge. Not deleted here (scope).
- **Keep:** the `as_of` boundary assertions (inclusive at `decided_at`, absent one microsecond
  before, latest after the second decision). They are what reds when `as_of` loses its `<=` clause.

## 8. What I would tell the next lane, in three lines

1. The blind inventory is on `land/final5`, not on the S3 stack: do not look for `blind_pins.json`
   at `94c96136d`; the merged-tree arithmetic is 18 − 2 stale (`scripts/check_page_contract.py`,
   `scripts/gen_font_metrics.py`) + 1 new (`backend/app/core/edition_limits.py`) = **17**, with
   `BLIND_PINNED` lowered 18 → 17 and **no** `qualifications.py` row (the restored test imports it;
   a pin there would red "no longer blind").
2. Run the qualification test with a disposable Postgres at head:
   `test_qualification_evidence_db.py` is `slow` (5 tests, ~7 s); without `TEST_DATABASE_URL` the
   fixtures skip it.
3. The plan probe works in a scratch worktree: touch `backend/app/repositories/qualifications.py`
   and `uv run python scripts/verify_changed.py --plan --base HEAD` selects
   `backend/tests/test_qualification_evidence_db.py` (1 file, exit 0).

## 9. Honest numbers

- Red-first proofs: bypassing `record_qualifications` → 5 failed (evidenced: run output);
  flipping `as_of`'s `decided_at <= :at` to `>=` → 4 failed (evidenced). Restored → 5 passed in
  6.83 s (evidenced). No time saved estimated.
- `make verify-changed`: green, static 10.2 s + tests 339.9 s (11 s child), selected 1 of 766 test
  files (evidenced). Neighbours 10 + 41 passed (evidenced). Red-first mutation time ~8 s each
  (evidenced). `tip-audit --require-tip`: 69/70, 1 red `suite_green` stale (lander's), 0 of 4
  walls stale, tree clean at `db1fe0082` (evidenced; exit 1 because the receipt is stale).
  Wall re-reads after the tree moved: scenarios 6.6 s, sabotage 129.0 s (evidenced).

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief and reviews named every path; `git show`/`grep` answered.
- `make explain` — `not_used`: gates were read from their source (`verify_changed.py`, Makefile).
- `make cost` — `not_used`: priced from the measured run (259 MB peak, cap 4000 MB guessed).
- `make verdict` — `not_used`: ran `static_delta`, `verify-changed`, owning tests and neighbours.
- `make lanes` — `not_used`: fresh worktree on a stacked lane; no shared checkout edit.
