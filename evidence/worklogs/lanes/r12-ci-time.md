# r12-ci-time — work log

Lane `lane/r12-ci-time` off land tip `8d4259bc2`, worktree `/private/tmp/wt-r12-citime`. Scope: CI slowness/timeout diagnosis and option A gate trim. No push/merge.

## LOG

```jsonl
{"t": "2026-12-21T02:19:50Z", "stamp": "observed", "why": "lane start"}
{"t": "~02:00", "stamp": "derived", "cmd": "read brief, scripts/land_check.py, scripts/land_precheck.py, scripts/land_suite_config.py, .github/workflows/verify.yml, r11 artifact/logs", "exit": 0, "why": "r11 owner-tests 1198.2s push / 764.6s PR; land-suite push cancelled at 35m16s; artifact stuck log shows clean_tree precheck >240s then xdist worker down; local r11 suite receipt 1125s at 2 workers"}
{"t": "~02:08", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_land_precheck.py::test_a_clean_tree_is_green_on_all_seven_stages -q -s", "exit": 0, "why": "clean_tree 149s local; nested precheck 109.4s: owning-tests 86.6s, derived-pins 14.7s, rest ~8s; owning-tests selected 5 files incl test_view.py 74.9s (context_map.py probe)"}
{"t": "~02:14", "stamp": "derived", "cmd": "impact.select probe candidates on scratch tree", "exit": 0, "why": "scripts/land_floor.py selects 1 owning test file (test_land_floor.py, 4.0s local); scripts/known_reds.py 2 files 5.4s; context_map.py 5 files 78.8s"}
{"t": "~02:20", "stamp": "derived", "cmd": "edit scripts/tests/test_land_precheck.py: clean_tree/failing_owning probes use scripts/land_floor.py + test_land_floor.py", "exit": 0, "why": "test body no longer crosses pytest-timeout 300s under CI load; no timeout raise, assertion unchanged"}
{"t": "~02:25", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_land_precheck.py -q", "exit": 0, "why": "33 passed in 127.99s vs r11 lake sum 233.5s for this file (-45%); no worker timeout/retry"}
{"t": "~02:40", "stamp": "derived", "cmd": "edit .github/workflows/verify.yml: remove backend Fast tests, Run slow tests, Test gate verdict; update workflow/agentloop/setup-prereq tests", "exit": 0, "why": "option A: verify-changed is per-change gate; one authoritative full Python suite in push land-suite; backend keeps land-check structural floor + CI-only gates"}
{"t": "~02:44", "stamp": "derived", "cmd": "uv run pytest harness/tests/test_verification_workflow.py harness/tests/test_visibility_agentloop.py scripts/tests/test_explain*.py scripts/tests/test_landing_obligations.py scripts/tests/test_land_check*.py scripts/tests/test_land_suite_scope.py scripts/tests/test_land_floor.py scripts/tests/test_workflow_eval.py -q", "exit": 0, "why": "focused workflow/obligation tests green after updates"}
```

**Wall clock:** 2026-12-21T01:58Z → 2026-12-21T02:50Z (~52 min)   **Commands:** ~30   **Guarded seconds:** none
**Tip at start:** 8d4259bc2   **Tip at end:** lane commit on 8d4259bc2   **Files touched:** verify.yml, test_land_precheck.py, test_verification_workflow.py, test_visibility_agentloop.py, explain_setup_prerequisites.py, this log (+ derived if lane-finish requires)

## 1. Where I started, and why there

Read the r12 brief and artifact/logs. r11 owner-tests failed genuinely (blind_inventory, visibility_run_kill) but took 1198.2s push / 764.6s PR; push land-suite was cancelled at 35m16s (step 2050s). Local r11 lake run was 1125s at 2 workers (9687 passed/0 failed), so the remote overrun was not explained by test count alone.

## 2. The recon that paid, and the recon that did not

