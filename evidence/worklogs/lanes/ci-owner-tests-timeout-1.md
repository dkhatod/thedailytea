# ci-owner-tests-timeout-1 — work log

## LOG

```jsonl
{"t": "~10:01", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git fetch origin; git log --oneline -1 origin/land/final5", "exit": 0, "why": "floor"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/impact.py --base 3b048f13b --root /tmp/scr-rename", "exit": 0, "why": "reproduce"}
{"t": null, "stamp": "none", "cmd": "git diff --name-status --diff-filter=D 3b048f13b -- '*.py'", "exit": 0, "why": "diagnose"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_impact_base.py -q", "exit": 1, "why": "red-first"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/impact.py --base db5085eb", "exit": 0, "why": "fallback"}
{"t": "2026-12-18T10:37:46-05:00", "stamp": "observed", "cmd": "uv run python scripts/pytest_counts.py $(tr '\\n' ' ' < /tmp/sel295.txt) -q -n 4 --dist loadfile -p no:randomly", "exit": 1, "why": "measure"}
{"t": "2026-12-18T10:41:58-05:00", "stamp": "observed", "cmd": "uv run pytest backend/tests harness/tests scripts/edition_reel/tests scripts/tests -q -m 'not slow' -n 4 --dist loadfile -p no:randomly", "exit": 142, "why": "measure"}
{"t": "2026-12-18T10:53:37-05:00", "stamp": "observed", "cmd": "TDTOBS_PROFILE=ci uv run pytest backend/tests harness/tests scripts/edition_reel/tests scripts/tests -q -m 'not slow' -n 4 --dist loadfile -p no:randomly", "exit": 1, "why": "measure"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 3b048f13b", "exit": 0, "why": "gate"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 3b048f13b", "exit": 0, "why": "gate"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/sabotage.py --only impact-rename-ignored (and the other four)", "exit": 0, "why": "mutation"}
```

**Wall clock:** 10:00 → end   **Commands:** ~40   **Guarded seconds:** 141 (selection, fresh clone)
**Tip at start:** 3b048f13b   **Tip at end:** see report   **Files touched:** 6 + worklog/STATE

## 1. Where I started, and why there

Brief premise read against the floor. Two premises were false on this tree and the work records
both:

1. **"the removed old path pulls in the whole import closure."** Git 2.54 detects the rename by
   default: `git diff --name-status --diff-filter=D 3b048f13b -- '*.py'` prints nothing at
   940c0568b and at the pure-rename scratch commit `9cbc70195`; `impact_deletion.deletions()`
   returned `[]`. The 295-file (pure rename) / 316-file (land-76 tree) selection is the honest
   reverse closure of `backend/app/curated/flow/book.py` (one import line) and `cut_tables.py`
   through `flow/__init__.py`'s fan-in (484 importers). Rename mapping cannot shrink that without
   weakening the closure, and it does not: 295 files before, 295 after.
   What rename detection *does* fix is a real omission: because `R` never appears as `D`, a file
   still naming the old path at HEAD was never searched. Red test
   `test_a_renamed_module_still_selects_a_test_that_names_its_old_path` failed at floor
   (selected only `test_user.py`; `test_mod.py` and `test_old.py` missed) and passes now.
