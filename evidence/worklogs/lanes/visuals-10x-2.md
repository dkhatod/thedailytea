# visuals-10x-2 — the join point, admission, matte isolation, owed states, review followups

## LOG

```jsonl
{"t": "2026-12-17T11:05:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~16:05", "stamp": "derived", "why": "lane start: read brief, review, studies, worklog"}
{"t": "~16:10", "stamp": "derived", "cmd": "git coworktree add -b lane/visuals-10x-2 /tmp/wt-vis2 origin/land/final5; git merge 448d6a911", "exit": 0, "why": "4 conflicts (STATE, docs/projection-layer-design.md, census.json, tip_stamps.json); STATE theirs, doc/census/stamps ours pending rederive at the merged tip"}
{"t": "~16:18", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --changed 4be8047f5", "exit": 0, "why": "baseline: 0 over budget, 1 over ceiling (census.py 777), matte.py 546/546, explain_provenance.py 700/700, test_performance_telemetry.py 287/287 at 100 %"}
{"t": "~16:35", "stamp": "derived", "cmd": "createdb dailytea_test_vis2 + alembic upgrade head; TEST_DATABASE_URL=...dailytea_test_vis2 uv run pytest -q backend/tests/test_compose_service.py", "exit": 0, "why": "shared dailytea_test is at migration 48 vs this checkout's head 42 (drift); fresh own DB 9 passed"}
{"t": "~16:40", "stamp": "derived", "cmd": "uv run pytest -q backend/tests/test_picture_owed_states.py backend/tests/test_picture_admission.py backend/tests/test_matte_process.py backend/tests/test_picture_page_need.py backend/tests/test_picture_slice.py backend/tests/test_picture_worker_client.py", "exit": 0, "why": "34 tests green on the changed tree"}
{"t": "~16:44", "stamp": "derived", "cmd": "red proof on git archive of c9b96b43f: same 6 test files", "exit": 1, "why": "4 new modules error at collection; test_picture_worker_client: 2 failed (ResponseTooLargeError->Decoded() transport; after_plan KeyError)"}
{"t": "~17:05", "stamp": "derived", "cmd": "BENCH: 8 real pictures, cheap passes, batch=1 vs batch=3", "exit": 0, "why": "sequential 798-931 ms vs 3 threads 530-547 ms (1.48-1.72x, median 1.51x), facts byte-equal"}
{"t": "~17:15", "stamp": "derived", "cmd": "make pictures-probe ARGS='--mode first-pool --json' on fresh clone of dailytea_vis_pool + fresh store (red c9b96b43f, nopass HEAD-hook-off, after HEAD)", "exit": 0, "why": "probe instrumentation bug found: _whole_from/measure_owed by-name imports under-count; after fix: red 8 decoded/1854 ms pictures; nopass 8/2409; after 26/4417; identity edition_items 81 + plan digests + composer_plan + normalized page_plan bytes EQUAL"}
{"t": "~17:25", "stamp": "derived", "cmd": "make pictures-probe ARGS='--mode repeat --json' on the after clone with the same store", "exit": 0, "why": "repeat compose: pictures 0.0 ms, 0 decoded (page-need gated to first_edition); ledger 30 success keys, 0 attempts"}
{"t": "~17:35", "stamp": "derived", "cmd": "make verify-changed BASE=4be8047f5; check_sizes --changed; static_delta; seam; rederive; tip-audit --require-tip; log-lint", "exit": 0, "why": "final checks at the final commit"}
```

**Started:** `origin/land/final5` `4be8047f5`; stacked on `lane/visuals-10x-1` @ `448d6a911` (merge
commit `c9b96b43f`); worktree `/tmp/wt-vis2`; branch `lane/visuals-10x-2`.
Study + raw data: `records/studies/visuals-10x-2026-12-17.md` (§ "Lane 2"),
`records/studies/data/visuals-10x-2026-12-17/lane2-*.json`, `.../pics/`.

## 1. Where I started, and why there
Read the brief, `reviews/visuals-10x-1.json` (0 blockers, 7 followups), the study and the scout's
§5 join-point gap. Merged `448d6a911` and re-derived the four conflicts (the review's own followup
named them). Then wrote the red tests before each behaviour: owed-state ledger, admission deferral,
child-process matte (fake model + real `isnet-anime`), page-need hook + reader-visible count, cap
alignment, batch determinism.

