# workflow-eval-truth-1 — work log

## LOG

```jsonl
{"t": "2026-12-18T20:14:18Z", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git fetch origin land/final5; git rev-parse origin/land/final5", "exit": 0, "why": "floor"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/workflow-eval-truth-1 /tmp/wt-wet1 origin/land/final5", "exit": 0, "why": "lane-start"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_workflow_eval.py -q", "exit": 0, "why": "baseline"}
{"t": "2026-12-18T20:14:18Z", "stamp": "observed", "cmd": "date -u +%Y-%m-%dT%H:%M:%SZ", "exit": 0, "why": "clock anchor"}
{"t": null, "stamp": "none", "cmd": "python3 /tmp/probe_wet1.py (ancestor commit subjects vs SELF-IMPROVE fix cells)", "exit": 0, "why": "measure drift"}
{"t": null, "stamp": "none", "cmd": "python3 /tmp/sup_wet1.py (12 candidate lane pairs vs floor ancestry)", "exit": 0, "why": "verify supersession"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_workflow_eval.py -q (red-first, 3 new tests)", "exit": 1, "why": "red"}
{"t": null, "stamp": "none", "cmd": "git add scripts/tests/test_workflow_eval.py && git commit (red tests ffc7b8181)", "exit": 0, "why": "red-commit"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_workflow_eval.py -q (after implementation)", "exit": 0, "why": "green"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed", "exit": 1, "why": "sizes"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/workflow_eval.py --write --records /tmp/wet1-records", "exit": 0, "why": "scratch-derive"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_workflow_eval.py -q (after splitting derive_reviews into workflow_eval_evidence.py)", "exit": 0, "why": "green"}
```

**Wall clock:** unobserved start -> 2026-12-18T20:30Z   **Commands:** ~40   **Guarded seconds:** unknown
**Tip at start:** 8b4a44baa   **Tip at end:** 1036644e4 (pre-worklog commit; final sha in the report)   **Files touched:** 7

## 1. Where I started, and why there