2. **"verify-fast ~1 364 s and the 600 s guard kill are CI numbers."** They are corpus-present,
   2-worker laptop numbers (`laptop-shared` clamps `-n auto` to 2; the private corpus under
   `harness-local/corpus` makes the heavy compose/curated tests run). CI checks out no
   `harness-local/` (verify.yml line 231 says so: "absent corpus, absent models, drifted test
   DB"). Fresh clone, 2 workers (clamped), 295 selected files / 2 648 tests: **141.21 s pytest,
   151.26 s wall, peak 1.32 GB**, 453 skipped (corpus + DB), 13 pre-existing floor failures
   (`/tmp/m1_selection.log`). The 600 s kill `20261218T142927` had corpus present.
   Full not-slow suite on the same fresh clone at the CI profile (`TDTOBS_PROFILE=ci`, 4
   workers): 8113 passed, 33 failed (28 backend + 5 harness, pre-existing at 3b048f13b —
   reproduced on the clean floor copy), 265 skipped, 4 xfailed in **647.51 s** (650.21 s
   wall) — `/tmp/m2c_4worker.log`. The 2-worker clamped run reached 71% in 880 s (alarm;
   `/tmp/m2b_fullsuite.log`), consistent with HEAD.md's 1 364 s. So the suite fits 900 s at 4
   workers (~650 s + stages) and does not at 2 workers: the CI runner's vCPU count decides the
   fallback; land_check's 900 s cap is untouched and a Needs-you decision records the 2-worker
   case.

## 2. The recon that paid, and the recon that did not

- `git diff --name-status --diff-filter=D 3b048f13b -- '*.py'` -> empty: showed the premise was
  wrong in one command.
- `impact.py --base 3b048f13b --root /tmp/scr-rename2` -> 295 files, `changed 2` (book.py,
  cut_tables.py): the closure's real source.
- Lake query of `runs`/`test_results` (`.cache/tdt-visibility/visibility.duckdb`) -> found the
  killed run `20261218T142927`: 2 953 tests, 543 passed at 600 s, top tests 90 s/80 s corpus
  composes; and the land-suite 1 929 s CPU sum for `scripts/tests`.
- Profile clamp read in `harness/core/capacity_profile.py` + `conftest.py`: our first
  "4 workers" runs were actually clamped to 2 because `CI`/`TDTOBS_PROFILE` was unset; the
  second measurement passes `TDTOBS_PROFILE=ci`.
- Failed to pay: `uv run pytest --collect-only` over 295 files on the loaded machine took
  >115 s twice (killed by alarm); the M1 run itself reports the collected count.

## 3. Decisions, and what decided them

- **Rename mapping, not closure shrinking.** Evidence: `removed == []`, closure 484 files; the
  honesty rule forbids dropping the closure. Reversible: two small functions in
  `impact_deletion.py`; cost to revert = one revert.
- **Deleted-sentence decided before moved namers seed.** A stale namer of a moved path is not a
  namer of a truly deleted path; `test_a_rename_importer_does_not_answer_for_a_true_deletion`
  pins it, and moving the block kept the sabotage anchors intact.
- **No cap edits.** `land_check.py` 900 s untouched. A CI-only `TIMEOUT=1200` in `Makefile`
  was implemented and red-first tested, then reverted: the fresh-clone 2-worker selection is
  141 s (four times under 600 s), and a `Makefile` edit invalidates all four wall certificates
  (Makefile is a derived input to every wall).
- **Fix the floor red the wall met, cheaply.** Sabotage's first refresh read 65/68: 1 BASELINE RED
  (backend/tests/test_architecture.py::test_contract_source_modules_exist[Product code never
  imports telemetry] — pyproject's contract named deleted app.composition/app.rankers), 2 SILENT
  GUARD (our deletion_sentence re-checked naming/base_naming after the mutated caller condition, so
  two catalogue mutations could not fire), and 1 UNCOVERED (5 new guards in test_impact_base.py
  against a pin of 6). Fixes: deletion_sentence takes only (removed, limit) and the caller's
  condition owns the gate; the two dead modules dropped from the telemetry contract (pre-existing
  at 3b048f13b, reproduced there, owned by land76/lint-imports lanes too); five mutation rows added
  in scripts/sabotage_catalogue_edges.py (RENAME_ENTRIES) — each verified individually with
  sabotage.py --only — so the unproved pin stays at 6.
- **Module split to keep ceilings.** `impact.py` hit 719/700 lines; moved rename/deletion
  attribution into `impact_deletion.py` (697 lines now); `test_tests_cmd.py` was at its 305
  budget so its CI-clock test was split into `test_tests_cmd_clock.py` — and removed with the
  Makefile revert.

## 4. Dead ends, with their price

- CI `TIMEOUT=1200` + `make walls-refresh`: 8 min; discovered Makefile stales sabotage (302 s),
  parameter-proofs (135 s), scenarios (13 s) and parity (18 s); killed our refresh to avoid a
  second simultaneous sabotage, reverted the Makefile change.
- `uv run pytest --collect-only` on 295 files: 2 alarms (115 s each) on a machine at load 40.
- First two "4-worker" measurements were clamped to 2 by `laptop-shared`; cost ~1 min each to
  notice. The 4-worker run sets `TDTOBS_PROFILE=ci`.

## 5. What I could not find

- The exact CI runner vCPU count and the whole `verify-fast` wall (suite + static + imports +
  frontend + advisories): the shared machine stayed at load 30-42 throughout (another lane's
  sabotage/land-suite), so the 4-worker suite is measured (647.51 s) but the other stages are
  unmeasured (~50-100 s guessed, unevidenced). What the next instrument should print: per-run
  vCPU count beside every suite wall, so the 900 s cap is compared with the real runner width
  instead of a 2-worker laptop.
- A DB-inclusive CI-like selection wall: locally `TEST_DATABASE_URL` is unset so the 38 slow
  files in the selection skipped (CI's own slow job has a 10 min cap for all 94 slow files; the
  selected subset is unmeasured).

## 6. Where I waited

Waits >= 30 s: pytest collection (2x >115 s, killed); M1 (151 s); M2b partial (880 s);
`make verify-static-changed` / `check_doc_headings` under load (~1-2 min each). Machine load
averages 26-42 from other lanes throughout.

## 7. What I would delete, and what I would keep

- Delete the habit of quoting `verify-fast 1 364 s` as a CI wall: it is the 2-worker
  corpus-present laptop number.
- Keep `impact_deletion.base_importers` as the answer to "who did the removal break"; the rename
  map now feeds it the old path instead of hiding it.

## 8. What I would tell the next lane, in three lines

1. Run `make walls-refresh` BEFORE editing anything if your change touches a wall input; a
   `Makefile` edit stales all four walls (sabotage ~302 s, parameter-proofs ~135 s).
2. `TDTOBS_PROFILE=ci` (or `CI=1`) is required to get 4 workers on this laptop; without it
   `-n auto` is clamped to 2 and every timing looks twice as bad.
3. `git diff --diff-filter=D` is silent for a rename; check `git diff --name-status` before
   blaming a removed path for a closure.

## 9. Honest numbers

- Selection, fresh clone, 2 workers: 141.21 s pytest / 151.26 s wall, 2 648 tests, 295 files,
  peak 1.32 GB — **evidenced** (`/tmp/m1_selection.log`).
- Land-76 rename selection: 316 files / 2 953 tests; 295 after pure rename — **evidenced**
  (impact.py runs; lake `20261218T142927`).
- Full not-slow suite, fresh clone, CI profile 4 workers: 647.51 s pytest / 650.21 s wall,
  8113 passed, 33 pre-existing failures, 265 skipped — **evidenced** (`/tmp/m2c_4worker.log`).
- Fallback suite at 2 workers (clamped): 71% in 880 s under load 33-42 — **evidenced** partial
  (`/tmp/m2b_fullsuite.log`), consistent with HEAD.md 1 364 s.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_used (direct paths named in the brief)
- `make explain` — not_needed
- `make cost` — not_used (memguard/lake peak read instead; 1.32 GB measured)
- `make verdict` — not_run (no suite gate run in the lane)
- `make reds` — not_used (fresh-clone failures attributed by re-running the same test in
  /tmp/wt-cot1 and /tmp/scr-floor)
- `make lanes` — not_used (single-lane worktree, no shared files touched besides shared
  harness-local reviews)
- `make land-check` — not_run (would run the wide gate; the CI caller is not triggered here)
- `make verify-fast` — not_run (bounded fresh-clone suite measurement only, documented in §5)
