# workflow-eval-1-pass2 — work log

**Wall clock:** 2026-12-18T~09:50-11:00 UTC   **Commands:** in the LOG block
**Tip at start:** 08386e4eb (branch `lane/workflow-eval-1` @ 7f15e376d already contained origin/land/final5)
**Tip at end:** (this commit)

## LOG

```jsonl
{"t": "2026-12-18T09:59:21+00:00", "stamp": "observed", "cmd": "git coworktree add -b lane/workflow-eval-1-pass2 /tmp/wt-wfe1p2 lane/workflow-eval-1; git merge --no-edit origin/land/final5", "exit": 0, "why": "lane start"}
{"t": "~10:04", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_workflow_eval.py -q", "exit": 1, "why": "red first: 6 failed, 5 passed (shared inputs, why-floor, zero-limit, informational, same-day delta)"}
{"t": "2026-12-18T10:10:13+00:00", "stamp": "observed", "cmd": "uv run python scripts/workflow_eval.py --write --records /tmp/wfe1p2-scratch", "exit": 0, "why": "write reads shared inputs by default"}
{"t": "~10:10", "stamp": "derived", "cmd": "uv run python scripts/workflow_eval.py --check --records /tmp/wfe1p2-scratch", "exit": 0, "why": "check green"}
{"t": "2026-12-18T10:11:45+00:00", "stamp": "observed", "cmd": "uv run python scripts/workflow_eval.py --write --records /Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow/records/workflow-eval", "exit": 0, "why": "shared snapshot: 157 reviews, 10 SELF-IMPROVE rows"}
{"t": "~10:15", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_workflow_eval.py -q", "exit": 0, "why": "11 passed after code+rules"}
{"t": "~10:18", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_scripts_inventory.py scripts/tests/test_explain_targets.py scripts/tests/test_tool_inventory.py scripts/tests/test_reachable.py scripts/tests/test_blind_inventory.py -q", "exit": 1, "why": "1 failed: scripts_inventory drifted after module edits"}
{"t": "~10:20", "stamp": "derived", "cmd": "uv run python scripts/scripts_inventory.py --write", "exit": 0, "why": "re-derive inventory"}
{"t": "~10:21", "stamp": "derived", "cmd": "uv run python scripts/scripts_inventory.py --write; uv run python scripts/static_delta.py --base 08386e4eb; uv run python scripts/check_sizes.py --changed 08386e4eb; uv run harness/bin/harness.py check --fail-on-seam --base 08386e4eb", "exit": 0, "why": "static delta PASS, sizes 0 over, no seam"}
{"t": "~10:23", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_check_doc_freshness.py scripts/tests/test_harness_docs.py scripts/tests/test_context_map.py scripts/tests/test_projection_census.py -q", "exit": 0, "why": "58 passed"}
{"t": "~10:25", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "every pin matches at a1b0c607d (0 of 4 walls to re-read)"}
{"t": "~10:26", "stamp": "derived", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "86/87: sole red is the lander's suite receipt; 0 of 4 walls STALE"}
{"t": "~10:27", "stamp": "derived", "cmd": "uv run python scripts/workflow_eval.py --write --records /tmp/wfe1p2-delta --now 2026-12-18T10:00:00Z; --write --now 2026-12-18T12:30:00Z; --delta", "exit": 0, "why": "same-day snapshots survive and delta sees the previous run"}
{"t": "2026-12-18T10:37:49+00:00", "stamp": "observed", "cmd": "uv run python scripts/verify_changed.py --base 08386e4eb", "exit": 0, "why": "green: 67 passed, 1 skipped, 7 files, 239.7 s (static 18.4 s + tests 218.0 s)"}
{"t": "2026-12-18T10:41:55+00:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_scripts_inventory.py -q", "exit": 0, "why": "18 passed after inventory re-derive"}
```

## 1. Where I started, and why there

