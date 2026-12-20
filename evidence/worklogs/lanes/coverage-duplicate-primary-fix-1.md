# coverage-duplicate-primary-fix-1 — work log

**Wall clock:** 2026-12-20T13:30:05-05:00 → final commit of this pass2 worklog/derived refresh  
**Tip at start:** 549f506b670b4445f7a68d16315f115aa3d5458d   **Base:** c95b48ba5  
**Files touched (pass2):** `evidence/worklogs/lanes/coverage-duplicate-primary-fix-1.md`, derived context-map/pins updated last by `lane-finish`  
**Purpose of pass2:** add the mandatory tracked worklog/report block and derived context-map for the independently verified code fix at 549f506b6. No product code changes.

## LOG

```jsonl
{"t": "2026-12-20T13:30:05-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "read /private/tmp/tdt-briefs/coverage-duplicate-primary-fix-1-pass2.md, review JSON, review brief, prior brief, studio AGENTS.md/evaluation.md/practices.md, AGENT-SKILLS.md, reframe/be-ambitious/no-comments", "exit": 0, "why": "pass2 recon: implementation and tests verified clean; only missing mandatory worklog/report block and derived context-map"}
{"t": null, "stamp": "none", "cmd": "git diff c95b48ba5..HEAD --stat", "exit": 0, "why": "diff is two files only: backend/app/curated/flow/deskflow.py (13 lines) + new backend/tests/test_curated_returned_pairing_desks.py (81 lines)"}
{"t": null, "stamp": "none", "cmd": "cd backend && PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python -B -m pytest tests/test_curated_returned_pairing_desks.py -q -p no:randomly", "exit": 0, "why": "tip green: 2 passed in 0.08s"}
{"t": null, "stamp": "none", "cmd": "git checkout c95b48ba5 -- backend/app/curated/flow/deskflow.py && (cd backend && pytest tests/test_curated_returned_pairing_desks.py -q -p no:randomly); restore checkout HEAD", "exit": 1, "why": "red at base c95b48ba5: 1 failed (p1 homes ['briefing','briefing']), 1 passed in 0.11s; restored clean"}
{"t": null, "stamp": "none", "cmd": "mutation: remove 'and one not in printed' from returned filter in deskflow.py; rerun new test; restore HEAD", "exit": 1, "why": "mutation re-enabling duplicate failed: 1 failed (same ['briefing','briefing']), 1 passed in 0.12s; restored byte-identical"}
{"t": null, "stamp": "none", "cmd": "cd backend && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. ../.venv/bin/python -B /private/tmp/reviewer-tdt-p1/replay.py", "exit": 0, "why": "tip 12-frame replay: total 82, duplicate_primary_home 0, missing_target 47, label_mismatch 33, phantom_home 2, no missing_primary_home/forbidden/foreign"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=c95b48ba5", "exit": 0, "why": "static green for 2 changed files; deskflow.py 653/654 lines; comments 0 unmarked added; context-map green"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 1, "why": "pre-existing land-79-lander-r4.md red only (## LOG no lane start row); own worklog checked after adding"}
{"t": null, "stamp": "none", "cmd": "make lane-finish LANE=coverage-duplicate-primary-fix-1 BASE=c95b48ba5 (then commit derived files last and rerun)", "exit": 1, "why": "worklog LOG/§10 valid, derived pins/context-map refreshed, verify-static-changed green, context-map-check green, derived-files clean after commit; exit 1 only because whole-tree log-lint keeps pre-existing land-79-lander-r4.md red (own log 0 defects)"}
```

**Wall clock detail:** pass2 start read at 13:30:05; final commits are this worklog, then derived files written by `lane-finish`, committed last.

## Reframe + Ambition

The 148-violation 12-frame ledger was one instrument's mixed record: product duplicate primary home (64), reader target gap (`missing_target` 49), adapter false positives (`label_mismatch` 33, `phantom_home` 2), and provenance debt. This lane fixed only the one-primary-home contract (ADR-0101 am01) with one ownership filter at the desk boundary — `returned` excludes ids the desk already printed — not format-name branches or broad dedupe; pairings, links, More membership, watch, and `missing_target`/label/phantom behavior were left alone. Altitude: trustworthy real-day coverage for #129; Depth: one filtration predicate, base-red test, tip replay, static gate, preserved neighbors. Speed/Range skipped for this narrow fix. Outside judge: independent DeepSeek review at 549f506b6, base-red/tip-green test, tip replay receipt, and static gate.

## TDD red->green (exact commands/exits)