The brief, HEAD.md, HOWTO-change.md, HOWTO-report.md, docs/harness/WORKFLOW-EVAL.md, the three
scripts/workflow_eval*.py, workflow_eval_rules.json, workflow_eval_floor_snapshot.json,
scripts/tests/test_workflow_eval*.py, the shared harness-local SELF-IMPROVE.md, the shared
reviews/*.json and first-parent git history at floor 8b4a44baa. Baseline: 13 passed in 14.97 s.

## 2. The recon that paid, and the recon that did not

- **Paid:** the shared store is the input root (`harness.core.home.shared_checkout`), so SELF-IMPROVE
  and reviews read from /Users/dkat/Documents/cs/tea-pgstack while git reads the lane worktree; the
  old latest.md was written at tip 3b048f13b (as_of 2026-12-18T14:44:34Z).
- **Paid:** land-77 merged lanes as `Merge commit '<sha>' into land/77`, so a lane's merge subject
  does NOT contain `lane/<name>`; detection must use all ancestor commit subjects (the lane's
  worklog commit names it) or branch-tip/sha ancestry. A first-parent-only lane-name match found 2 of
  5 known landed rows and missed walls-refresh-orphan-safe-1, worklog-census-decouple-1,
  land-precheck-merged-1, verify-changed-skip-blind-1 and small-guards-1.
- **Paid:** 12 of the 15 awaiting blocked lanes have a replacement whose reviewed sha is an ancestor
  of 8b4a44baa; docs-truth-pass3's worklog line 12 (`git cherry-pick 7d95332c6..lane/docs-truth-pass2`)
  is the artefact proving it absorbed pass2.
- **Bought nothing:** a plain `ls reviews | grep` listing (zero rows; the shared reviews dir is
  177 files and alphabetical scan beats my filter), and a first pass grepping backticked tokens
  without the numeric-suffix pin (matched `verify-changed`, `scope`, `pass2` as "lanes").

## 3. Decisions, and what decided them

- **Freshness refusal in `check_snapshot`:** a single early return before the diff, message
  `workflow_eval: STALE — snapshot at <tip>, floor <tip> — run workflow_eval`; `--allow-behind` skips
  only the refusal so the byte/metric diff still speaks. Kept the exit code contract (1 = stale/drift).
- **Register drift metric `register.landed_drift`:** a threshold rule (limit 0) plus a page row, a
  `rot.landed_drift_rows` list in the JSON and findings printed on `--check` stdout. Lane tokens are
  backticked kebab names ending in a number or passN; shas are 7-40 hex checked with
  `git merge-base --is-ancestor`; a cell containing landed / in review / superseded is cleared.
- **Supersession ledger path:** `evidence/workflow/superseded_lanes.json` (tracked, one owner, keys
  are review file stems). Verification prefers the `lane/<by>` branch tip, then `reviews/<by>.json`'s sha;
  anything unproven stays counted and is named in `lanes.awaiting_unverified_claims`.
- **Gate-health blanks stay blank:** `scripts/land_check.py` prints its stage lines to stdout and
  persists no receipt; the observer `runs` table columns are `run_id, started_at, finished_at, stage,
  exit_code, verdict, passed, failed, skipped, xfail, host` (measured in schema.py) — no argv, and the
  observer wraps land-suite only. Adding a tracked ledger would be noise; the honest fix is a
  `land_check`-owned gate row (follow-up in the report).
- **Split, not compress:** `workflow_eval.py` hit 769 lines > 700 ceiling after the additions, so
  `derive_reviews` + the ledger helpers + `Unmeasured` moved into `workflow_eval_evidence.py`
  (607 / 537 lines at the reviewed tip, corrected in pass 2 — the earlier 611 / 543 figure was stale;
  542 after pass 2's whole-token helper). A fresh check_sizes --changed later is the receipt.

## 4. Dead ends, with their price

- **First-parent lane-name regex for landed detection:** 2 of 5 known landed rows matched; 3 commits
  of recon. Replaced by ancestor commit-subject token search + sha ancestry.
- **Testing drift with a commit after reviews exist:** `_commit` runs `git add -A`, so the untracked
  fixture reviews were committed onto the branch and re-checked with a fresh mtime; the fixture
  refused with "no review verdicts ... at or before as_of". Fixed by re-aging reviews after the
  branch hops (1 test run, 35 s).
- **Assuming `backend-reds-at-land77-1` would replace `backend-freshclone-7-reds-1`:** no review JSON
  exists for the blocked lane, so it was never counted in awaiting_rereview; no ledger row needed.

## 5. What I could not find

- Any durable record of a verify-changed whole-suite fallback or an observer cap exit (124 /
  memguard). `runs` holds counts, not argv; `evidence/reds.jsonl` carries reds about cap issues, not
  cap incidents. A tool would have to print, per land-check run, the stage, whether verify_changed
  selected a subset or the whole suite, and the kill reason — then both gate-health rows become one
  derivation and no prose.
- A git-provable replacement for the base-reds-fix family: their branch tips are not ancestors of the
  floor and no artefact names a lane that carried their docs fixes; left out of the ledger.

## 6. Where I waited

- `uv run pytest scripts/tests/test_workflow_eval.py` 14.97 s at the floor, 42.26 s / 68.42 s after
  adding 3 tests (fixture git repos dominate). No wait >= 30 s beyond the test runs.

## 7. What I would delete, and what I would keep

- **Delete:** the duplicate `_json`/`_r`/`_git` helpers that now live in both workflow_eval.py and
  workflow_eval_evidence.py — this lane needed the split but not a wider refactor.
- **Keep:** `workflow_eval_floor_snapshot.json` — the portable why-drift guard is the only reason the
  rules' measured numbers are checked on fresh clones.

## 8. What I would tell the next lane, in three lines

1. The lane merge subject in land-77 is `Merge commit '<sha>'`, not `lane/<name>`: never detect a
   landed lane from the first-parent merge subject alone.
2. Run `uv run python scripts/workflow_eval.py --write` from the shared checkout after landing; a
   snapshot whose tip is behind the floor now exits 1 with `snapshot at ..., floor ... — run workflow_eval`.
3. Adding a metric is three edits: derive (evidence.py), a row in `_sections` (page.py), a threshold
   with `floor_metrics` (rules.json) and a refreshed `workflow_eval_floor_snapshot.json`.

## 9. Honest numbers

**Provenance note:** the LOG block opens with the first clock reading I observed (`date -u`,
2026-12-18T20:14:18Z); the lane itself started earlier, untimed, and no minute is invented for it.

- 3 red-first tests failed before the implementation and pass after: **evidenced** (red commit
  ffc7b8181, green commit 95acd6857, 16 passed).
- 12 supersession claims verified by review-sha ancestry at 8b4a44baa: **evidenced**
  (superseded_lanes.json + git merge-base).
- 1 SELF-IMPROVE landed-row drift at the floor (row 8, `eval-loop-followups-2-pass2`): **evidenced**
  (git log shows docs(lane) commits for that lane in the floor's ancestry; the fix cell says neither
  landed, in review nor superseded).
- 2 gate-health metrics remain blank: **evidenced** (schema.py runs columns; land_check.py prints only).
- Seconds saved by the new refusal: **unevidenced** (no stale-check run to time; the first real
  stale snapshot tonight would have been caught only by reading latest.md).

## 10. Tools I did not use, and why (an enum, not a feeling)

- make find — not_used (git grep and ls on a known file list)
- make explain — not_used (gates were not failing; owning tests are direct)
- make cost — not_used (no run above ~70 s; no pytest suite started)
- make verdict — not_run (nothing red outside the three new tests, proven by running them)
- make lanes CLAIM — not_used (single-lane worktree, no overlapping edit seen)
- make lane-start — not_present (not invoked; worklog written at the end from the LOG block)