Clean worktree `/tmp/wt-wfe1p2` from `lane/workflow-eval-1` @ `7f15e376d` (its `.git` pointer mtime reads 09:59:21 UTC, the lane-start anchor); `origin/land/final5`
(`08386e4eb`) was already an ancestor, so the merge was a no-op and the floor stayed `08386e4eb`.
OptMem skipped. Read HEAD.md, the three HOWTO pages, the pass2 brief, the shared review
`reviews/workflow-eval-1.json` (2 blockers + 5 followups), the prior worklog + STATE, and the
three workflow_eval modules, rules, tests and WORKFLOW-EVAL.md.

## 2. Premises corrected against the tree

- **Shared store is not the git main worktree.** The brief suggested resolving via `git worktree list` /
  `--git-common-dir`; on this machine that names `/Users/dkat/Documents/cs/thedailytea` as the main
  worktree, but it has no visibility lake, only 2 files under `reviews/` and no `SELF-IMPROVE.md`. The
  shared store is `/Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow`, recorded in
  `<git-dir>/tea-shared-checkout` and read by the existing owner `harness.core.home.shared_checkout`.
  Used that seam (one owner) instead of re-deriving git paths; documented the trap in WORKFLOW-EVAL.md.
- **Live shared counts differ from the review's numbers, and kept moving during the lane.** The first
  shared write (10:11:45Z) saw **157** JSON verdicts, **44** blocked (rate 0.2803), oldest waiting
  **1.66 d**, awaiting re-review **24**, rereview families **41/104** and SELF-IMPROVE **10** rows
  (worktree copy: 150 / 9). The shipped snapshot (as_of **11:15:58Z**) has **159** reviews, **45**
  blocked (rate **0.283**), oldest waiting **1.70 d**, awaiting re-review **25**, rereview families
  **43/104** (0.4135), worklogs **179** files, SELF-IMPROVE **11** rows (row 11 arrived mid-lane), and
  live hygiene 410 worktrees / 980 branches / 12.9 GB free. Every figure was recomputed from the
  shared store, never copied from the review (interim writes at 10:55 and 11:13 saw 158/11 and
  159/11; --check stayed green after each because later reviews are excluded by mtime).
- **`--records` was only half the rot.** Default records now follow `<inputs>/records/workflow-eval`,
  so `--write` from a lane worktree needs no flags and cannot write into the worktree copy. Explicit
  `--inputs` pointing at a linked worktree's `harness-local/agent-workflow` exits 2 naming the shared
  store; a linked worktree that resolves as its own shared checkout (local lake) is also refused.
- **Same-day snapshots needed content timestamps, not just filenames.** `previous_snapshot` now compares
  each snapshot's own `as_of` timestamp, and snapshots are named `<YYYY-MM-DDTHHMMSSZ>.json`; the stale
  date-only `snapshots/2026-12-18.json` (150 reviews / 9 rows, derived from a worktree copy) was removed.
- **`--check` had to be true "as of" its snapshot.** Reviews keep arriving in the shared store every few
  minutes (158 JSON verdicts by the final write; two arrived during this lane). `derive_reviews` now
  ignores verdict files whose mtime is after `as_of`, so a point-in-time snapshot reproduces later
  instead of reding on future arrivals; test fixtures age their review files to a fixed 2026-12-01 so the
  suite is stable whenever it runs.
- **Why floors had to become machine-checked.** Added `floor_metrics` to all 16 threshold rows, fixed
  the six drifted `why` values (oldest waiting 1.66, wall 484.3/346.7 s, docs 16/601, worktrees 397,
  branches 973, free disk 14.6 GB at the shipped snapshot), and added a test that every number in
  `why` matches the shipped snapshot metric at its printed precision. Hygiene rows now carry a policy
  and `informational: true` (excluded from top-3 rot risks); zero-limit ratios are capped at 1.0 so
  `debt.reds.live_open` no longer outranks proportional breaches by construction.

## 3. Dead ends and their price

