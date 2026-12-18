# log-lint-preexisting-1 — repair the pre-existing red tracked worklogs

**Wall clock:** 2026-12-17T21:20:29-05:00 (worktree created) → 2026-12-17T21:40-05:00   **Commands:** ~20   **Guarded seconds:** unknown
**Tip at start:** dc03238a2 (`origin/land/final5`)   **Files touched:** 34 worklogs + this log

## LOG

```jsonl
{"t": "2026-12-17T21:20:29-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 1, "why": "floor: §10 28 red, LOG 27 red, 34 unique tracked logs red (55 defect lines); 111 of 143 had §10, 111 of 143 had ## LOG"}
{"t": null, "stamp": "none", "cmd": "python3 /tmp/llp1_apply.py", "exit": 0, "why": "repaired 34 tracked worklogs: missing §10 rows, missing ## LOG blocks/open rows, ```LOG fences, invalid enum values, lane-start rows; linter and baselines untouched"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python harness/devx/worklog_lint.py", "exit": 0, "why": "tree-wide 0 red: §10 132 of 143 have a block, LOG 133 of 143 have the block"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest harness/devx/tests/test_worklog_lint.py scripts/tests/test_evidence_lane_start.py -q", "exit": 0, "why": "56 passed in 0.40s"}
{"t": null, "stamp": "none", "cmd": "make check-sizes", "exit": 0, "why": "2217 files, 1671 budgets, 0 over budget, 31 over ceiling (recorded debt)"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=origin/land/final5", "exit": 0, "why": "doc sweeps green; 0 python file(s) selected, no linter ran; vulture ratchet skipped (diff touches nothing under backend/app)"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base origin/land/final5", "exit": 0, "why": "no seam touches detected"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "every pin matches this tree; walls-refresh 0 of 4 to re-read"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (after the census/doc re-quote commit)", "exit": 0, "why": "1 of 4 walls to re-read at 80222d545; re-read green in 162.6 s and recorded in scripts/tip_stamps.json; every pin matches"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "81/82 checks pass; the one red is the suite receipt stale at 774fc9ebe (read before this worklog commit) — the lander's make land-suite, forbidden in a lane"}
```

## 1. Where I started, and why there

Read the brief, `harness/devx/worklog_lint.py`, `harness/devx/worklog_log.py`, `docs/harness/WORKLOG.md` and `PREEXISTING-ISSUES.md` row 3, then ran `make log-lint` at the floor in a worktree from `origin/land/final5` (`dc03238a2`). The rule is enforced on the tracked logs under `evidence/worklogs/lanes/`: 143 files, 131 enforced by the §10 rule (48 historical in `worklog_baseline.txt`), 133 enforced by the LOG rule (66 historical in `LOG_BASELINE`).

## 2. The recon that paid, and the recon that did not

The linter's own error lines gave every defect with its fix, so one run produced the exact red table: §10 28 red (21 no block, 4 heading-with-no-row, 3 missing kit rows), LOG 27 red (22 no `## LOG` heading, 5 blocks without a `lane start` row), 34 unique logs, 21 red under both rules. Reading the linter source showed the accepted vocabularies (`not_known | not_needed | blocked | wrong_shape | not_used | not_run | not_present`; `observed | derived | none`) and that the linter only enforces tracked logs, so the repair belongs in the logs.

Recon that did not pay: trying `make log-lint` through the capacity queue while other lanes held CPUs (it waited at the queue); running the linter directly (`.venv/bin/python harness/devx/worklog_lint.py`) was 1 s.

## 3. Decisions, and what decided them

- **Logs only, never the linter or a baseline.** The defects are missing data, not false positives: every red was a log that lacked the block, a kit row, or a `lane start` row, or wrote a value outside the enum. Adding a name to either baseline would have excused a log instead of repairing it.
- **Derive, never invent.** Where a log never names a kit verb, the row is `not_known` with the note "this row was derived from the log's own commands after the lane closed" (the existing quick-honest/settle-display convention). Where the log does record a verb — `product-facts-red` ran `make find`/`make explain`/`make lanes`, `surface-ratchet` ran `make explain`, `land-q62` called `make verdict` unnecessary — the row uses the enum value the log supports (`wrong_shape`, `not_present`, `not_used`, `not_needed`).
- **Missing `## LOG`: use `derived` from the commit that first added the log** (a real anchor), with a command row taken from the log's own prose and stamped `none` where no clock was recorded — the same shape the earlier backfill commit (`7fe276e8c`) used. For the four ` ```LOG ` fences and the two qualified `## LOG (...)` headings, the heading is made `## LOG` alone and the fence `jsonl` (the rule is the heading alone on its line), and the missing `lane start` row is added.
- **Preserve the author's words.** Existing prose stays; repaired bullets are split or augmented rather than deleted (`land-q65`, `quick-clean-tree-sizes-pass2`, `surface-ratchet`, `ci-owner-tests-red-pass2`). `product-facts-red`'s opening row keeps its detail in a `note` and its invalid `not_found`/`used` values become enum values the log supports.

## 4. Dead ends, with their price

- `make log-lint` at floor: the RED list was 55 lines (per-defect) for 34 files; counting lines instead of unique files overstates the work. Price: one `sort`/`dict` pass.
- Forgetting `coverage-fixture-pollution` in the first edit pass left one §10 red after the script (`132 of 143`); the second linter run named it and one appended block fixed it. Price: one 1 s linter run.
- Whole-tree `make verify-static` is red on the base itself at the vulture @60 ratchet: `backend/vulture_baseline.txt` names `backend/app/api/v1/editions.py: unused function 'get_edition_plan'` where the code moved to `edition_plan.py` (and similar renames), so 16 findings read as NEW. Static inputs do not change in this lane: `backend` and `Makefile` are identical to the lane base `dc03238a2` (`git diff dc03238a2 1fd088849 -- backend Makefile` empty), and no product or harness Python changed. The only non-log edits are the three derived pins re-quoted by `rederive.py` and the wall re-read: `docs/projection-layer-design.md` (2+/2-), `evidence/projection/census.json` (2+/2-), and `scripts/tip_stamps.json` (3+/3-) — `git show --numstat 1fd088849 -- . ':!evidence/worklogs/lanes'`; so a diff against the moving `origin/land/final5` (now `9c079cb3b`) is not empty. The lane-scoped `make verify-static-changed BASE=origin/land/final5` was green at the lane tip.

## 5. What I could not find

No baseline entries explain the 36 pinned names absent from this clean worktree (`corpus: 0` — `harness-local/` is gitignored and not carried here); the linter reports them without exiting 2 because the missing names are corpus logs, not tracked ones. No log records which kit verbs a closed lane knew about when the log never mentions them; `not_known` is the honest value, not a reconstruction.

## 6. Where I waited

`make log-lint` at the floor queued behind two other lanes holding all four CPUs (`uv run python harness/bin/observe run` and `parameter_proofs.py`), so direct `.venv/bin/python harness/devx/worklog_lint.py` ran the same check in ~1 s for iteration; the final `make log-lint` ran once the queue cleared.

## 7. What I would delete, and what I would keep

Delete the ` ```LOG ` fence variant that four landing logs wrote in place of a `## LOG` heading — it is neither the heading nor a fence the rule reads. Keep the pinned historical baselines: they record what predated the rules and why old logs are not rewritten.

## 8. What I would tell the next lane, in three lines

1. Run the linter directly in a worktree when the capacity queue is busy; `make log-lint` is the same script with a guard.
2. A missing `## LOG` needs three things: the heading alone, a `jsonl` fence, and a row whose `why` is exactly `lane start`; `stamp: none` is legal when no clock was read.
3. In §10, each of the five kit verbs needs one row with one of the seven enum values; a used verb can take `not_used` or the shape it did not fit.

## 9. Honest numbers

- Floor: 34 tracked logs red (§10 28, LOG 27, 21 under both), 55 defect lines; `§10: 111 of 143 have a block`, `LOG: 111 of 143 logs have the block` — `evidenced` (the two summary lines from `make log-lint` at `dc03238a2`).
- After repair including this log: `§10: 133 of 144 have a block · 0 use an unknown value`, `LOG: 134 of 144 logs have the block`, 0 red under both rules — `evidenced` (linter output in this lane).
- Editing cost: 34 worklogs modified (474 insertions/16 deletions); 551 insertions/16 deletions including this log; no product or harness Python changed — `evidenced` (`git show --numstat 1fd088849 -- .`).
- Census moved by this log: `rederive.py` read the new worklog as a `tip-audit` consumer and moved tip-audit 141 → 142 total and records 91 → 92, re-quoting `docs/projection-layer-design.md` §6 and `evidence/projection/census.json`; no other pin moved — `evidenced` (the rederive diff).
- Checks at the final tree: worklog-lint + lane-start tests 56 passed; `make check-sizes` 0 over budget (31 recorded debt); `make verify-static-changed BASE=origin/land/final5` green; seam check `no seam touches detected`; `rederive.py` every pin matches; after the census/doc re-quote commit 1 wall was re-read green in 162.6 s and recorded in `scripts/tip_stamps.json`; `make tip-audit ARGS=--require-tip` 81/82 with the one red the lander's suite receipt (read at 774fc9ebe) — `evidenced`.

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief and the linter named every file and rule; `sed`/`grep` on the named paths was faster.
- `make explain` — `not_used`: the linter printed each red with its fix; no gate red needed explaining.
- `make cost` — `not_used`: the linter and tests are seconds (linter ~1 s); no heavy command ran.
- `make verdict` — `not_run`: this lane hands off a branch; no merge decision.
- `make lanes` — `not_used`: single worktree `/tmp/wt-llp1`; no shared checkout edited.