- **Red at base c95b48ba5** (working tree temporarily set to base deskflow.py, then restored): `cd /private/tmp/wt-covfix-p1 && git checkout c95b48ba5 -- backend/app/curated/flow/deskflow.py && cd backend && PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python -B -m pytest tests/test_curated_returned_pairing_desks.py -q -p no:randomly` → **exit 1**, 1 failed (`test_a_reading_page_pairing_item_printed_by_its_owning_desk_has_one_home`, `p1` homes `['briefing','briefing']`), 1 passed in 0.11s. `git checkout HEAD -- backend/app/curated/flow/deskflow.py`.
- **Green at tip 549f506b6**: `cd /private/tmp/wt-covfix-p1/backend && PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python -B -m pytest tests/test_curated_returned_pairing_desks.py -q -p no:randomly` → **exit 0**, 2 passed in 0.08s.
- **Mutation** re-enabling `one not in printed` in the returned filter: same test → **exit 1**, 1 failed (same duplicate `['briefing','briefing']`), 1 passed in 0.12s; restored HEAD byte-identical.

## Replay receipts

- **Tip 549f506b6 replay** (12 frames, 6 days; command above): total **82**; `duplicate_primary_home` **0**; `missing_target` **47**; `label_mismatch` **33**; `phantom_home` **2**; no `missing_primary_home`/`forbidden`/`foreign` violations. Per-frame: fullstory a4 label 6/missing 1, phone label 8/phantom 1; heavy a4 label 1, phone phantom 1; live a4 label 8/missing 22, phone label 9/missing 23; nopictures phone label 1; watching a4 missing 1; quiet 0/0.
- **Base c95b48ba5 replay** cited from the debt scout report: total **148**, duplicate_primary_home **64**, missing_target **49**, label_mismatch **33**, phantom_home **2**. Base replay was not rerun end-to-end in pass2; the base red test was reproduced above, and the reviewer independently reproduced base red and tip replay.
- **Net:** 148 → 82; duplicate 64 → 0; missing_target 49 → 47 genuine reflow; label 33 and phantom 2 unchanged.

## Focused tests / static