- Ruff E501 + format on the new test/docstring lines: ~2 min; fixed and re-derived `scripts_inventory.json`.
- `verify_changed.py` in the foreground hit the capacity guard behind other lanes (one 560 s wait while
  queued behind `observe run` holders); the same command run detached finished in 239.7 s (green).
  Nothing was spent twice except wall time.
- `scripts_inventory.json` drifted on lines/callers after the module edits; one re-derive fixed it
  (the doc caller appeared because `governs:` now names `workflow_eval_evidence.py`).
- The test file crossed the 700-line ceiling (703) after adding the mtime-cutoff aging helper; split the
  fixture builder into `scripts/tests/workflow_eval_fixtures.py` (337 + 398 lines) rather than raising
  the ceiling, then re-derived inventory and reran 66 derived tests.

## 4. What I could not find

- **Red-first provenance is still claimed, not replayable from git.** This lane committed the failing
  tests and the fix in one commit (`199de0dc2`) as well, so git cannot replay the 6-failed/5-passed red
  run at ~10:04 UTC; only the LOG row above records it. The prior lane's `f649970b7` same-commit shape
  is unchanged history; WORKFLOW-EVAL.md now states that gap rather than implying verification.
- No artefact records verify-changed fallback/cap costs; unchanged NOT MEASURED rows.
- The shared store's hygiene numbers are live at write time; the shipped snapshot freezes one reading
  and the rules' hygiene `why` matches that frozen snapshot (next write may move them).

## 5. One deletion I believe in

Removed the stale date-only snapshot
`harness-local/agent-workflow/records/workflow-eval/snapshots/2026-12-18.json` (derived from the
worktree copy: 150 reviews, 9 SELF-IMPROVE rows, 16 divergences from the shared store). Keeping it
would have made `--delta` compare the corrected snapshot to a wrong one and would have hidden same-day
runs; timestamped snapshots plus removal keep the trend honest.

## 6. Three lines for the next lane

- Run `uv run python scripts/workflow_eval.py --write` with no path flags: inputs and records default to
  `harness.core.home.shared_checkout()/harness-local/agent-workflow`; `--root` only picks the checkout
  whose tracked files and git history are measured.
- To add a metric: one derive function (`workflow_eval_evidence.py` or `workflow_eval.py`), one row in
  `scoreboard()`'s `_sections`, one threshold row in `scripts/workflow_eval_rules.json` with
  `floor_metrics` so the why-drift test pins it to the shipped snapshot; test fixtures live in
  `scripts/tests/workflow_eval_fixtures.py` so the test file stays under the 700-line ceiling.
- Snapshots are `snapshots/<UTC-timestamp>.json`; `--delta` compares by `as_of`. Hygiene rows are
  informational (policy in `why`, excluded from top rot risks) and zero-limit ratios cap at 1.0.

## 7. Checks run (commands and counts)

- `uv run pytest scripts/tests/test_workflow_eval.py -q` — red first: **6 failed, 5 passed**; after the
  fix **11 passed**.
- `uv run pytest scripts/tests/test_scripts_inventory.py scripts/tests/test_explain_targets.py scripts/tests/test_tool_inventory.py scripts/tests/test_reachable.py scripts/tests/test_blind_inventory.py -q` — **67 passed, 1 failed** (inventory drift) then re-derived; `test_scripts_inventory.py` alone **18 passed**.
- `uv run pytest scripts/tests/test_check_doc_freshness.py scripts/tests/test_harness_docs.py scripts/tests/test_context_map.py scripts/tests/test_projection_census.py -q` — **58 passed**.
- `uv run python scripts/static_delta.py --base 08386e4eb` — **PASS**, new 0, pre-existing 0.
- `uv run python scripts/check_sizes.py --changed 08386e4eb` — 6 changed files, **0 over budget, 0 over ceiling**.
- `uv run harness/bin/harness.py check --fail-on-seam --base 08386e4eb` — **no seam touches**, exit 0.
- `uv run python scripts/verify_changed.py --base 08386e4eb` — **green: 67 passed, 1 skipped, 0 failed, 7 selected files, 239.7 s** (static 18.4 s + tests 218.0 s; detached behind capacity guard).
- `uv run python scripts/workflow_eval.py --write|--check|--delta` on a scratch store and the shared
  store — write/check green (shipped snapshot `as_of 2026-12-18T11:15:58Z`, 159 reviews, 11
  SELF-IMPROVE rows, inputs `/Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow`),
  same-day delta `2026-12-18T12:30:00Z vs 2026-12-18T10:00:00Z` showed
  `lanes.oldest_waiting_days: 1.65 -> 1.76 (+0.11)`; shared delta compared same-day timestamps
  (`10:55:21Z vs 10:54:45Z` showed `hygiene.worktrees: 403 -> 402`; final pair printed
  `nothing moved since the previous snapshot`).
