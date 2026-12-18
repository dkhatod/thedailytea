# pr-base-fallback-fit-1 — work log

## LOG

```jsonl
{"t": "2026-12-18T21:00:10Z", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/pr-base-fallback-fit-1 /tmp/wt-pbff1 origin/land/final5", "exit": 0, "why": "worktree"}
{"t": null, "stamp": "none", "cmd": "fresh clone /tmp/pbff1-fresh at 8b4a44baa; uv sync --locked; npm ci; migrated pbff1_test; npx playwright install chromium", "exit": 0, "why": "setup"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/verify_changed.py --base db5085eb --plan (CI env, 4 workers)", "exit": 1, "why": "selection"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/verify_changed.py --base db5085eb (fresh clone CI env)", "exit": 2, "why": "measure"}
{"t": null, "stamp": "none", "cmd": "make land-check BASE=db5085eb (fresh clone CI env)", "exit": 2, "why": "measure"}
{"t": null, "stamp": "none", "cmd": "scripts/static_delta.py --base db5085eb (fresh clone)", "exit": 1, "why": "measure"}
{"t": null, "stamp": "none", "cmd": "sh scripts/memguard.sh 6144 2400 observe run verify-fast -- pytest ... -m 'not slow' -n auto --dist loadfile -p no:randomly (4 workers, full, no -x)", "exit": 137, "why": "measure"}
{"t": null, "stamp": "none", "cmd": "same suite, 4 workers, isolated HOME=/tmp/pbff1-home", "exit": 1, "why": "measure"}
{"t": null, "stamp": "none", "cmd": "same suite, 8 workers, isolated HOME, clean lake", "exit": 1, "why": "measure"}
{"t": null, "stamp": "none", "cmd": "make tests-fe (fresh clone, isolated HOME, cached Chromium)", "exit": 0, "why": "measure"}
{"t": null, "stamp": "none", "cmd": "npm run check (frontend, isolated HOME)", "exit": 0, "why": "measure"}
```

**Wall clock:** 2026-12-18T21:00:10Z → running   **Commands:** 20+   **Guarded seconds:** suite 909 s / 619 s
**Tip at start:** 8b4a44baa   **Tip at end:** running   **Files touched:** worklog, STATE, derived pins

## 1. Where I started, and why there
Floor 8b4a44baa (`origin/land/final5`) in /tmp/wt-pbff1; fresh clone /tmp/pbff1-fresh at the floor for all measurements. The brief says `git cowworktree`; the installed command is `git coworktree` (brief typo). CI-like env: `CI=true TDTOBS_PROFILE=ci`, 4 workers modelled with `PYTEST_XDIST_AUTO_NUM_WORKERS=4` because the `ci` profile deliberately names no width (`[profile.ci]` in harness.toml has no max_njobs; `conftest.py` returns None and xdist `-n auto` reads nproc; ubuntu-latest is 4 vCPU), `SECRETS_KEY`, `DATABASE_URL`, `TEST_DATABASE_URL` (migrated pbff1_test), `MAKEFLAGS=--no-print-directory`, `npm ci`, Chromium installed. The lane worktree stayed clean for checks.