- Focused 9-file corpus-present run (reviewer receipt): **114 passed**; 3 heavy tests hit the 300s per-test hang-guard under host load with no assertion failure observed: `test_curated_pairing_reading_page.py::test_a_reading_page_prints_no_other_story`, `test_curated_pairing_reading_page.py::test_more_does_not_repeat_an_item_an_earlier_page_printed`, `test_curated_spine.py::test_the_corpus_pages_have_no_band_hole_over_the_limit`. Those 3 are **not independently green**; slow `test_curated_desk_flow` (~420s) and end_panel compose were skipped by lane limits. No assertion weakening or hidden skips.
- `make verify-static-changed BASE=c95b48ba5`: **exit 0**; 2 changed Python files; `deskflow.py` size **653/654** at the reviewed code tip (pass2 `lane-finish` derived pins lowered the stale budget line 654→653, so final tree reads **653/653**); **0** unmarked comments added; vulture 0 new; import-contracts green; context-map green.
- `make log-lint`: own tracked worklog **0 defects**; the only red in the checkout is pre-existing `land-79-lander-r4.md` (## LOG lacks a lane-start row).
- `make lane-finish LANE=coverage-duplicate-primary-fix-1 BASE=c95b48ba5`: worklog LOG/§10 valid; derived-pins exit 0 (size_budgets deskflow 654→653, size pin, concepts); context-map-write exit 0; verify-static-changed exit 0; context-map-check exit 0; derived-files clean after commit; overall **exit 1 only because whole-tree log-lint reports pre-existing `land-79-lander-r4.md`** (own log 0 defects). Derived files committed LAST.

## Performance, cleanup, friction, limits

- **Performance:** no perf change. One O(n) set comprehension of printed ids per desk (features/groups/reads/ids) and one filter of `state.returned` at the desk boundary; no new queries or renders; duplicate pages removed (total violations 148→82). Warm replay ~3s.
- **Cleanup:** no scratch files created by pass2; all test mutations restored via `git checkout HEAD`; worktree clean after commits; reviewer scratch not touched/removed (not owned); no old worktree/storage cleanup.
- **Friction (measured):** lane committed product fix + tests without the mandatory tracked worklog/report block → reviewer had to reconstruct red/green and replay receipts and block an otherwise clean code fix (cost: one extra pass/review cycle). Smallest fix: put the worklog/report block and exact receipts in the **first commit**, then derived context-map last (worklog → context-map → commit). Secondary: `deskflow.py` has only 1 line of budget headroom (653/654), so any follow-up edit reddens size gate first.
- **Limits:** no full suite, `verify-fast`, land-suite, `verify-docs`, renders, or browser/keyboard proof. Lake brief at 549f506b6 is UNKNOWN: 0/1 owner test executed (`test_curated_spine.py`); new test not in a trusted lake run. Three focused heavy tests timed out under host load (not green); slow desk_flow/end_panel skipped. Base replay counts cited from scout report (base test itself reproduced). No push/merge/main.
- **No comments:** diff adds no comments and removes the old watch-only comment; comments gate reports 0 unmarked added.

## 1. Where I started, and why there

Pass2 opened on branch `lane/coverage-duplicate-primary-fix-1` at tip `549f506b6` in `/private/tmp/wt-covfix-p1`, base `c95b48ba5`. The review JSON and brief said the implementation was independently verified clean and the only blocker was the missing tracked worklog/report block plus no derived context-map update. I confirmed the diff is only `backend/app/curated/flow/deskflow.py` and the new focused test, then reproduced the code receipts without changing product code.

## 2. The recon that paid, and the recon that did not

- Paid: reading the review JSON and prior diff showed exactly what the worklog had to record; rerunning the new test at tip (2 passed, 0.08s), base-red via temporary base checkout of `deskflow.py` (1 failed/1 passed, 0.11s), the mutation (1 failed/1 passed, 0.12s), and the tip replay (82) gave direct pass2 receipts rather than only citing the reviewer.
- Not paid: rerunning the 9-file focused suite and slow desk_flow/end_panel or a full base replay in pass2 — host load and lane limits made those expensive, and the review already recorded their limits; they remain named gaps rather than claimed green.

## 3. Decisions, and what decided them

- **Add worklog, no code changes.** The implementation at 549f506b6 is independently verified and the diff is minimal; changing code would invalidate the reviewed SHA for no benefit. Cost to reverse: zero (docs-only commit).
- **Record base-red reproduction, mutation, and tip replay as pass2 receipts.** The missing worklog made the reviewer reconstruct them; doing the cheap ones directly gives the worklog evidence with exit codes and keeps the base replay honest as a cited scout number.
- **Let `lane-finish` write derived pins/context-map last and commit them last.** The finish contract requires worklog → derived → context-map, and warns against tracked edits after the map write. Cost to reverse: re-run `lane-finish`.

## 4. Dead ends, with their price

- The initial `make log-lint` exits red/2 because of pre-existing `land-79-lander-r4.md` (no lane-start row), not this lane; own worklog has 0 defects. Price ~1 min to confirm the red is foreign; do not edit another lane's log.
- `deskflow.py` line budget is 653/654: any attempt to add explanatory handling or refactor would red the size gate; no code edit was needed.

## 5. What I could not find

No pass1 worklog or lane-start sidecar existed to recover the original lane's TDD/replay receipts; the missing first-commit worklog forced reconstruction. A tool that wrote/validated the mandatory worklog header and report block at commit time (or a pre-commit check) would have stopped the clean code commit from becoming NOT LANDABLE.

## 6. Where I waited

No long waits in pass2; tip test, base red, mutation and warm replay each completed in seconds. The reviewer's 9-file run and slow desk_flow waits are recorded in the review JSON limits.

## 7. What I would delete, and what I would keep

- Delete the habit of committing a product fix before its tracked worklog/report block; keep the finish order as one enforced sequence.
- Keep the one-predicate desk-boundary filter and the two focused tests (printed pairing item has one home; unprinted returned item still prints once) — they are the smallest proof of the ownership boundary.

## 8. What I would tell the next lane, in three lines

1. Write `evidence/worklogs/lanes/<lane>.md` with `## LOG` (lane-start row), `## 10`, and the report block **in the same first commit** as the code/tests; reviewers block missing report evidence.
2. Run `make lane-finish LANE=<lane> BASE=<base>` only at a clean committed tip; commit any derived context-map/pins it refreshes LAST, then rerun it.
3. For this fix, red-at-base + mutation + tip replay are the outside judge; do not chase label/phantom/missing_target in this lane.

## 9. Honest numbers

- Pass2 base-red test: 1 failed/1 passed, exit 1, 0.11s (evidenced: command output above). Tip test: 2 passed, exit 0, 0.08s (evidenced). Mutation: 1 failed/1 passed, exit 1, 0.12s (evidenced).
- Tip replay: total 82, dup 0, missing 47, label 33, phantom 2 (evidenced: pass2 command output). Base 148/dup64/label33/phantom2/missing49 cited from scout report (unevidenced in pass2 beyond base red test); reviewer separately verified base red and tip replay.
- Static: green for 2 files, size 653/654, comments 0, exit 0 (evidenced: pass2 command output). Focused 9-file: 114 passed, 3 hang-guard timeouts, exit not green (reviewer receipt; not rerun pass2).
- `make log-lint`: own 0 defects; pre-existing `land-79-lander-r4.md` red only, make exit 1 (evidenced). `lane-finish`: all steps green except whole-tree log-lint pre-existing red, overall exit 1; derived-files clean at final tip (evidenced in final message).

## 10. Tools I did not use, and why

- `make explain` — not_used (rules read from source/tests and brief named exact files)
- `make cost` — not_used (docs/evidence-only pass, no spend decisions)
- `make verdict` — not_run (no trusted lake run at this sha; focused tests + reviewer are the evidence)
- `make lanes` — not_used (isolated lane worktree; no shared-checkout file claim needed)
- `make verify-fast` — not_run (full suite excluded by brief limits)
- `make verify-docs` — not_run (no substantive docs change; worklog only)
- `make land-suite` — not_run (lane limits; host load made heavy suite unreliable)