- `uv run python scripts/rederive.py` — after the fixture split moved `evidence/projection/census.json`,
  rederive refreshed census/projection quotes/size pin and marked the sabotage wall stale (census is one
  of its 41 inputs); `make sabotage` re-read **64/64 guards bit in 409.7 s** at `9d510b206`, committed
  as `41722c761`; rederive at `41722c761`: **every pin matches this tree**, 0 of 4 walls to re-read,
  report --check green. Wall total is now 547.3 s (sabotage 409.7 s).
- `uv run python scripts/tip_audit.py --require-tip` — 0 of 4 walls STALE at `41722c761`; the tree's
  only wall/suite red is the lander's `evidence/suite_green.json` receipt (read at `279863bc7d35`).
- Line counts at final tree: `workflow_eval.py` 654, `workflow_eval_evidence.py` 325,
  `workflow_eval_page.py` 471, `test_workflow_eval.py` 337 + `workflow_eval_fixtures.py` 398 (all under
  the 700-line ceiling; the test fixture module was split out when the test file reached 703).

## 8. Estimates (tagged)

- `workflow_eval.py --write` at the shared store: ~2.5 s (evidenced, observed).
- `--check` re-derives the same and compares: ~2.5 s (evidenced).
- `verify_changed.py` scoped run: 239.7 s under shared-machine load (evidenced, observed; queued
  behind capacity guard for part of it).
- Fix avoids a class of wrong snapshots (worktree copy) rather than one snapshot; measurement is the
  red-first test with a linked worktree whose stale copy has 1 review vs 7 shared (evidenced).

## 10. Tools I did not use, and why

- `make find` — not_used: the brief named every artefact path; one `ls` answered.
- `make explain` — not_used: read the owning tests and scripts directly; the diff's gates were named in the brief.
- `make cost` — not_run: widest command here is pytest/verify-changed already recorded at 1251 MB peak.
- `make verdict` — not_needed: no merge or push; the lander decides.
- `make lanes` — not_used: single lane worktree; shared outputs are gitignored records only.

## Addendum — final-tip timing and provenance (workflow-eval-followups-1)

- The committed §7 bullet records the pass2 run at `a1b0c607d`: green 67 passed, 1 skipped, 0 failed,
  7 selected files, 239.7 s. A rerun at the pass2 final tip `0a8577f81` is green **67 passed, 1 skipped,
  0 failed, 7 selected files, 244.2 s** (static 30.3 s + tests 208.0 s), observed by the reviewer in
  `reviews/workflow-eval-1-pass2.json`. The brief's quoted 251.2 s has no receipt in git or the log and
  is not claimed here.
- Red-first provenance: pass2's failing tests and fix landed together in `199de0dc2`, so only the LOG
  row above records the 6-failed/5-passed run; this is disclosed in §4 and `docs/harness/WORKFLOW-EVAL.md`.
  Followup lane `workflow-eval-followups-1` keeps a replayable red-first commit (`bf288df77`) for the
  portable floor guard and a logged mutation proof for the refusal test (the branch predated it).