Paid: pulling r11 artifact `stderr.log` and `/private/tmp/r11-landsuite.log`; measuring `test_land_precheck.py` clean_tree and its nested precheck stages (109.4s: owning-tests 86.6s, derived-pins 14.7s); measuring candidate probe files with `impact.select`; checking `gh run view` for prior land-suite timings (r9 1245.2s, r10 1456.5s, r11 cancelled >2050s). Did not pay: trying a foreground 120s probe script (killed at fabric timeout; reran background) and assuming the whole file, rather than clean_tree's probe, was the only cost.

## 3. Decisions, and what decided them

- Change clean_tree and failing-owning probes from `scripts/context_map.py` to leaf `scripts/land_floor.py` (+ `scripts/tests/test_land_floor.py`): keeps every assertion and real seven-stage precheck, cuts owning-tests from 86.6s to ~4s local; reversibility is one test-file revert.
- Option A workflow trim: remove backend fast+slow observed suites and their deferred gate; keep `land-check` (owner-tests = verify-changed), docs-drift, pip-audit, import-linter, drills, seam gate, observer ingest/shadow/comment/upload; keep land-suite on push land/** unchanged at 35m. No timeout raised, no coverage hidden.
- Leave receipt/ledger contract untouched because making CI push land-suite authoritative while `land_check.suite_green`/tip-audit and `land_obligations` still require a committed local receipt is an owner gate/obligation decision; reported conflict + minimal patch instead.

## 4. Dead ends, with their price

Foreground probe exceeded the 120s shell cap (2 min lost); reran in background using the already-synced scratch worktree. Initial attempt to edit the workflow with template literals hit `${}` interpolation errors; split to slices/payloads.

## 5. What I could not find

Remote per-test durations for the cancelled r11 land-suite run: the job had no artifact because the receipt upload is after the step and the job timed out. The artifact does show clean_tree stuck >240s and a worker reschedule in owner-tests; land-suite cancellation is consistent with the same precheck timeout plus near-cap suite duration, but not directly proven without per-test evidence. A step-level timeout < job timeout plus always-upload of observer evidence would close this gap.

## 6. Where I waited

Background `test_land_precheck.py` full file (128s), clean_tree probe (149s), and nested precheck probe (109s); no other waits.

## 7. What I would delete, and what I would keep

Delete the backend job's duplicate fast/slow observed suites and deferred gate (done). Keep the floor structural stages and the one push land-suite full run; keep the precheck's real scratch-tree cases.

## 8. What I would tell the next lane, in three lines

A nested precheck test that selects test_view.py can cross pytest-timeout 300s on CI and kill its xdist worker; choose leaf probes when testing clean trees. Measure `impact.select` owning tests before assuming a probe is cheap. For gate trim, separate workflow duplicate removal from the committed-receipt contract decision.

## 9. Honest numbers

- test_land_precheck.py clean_tree before: 143.8s in r11 lake / 149s local rerun; nested precheck 109.4s (owning-tests 86.6s selecting 5 files incl test_view.py 74.9s; derived-pins 14.7s). After probe change: full file 127.99s (33 passed) vs 233.5s r11 file sum; clean_tree owning-tests ~4s (test_land_floor.py).
- r11 remote: backend owner-tests 1198.2s push / 764.6s PR; artifact clean_tree stuck at 60/120/180/240s then worker down; land-suite step cancelled at 2050s (job 35m16s). Prior push land-suite: r9 1245.2s, r10 1456.5s; local r11 1125s.
- Option A workflow diff removes 2 pytest invocations (fast 689/888s + slow 304/403s measured e8cd) from backend; estimate ~993-1291s job time saved per backend run, plus duplicate PR/push overlap remains for owner decision (r9 same-sha push+PR 75.8 job-min; plan R1 ~-40%).
- Focused tests: 58 passed verification/agentloop; 99 passed explain/obligations/land_check/suite_scope/floor; 22 passed explain_setup_steps/workflow_eval after prereq ledger sync.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make explain` — not_used: gate shape read directly from workflow, land_check, land_obligations tests.
- `make cost` — not_run: no budget changed.
- `make verdict` — not_run: focused lane, no wide gate.
- `make lanes` — not_used: isolated worktree; no shared-checkout edit.
- `make land-suite` — not_run: prohibited expensive full suite; used local lake run and targeted timings.