## 2. The recon that paid, and the recon that did not
- **Paid:** reading `scripts/probes/pictures_probe.py::install()` against the new modules found the
  probe's by-name-import blind spot: `_whole_from` bound in `picture_owed` before the wrap read as
  `decoded=0` on a tree that had just decoded 8 (reproduced on `c9b96b43f`), and `measure_owed`
  wrapped only on the re-export missed the page-need pass's 18 pictures in the stage total. Both
  fixed, both with a red test in `scripts/tests/test_pictures_probe.py` (8 tests there now).
- **Paid:** `psql` on the frozen pool clone showed the a4/phone frames print **71 distinct picture
  addresses** (`type == "picture"` prims' `src`) while the composer plan's `picture` dicts are 12;
  18 of the 71 were in the pool's debt — that is "exactly the printed-and-owed set".
- **Paid:** `docs/picture-facts.md` §9's `_fetch_client` claim was already stale (the pass builds
  its own client in `pay_owed_for_paper`); corrected with the 8 MB ceiling.
- **Did not pay:** trying to seed a fresh pool from the dev `dailytea` DB — it grew to 883 item
  versions since 17 Dec, so the frozen template `dailytea_vis_pool` (196 items) is the only valid
  clone source; every probe run clones it with `createdb -T`.
- **Did not pay:** trying to make a curated test paper print a picture from a bare feed payload;
  the default feature form prints no picture for a 3-item synthetic paper (the unmeasured/art rules
  are the curated engine's). The identity proof is the probe pair instead.

## 3. Decisions, and what decided them
- **No recompose at the join point.** `ComposeService.compose(after_plan=…)` runs after the plan is
  decided and before the write; the hook measures into the store and cannot touch the frozen
  `Composed` (a second compose in one job would also be refused by the job `request_key`, slice C).
  Proof: edition_items 81, all plan digests, composer_plan bytes and normalized page_plan bytes
  (2 618 846 B, sha `a1fef70e017bd6cd…`) equal to the no-pass hook-off run. Reverse cost: low
  (drop the hook).
- **Join point on first editions only** (same gate as `pay_first_edition`): a warm compose stays
  0.0 ms pictures (repeat probe: 0 decoded); the background ingest pass still pays the rest of the
  debt off the reader's path.
- **Admission is a deferral, not a fact.** `admit_peak` refuses below `peak_mb + 1024 MB`; the
  cut-out stays owed (`cutout`/`cutout_absent` null), ledger records `memory_headroom` with
  `retry_after = now + 30 s`, no budget spent, model not called; inside the clock the ledger gates
  retries (retry-after burns no attempt). Reverse cost: low.
- **Matte in a child process** (`matte_process.py` + `matte_worker.py`): framed binary pipe, new
  session, process-group kill + reap on timeout. The arithmetic moved to `matte_image.py`
  (matte.py 546 → 446, below its budget; the 100 %-budget file split before growth).
- **Owed ledger** (`picture_owed_state.py`): derived file per address+params key, phases
  pending/failure/success, structured reason, attempts/retry clock, `MAX_ATTEMPTS = 3`.
  `owed_rows` orders oldest owed first (`items.created_at` ASC NULLS FIRST), gates by clock,
  accepts `only=` for the join point. `count_owed` ignores the clock (a deferred key is still owed).
- **Reader-visible count:** additive `owed_pictures: int = 0` on `EditionDetailResponse`, computed
  live from the frames' plans + facts store; openapi.json + `frontend/src/lib/api/generated/client.ts`
  regenerated (`make docs-openapi` equivalents run by hand). Splits needed to stay under budgets:
  `schemas/edition_cuts.py`, `api/v1/edition_http.py`, `services/compose_types.py`,
  `worker_jobs.py` (all re-exported, moves not rewrites).
- **Explain table ruling (Provisional in docs/decisions.md):** `pictures-probe` stays in the lane
  non-gates table; its docstring now names evidence runs on a seeded pool, and the product table
  (700/700) is not grown.

## 4. Dead ends, with their price
- **Synthetic picture to prove `isnet-anime` produces a plate:** no synthetic or real photo gave a
  plate — its alpha coverage is 3.4e-6 (far below `min_coverage` 0.01) on the real bodies and on a
  synthetic frame. This reproduces the review's "both-None" parity finding; the real-model child
  test proves the forward loads and runs (`peak_rss_mb ≥ 500`) and answers `no_subject`, not an
  equal plate. ~10 min, 4 probes.
- **`dailytea_test` DB:** drifted to migration 48 while this checkout's head is 42; DB tests cannot
  run there. Cost: 5 min to create `dailytea_test_vis2` and migrate it.
- **Probe `decoded=0` after the join point:** took one run to trace to `po._whole_from` bound before
  the probe's wrap; cost ~10 min + one 35 s rerun.

## 5. What I could not find
- Why the curated default style prints no picture block for a small synthetic paper (3 items with a
  measured lead image, refusal None): the feature plan came out with paragraphs only. Not needed
  for this lane (the probe pair proves identity on the real pool), but a test fixture that makes a
  curated paper print a picture would make many flow tests cheaper. A tool that prints *why* a
  picture did not enter a feature cut would have stopped the search.
- Whether the 71 printed frame addresses (vs 12 composer-plan pictures) is the intended "plan
  prints" set for other consumers; the join point uses both documents.

## 6. Where I waited
- Four probe runs (~30–35 s each: compose is 27–32 s on this pool), one repeat run (~8 s), two
  full test selections (~10 s each), one `npx openapi-typescript` (~5 s).

## 7. What I would delete, and what I would keep
- **Delete:** `pay_first_edition`'s blind pre-plan slice on a first edition is now partly redundant
  (the join point pays the printed set right after); kept because the brief names the sequence and
  the plan may print pictures the store lacks facts for only if measured earlier. The first-edition
  slice stays bounded at 8.
- **Keep:** the owed-state ledger's `retry_after`-does-not-burn-attempt rule; it is two lines of
  code and it stops a short-memory machine from spending every slice on the same refusal.

## 8. What I would tell the next lane, in three lines
1. `TEST_DATABASE_URL=postgresql://dailytea:dailytea@localhost:5432/dailytea_test_vis2` is a fresh,
   head-42 DB for this checkout; `dailytea_test` is ahead (48) and refuses.
2. A probe run needs a fresh clone of `dailytea_vis_pool` (`createdb -T`) and a fresh
   `DERIVED_PICTURE_DIR`; `--compare` against the previous clone proves identity.
3. Any module that imports `picture_sizes._whole_from` or `picture_slice.measure_owed` by name gets
   `edit`ed by the probe's wrap only if the probe rebinds it — prefer attribute access
   (`picture_sizes._whole_from(...)`) so the probe sees the call.

## 9. Honest numbers
- Pictures stage on the frozen pool, 26 measured (8 slice + 18 printed-and-owed): **4 417.2 ms**,
  vs no-pass 2 409.5 ms (8 measured) — the extra 18 printed pictures cost 2 007.7 ms
  (111.5 ms/picture); vs the lane-1 tip 2 132.8 ms for 8 — **evidenced** (probe JSONs,
  `lane2-*.json`).
- Per-picture CPU threads: 1.48–1.72x (median 1.51x) on 8 real pictures, facts byte-equal —
  **evidenced** (bench run in the LOG).
- First edition wall: 33 541.6 ms after vs 29 247.7 ms before (compose load varies ±5 s between
  runs; the ± is compose's, not the picture stage's) — **evidenced** as measured, **unevidenced** as
  a stable delta.
- Subprocess isolation: parent RSS delta < 128 MB while the child holds 512 MB; real isnet-anime
  child peak ≥ 500 MB, parent delta < 256 MB; hung child killed and reaped < 10 s — **evidenced**
  (tests `test_matte_process.py`).
- Deferred matte: 0 model calls, 0 attempts burned, cut-out still owed — **evidenced**
  (`test_picture_admission.py`).

## 10. Tools I did not use, and why
- `make find` — not_used: the brief named the files; I read them directly.
- `make explain` — not_used: no gate-shape question; I edited the non-gates table after reading it.
- `make cost` — not_used: focused tests only; the probe runs were single and known (~35 s).
- `make verdict` — not_used: a lane runs `verify-changed`, not the landing verdict page.
- `make lanes` — not_used: one worktree, one lane.

### Bugs found and their regression tests (owner rule)
- Probe `_whole_from`/`measure_owed` by-name import blind spot (measured: `decoded=0` on a tree that
  decoded 8) → `scripts/tests/test_pictures_probe.py::test_install_wraps_the_whole_file_fetch_for_every_caller`
  and `::test_install_wraps_the_owed_measure_for_both_passes` (both red on `c9b96b43f`; probe script
  fixed). Shipped in this lane.
- `isnet-anime` produces no plate on these bodies (coverage 3.4e-6) — not fixed (model/material
  mismatch); reworded in the study and pinned by
  `backend/tests/test_matte_process.py::test_the_real_model_runs_in_the_child_and_the_parent_stays_small`
  (skipped when the model file is absent).
- `matte_refusals.py`'s five plate-rule tests called `matte_of`; the compute moved to
  `measure_plate` (entry point renamed, assertions unchanged) and `matte_of` gained the process
  boundary with its own tests in `test_matte_process.py`.