**Premise corrections found (all measured at floor 8b4a44baa):**
1. `verify-changed --base db5085eb --plan` exits 1 and names TWO fallbacks: python deletion rung (deleted `backend/app/composition/**`, `backend/_beat_demo.py`, `backend/app/api/v1/layouts.py`, `backend/app/curated/flow/furniture/cover_promise.py` etc) -> `make verify-fast`; frontend deletion rung (deleted `frontend/src/lib/paper/*`, `disclosure.ts`, `SourceLookMenu.svelte` etc) -> `make tests-fe`.
2. `scripts/verify_changed.py --base db5085eb` stops at the **static stage, red, in 6.0 s** (4.8 s inside land-check), before any suite: 1271 changed python files checked against db5085eb, 24 ruff errors + 3 files `ruff format` would reformat. `static_delta --base db5085eb` reports **11 introduced** (8 ruff signatures + 3 format; pyrefly 0, sizes 0); base db5085eb is green, so these are introduced by floor commits (land-76/77 merges; e.g. 4d50990c9, d594985f2, efa9139ce, 20ced13e9, 92d41547f). Also `check_comments --changed db5085eb` reports 8431 unmarked comments added since the old base, and whole `check_comments` is +7 over pin — so the floor is statically red even past ruff.
3. If static is bypassed, the suite's `-x` stops at 213.78 s on pre-existing `backend/tests/test_telemetry_defaults.py::test_scheduled_ingest_writes_real_source_and_stage_spans` (1 failed, 3753 passed, 51 skipped): commit 4d50990c9 removed `app.worker.pay_owed_for_paper` and updated test_performance_telemetry but not test_telemetry_defaults. Without `-x` the isolated-HOME suite finishes with **15 failed, 8275 passed, 259 skipped, 4 xfail** (same counts at 4 and 8 workers), including test_owed_all_slots, test_picture_worker_client, test_reason_coverage (x2), test_the_suite_can_fail, test_worker_compose_telemetry (x4), test_nightly_jobs.
4. `make land-check BASE=db5085eb` in the fresh clone: **42.1 s, exit 2 (make's code; land_check printed red — 2 of 7 steps red)**: wall-signal exit 0 0.6 s; owner-tests exit 2 4.8 s (static red); parity trio exit 0 7.9 s (77 passed); sizes exit 0 1.1 s (1284 changed, 0 over budget, 22 over ceiling named debt); static delta exit 1 4.7 s (11 introduced); pins exit 0 18.8 s (rederive byte-identical); tip-audit exit 0 4.3 s (92/92, 0 of 4 stale). Runner load1 mean 5.43/peak 6.98; RSS peak 312.9 MB.

## 2. The recon that paid, and the recon that did not
- **The guard's metric is max single-process RSS, sampled every 0.5 s** (`scripts/memguard.sh` 389-393), not a sum. Reviewer's 13.3 GB is near our **sum-of-tree RSS peak** (12,663.9 MB with model cache; 10,102.3 MB isolated), while the guard's own peak was 7,328 MB (model cache) or 3,051 MB (isolated).
- **With a model cache on the host the suite dies on memory**: the machine has `~/.cache/thedailytea/models/birefnet-portrait.onnx` (972 MB; tools.json peak_mb 12000). With HOME inherited, `python -m app.core.matte_worker` (child of curated/picture tests; docs/picture-facts.md line 278 records the forward's 13.6 GB) grew to **7,319–7,328 MB**, so memguard 6144 killed the suite: 4 workers killed at 657 s at 7808/8552 done, exit 137; 8 workers killed at 362 s at 8366/8552 done, exit 137. A runner2 0.5 s top-process sampler caught the culprit pid/cmd: matte_worker 6,874.9 MB at 361.2 s.
- **Isolated empty HOME (what ubuntu-latest actually has) removes that spike**: verify.yml caches only uv/npm and downloads no models; comment line 247 calls absent models a drill. With `HOME=/tmp/pbff1-home`, `backend/tests/test_matte_process.py` gives 5 passed, 1 skipped (isnet-anime.onnx absent), and the full suite peaks at **3,051 MB (4 workers)** / **2,608 MB (8 workers)**, both < 6144 MB. Memory fits.
- **Time does not fit 900 s on 4 vCPU.** 4-worker full suite (isolated HOME, no -x) took **909.3 s** wall under load1 mean 23.54 (peak 41.26, end 16.44/22.46/25.23 on 18 cores): pytest 842.65 s + observer finalize 56.5 s (clean-lake finalize is 14.5 s, see 8w). Guard receipt `cpu_s=3364.737` core-seconds; 3,364.7 / 4 vCPU = **841 s floor** for the suite alone even at perfect 4-core saturation (our 4 workers averaged 3.93 cores during pytest: (3364.7-56.5)/842.7). Measured non-suite stages add ~87 s: verify-static-changed green-ish 25.1 s (primitive+explain 8.18, ruff 0.14, format 0.08, pyrefly 1.33, doc sweeps 0.71+1.68+2.58+2.64+0.22, vulture ratchet 1.97, sizes changed 2.17, contracts 0.98, comments 2.40), verify-static green-ish ~20.5 s (whole pyrefly 1.18, reachable 5.50, vulture 2.24+1.97, comments 4.01, etc), imports 0.4 s, frontend `npm run check` 12.62 s, `make tests-fe` fallback 28.39 s. Total floor ≈ 928 s; measured under load ≈ 996 s. Both > 900.
- **8 workers is not a lever for the cap**: same clone isolated HOME clean lake, 8 workers took **618.9 s** wall (pytest 590.41 s + fold 14.5 s) under load1 mean 38.70/peak 57.33, but receipt `cpu_s=3493.583` (4% MORE CPU work); the wall win came from acquiring more of the shared 18-core host against other lanes. On a dedicated 4-vCPU runner its lower bound is 3,493.6/4 = **873 s** for the suite alone, worse than 4 workers' 841 s; measured peak 2,608 MB (still fits 6144). Worker clamp not adopted.
- Did not pay: first long-suite launch via plain `pi.bash` background was cut at ~300 s (metas lost; recovered partial from lake run dir); `env -i` without SECRETS_KEY failed migrate (then fixed).

## 3. Decisions, and what decided them
- Keep `scripts/land_check.py`'s 900 s cap untouched (owner rule); report a Needs-you decision with numbers.
- Do not adopt 8-worker clamp or any Makefile edit: it changes nothing on a dedicated 4-vCPU floor and the only real blocker is the cap (CPU work) plus pre-existing floor reds.
- Measure memory twice (model cache present vs isolated HOME) because the first kill was an artifact of the shared host's user cache, not a fresh ubuntu-latest.

## 4. Dead ends, with their price
- Believing the 13.3 GB reviewer number was the guard metric: wrong; it is the sum across workers (10.1–12.7 GB measured). The guard peak is single-process (3.05 GB isolated, 7.33 GB with model cache). Cost: one extra 908 s run.
- Suspecting per-worker accumulation and trying 8 workers: it cut wall on the shared host (909→619 s) but raised cpu_s 3365→3494; the 7.3 GB spike was matte_worker, not accumulation. Cost: two ~6 min runs.
- Hoping clean lake alone explains the 56.5 s finalize: clean-lake fold is 14.5 s; the rest was ingesting earlier killed-run artifacts left in `.cache/tdt-visibility/runs`. Cost: one moved runs dir.

## 5. What I could not find
No ubuntu-latest 4-vCPU hardware here: CI wall is a CPU-floor inference (841–873 s suite floor) plus measured stages, not a CI run. I could not find a single test that produces the 7.3 GB model spike without the user cache; the real-model test itself was skipped in isolated HOME (isnet-anime absent), but curated composition tests still spawned matte_worker with birefnet-portrait in the shared cache. A tool that prints per-test child peak RSS would settle which curated test spawns it; the top sampler named only matte_worker. GNU Make here is 3.81, CI is 4.3.

## 6. Where I waited
4-worker isolated suite 909.3 s; 8-worker clean suite 618.9 s; 4-worker with model cache 658.5 s (killed); 8-worker with model cache 350–362 s (killed); owning tests 85.0 s.

## 7. What I would delete, and what I would keep
Delete: `~/.cache/thedailytea/models` from any suite measurement claim — it is not in the checkout and not on CI, and it turns a fit into a 7.3 GB kill. Keep: the single-process guard metric; it is honest about per-process memory and is not fooled by the sum.

## 8. What I would tell the next lane, in three lines
1. At floor 8b4a44baa against db5085eb, CI fails in 4.8 s at verify-changed's static stage (24 ruff/3 format; static_delta says 11 introduced), and the suite also has 15 pre-existing failures — fix those before blaming the cap.
2. Measure the guard metric as single-process RSS (3,051 MB isolated HOME, fits 6144); the 13.3 GB number is the sum; never inherit `~/.cache/thedailytea/models`.
3. The 900 s owner-tests cap cannot hold the whole-suite fallback on 4 vCPU: cpu_s=3,364.7 → 841 s suite floor + ~86 s stages ≥ 927 s; needs an owner ruling (cap or runner).

## 9. Honest numbers
- 4-worker isolated suite: 909.3 s wall, cpu_s 3,364.737, peak 3,051 MB (fits 6144), 15 failed/8275 passed/259 skipped — **evidenced** (ci4-full.log/json, receipts.jsonl).
- 4-worker with model cache: killed at 657 s, peak 7,328 MB > 6144, exit 137 — **evidenced**.
- 8-worker clean: 618.9 s wall, cpu_s 3,493.583, peak 2,608 MB — **evidenced**.
- Non-suite stages ~87 s — **evidenced** by measure_static.py run + npm/tests-fe timings; 25.1 s scoped static + 20.5 s whole static are command sums, green-cost estimate (floor is red so not a single green run).
- Estimated CI 4-vCPU suite floor 841 s (4w) / 873 s (8w) — derived from cpu_s / 4; **evidenced** arithmetic, hardware unmeasured.
- Estimated total ~995 s measured / ≥927 s floor — derived; **evidenced**.

## 10. Tools I did not use, and why (an enum, not a feeling)
- make find — not_known
- make explain — not_known
- make cost — not_known (used ps sampling instead)
- make verdict — not_known
- make reds — not_known
- make lanes — not_known
- make verify-fast — not_run in the lane worktree; run only as the documented fresh-clone wide measurement
