---
governs: scripts/workflow_eval.py scripts/workflow_eval_evidence.py scripts/workflow_eval_page.py scripts/workflow_eval_rules.json scripts/workflow_eval_floor_snapshot.json
verified: 2026-12-18
---
# WORKFLOW-EVAL — the process eval: is the machine running well, and what moved?

**TL;DR:** `uv run python scripts/workflow_eval.py --write` derives the machine's scorecard from real
artefacts (reviews, git landings/receipts, tip_stamps seconds, suite_green, census, reds,
worklogs, SELF-IMPROVE rows) into the shared checkout's
`harness-local/agent-workflow/records/workflow-eval/latest.{md,json}` plus UTC-timestamped snapshots;
inputs default to the shared checkout's `harness-local/agent-workflow` (resolved by
`harness.core.home.shared_checkout`), never a worktree copy. `--check` refuses drift, `--delta` prints
what moved since the previous run, thresholds are data in `scripts/workflow_eval_rules.json`. Every
figure carries its source; missing data prints NOT MEASURED.

This is the **process** eval (how the workflow runs). The **product** eval (where the reader's wait
goes) is `PERF.md` (`make eval`, `make check-perf`).

## Run it

```
uv run python scripts/workflow_eval.py --write     # derive; write latest.{md,json} + snapshots/<UTC-stamp>.json
uv run python scripts/workflow_eval.py --check     # exit 1 when the committed snapshot no longer matches the tree
uv run python scripts/workflow_eval.py --delta     # what moved since the previous snapshot (by as_of)
```

**Shared inputs, not the worktree copy.** `harness-local/` is untracked and copied per worktree, so reading
this checkout's copy silently freezes the scorecard against whatever the worktree held when it was created
(review `workflow-eval-1`: 150 reviews in the snapshot vs 154 in the shared store). The input root defaults
to `harness.core.home.shared_checkout()/harness-local/agent-workflow`; that owner reads
`<git-dir>/tea-shared-checkout` (registered by the first checkout with a lake) and falls back to the clone
root. On this machine it resolves to `/Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow` —
the git main worktree `thedailytea` has no lake and only a stub store, so `git worktree list` /
`--git-common-dir` alone would pick the wrong checkout. `--root <checkout>` names the checkout whose
tracked artefacts and git history are measured (default: this worktree); `--inputs <agent-workflow dir>`
overrides the shared input root for scratch runs and is refused (exit 2) when it points at a linked
worktree's local copy; `--records` defaults to `<inputs>/records/workflow-eval`. `--ref` (default
`origin/land/final5`), `--rules` and `--now` exist for tests and re-runs. `--check` re-derives at the
snapshot's own `as_of`: review verdicts whose file mtime is after `as_of` join the next snapshot rather
than reding this one (the snapshot is a point-in-time record of the shared store).

## What it measures, and from where

| area | figures | source |
|---|---|---|
| lanes | landed (git merges), reviewed-clean waiting (raw and after dropping superseded tips), awaiting re-review, oldest waiting age | `harness-local/agent-workflow/reviews/*.json` + git ancestry of `origin/land/final5` |
| review outcomes | blocker rate, blockers mean/median, verdicts, re-review families from `-passN` stems, follow-ups, could-not-check | `reviews/*.json` |
| landing | batch sizes, first-try land-suite rate (batches with no `fix(...)` before their `chore(receipt)`), rerun receipts, receipt delay, last suite receipt | git first-parent history + `evidence/suite_green.json` |
| wall cost | re-read seconds total/mean/per wall, wall refreshes per landing, stale-catch location | `scripts/tip_stamps.json` + `chore(walls)` commits |
| gate health | verify-changed fallback, observer cap hits | **not measured**: `land_check` persists no receipt (never a zero) |
| debt | over-ceiling/named-debt/over-budget files, reds ledger (open/fixed/accepted/expired), pre-existing issues, census/reachable/EXPECTED, context-budget pins | `check_sizes.tracked_files`, `evidence/reds.jsonl`, `PREEXISTING-ISSUES.md`, `census.json`, `reachable_pins.json`, `context-budget-baseline.json` |
| docs | verified, expired, stale, unverified | `check_doc_freshness` x git |
| worklogs | files, LOG/§10 presence, landed coverage, observed wall seconds | `evidence/worklogs/lanes/*.md` |
| conflicts | lanes conflicting, trial events, top conflict files | `records/data/land-76-recon.json` |
| escapes | post-receipt `fix(...)` commits per landed lane (proxy) | git first-parent |
| hygiene | branches, lane branches, worktrees, free disk | live `git` + disk at write time |

Outputs: `latest.md` (the scoreboard, deltas vs the previous snapshot, top 3 rot risks from
`alerts`), `latest.json` (the same figures as data), `snapshots/<UTC-timestamp>.json` (one per run, so
same-day runs both survive and `--delta` compares to the previous run by `as_of`). The rot section reads
`SELF-IMPROVE.md`'s rows and repeats each row's own fix cell; it never claims a row is fixed that does not
say so.

## Thresholds are data

`scripts/workflow_eval_rules.json` holds every threshold (`metric`, `direction`, `limit`, `why` beside
the measured floor value, `floor_metrics` = the snapshot paths `why` cites, `brief` = the recommended rot
brief) and the rot-row -> metric map. `scripts/workflow_eval_floor_snapshot.json` is the tracked
floor-metrics extract of the shipped snapshot (`as_of 2026-12-18T11:15:58Z`, 33 `floor_metrics` paths):
`test_workflow_eval.py` reads that extract so the why-drift guard runs in CI and fresh clones instead of
skipping when the untracked shared store is absent, and it fails when any number in `why` no longer matches
the floor snapshot at its printed precision, so a floor value cannot drift. When the shared store is
present, `test_floor_snapshot_copy_matches_the_shipped_shared_snapshot` also reds if any extract leaf and
the shipped timestamped snapshot at the same `as_of` disagree, or if a rules `floor_metrics` path is absent. A breach or a
near-miss (ratio >= 0.8) ranks into the top 3; a zero-limit target reports a breach with ratio capped at
1.0 so it cannot mask a proportional breach, and `hygiene.*` rows are `informational` sanitation alarms
(policy stated in `why`) excluded from the top-3 rot risks. Moving a limit is a rot brief, not a quiet
edit.

## What it cannot see

A lane that failed and left no review or worklog; a defect fixed inside a lane branch before landing;
gate fallback/cap cost (no artefact records it); reviewer time; whether a `trustworthy` verdict was
earned. The `hygiene` block is a live reading at write time: `--check` compares the artefact-derived
metrics (and `latest.md` bytes) and excludes `hygiene` by name. The escape figure is a proxy: a
post-receipt `fix(...)` commit is work that reopened a tree the land-suite had called green. The
instrument's own red-first runs for pass1/pass2 are recorded in
`evidence/worklogs/lanes/workflow-eval-1*.md` but cannot be replayed from git: the tests and scripts
landed in one commit (`f649970b7`, `199de0dc2`), so only the worklog LOG claims the pre-fix failure — an
honest provenance gap, never counted as verification. `workflow-eval-followups-1` closed the portability
gap (tracked floor snapshot; replayable red-first commit `bf288df77` where the why tests failed before
the copy existed) and the refusal-branch ownership gap (mutation proof: neutering the branch reds the
test, logged in that lane's worklog; the branch itself predated the test).

## The second user

The page has two consumers today: the manager reads `latest.md` after a landing batch, and
`--delta` is the one command for "what changed since yesterday". A second caller can reuse
`derive()` (data) or `scoreboard()` (page) without re-deriving a number; a new metric is one derive
function in `scripts/workflow_eval_evidence.py` (or `scripts/workflow_eval.py`), one row in
`scoreboard()`'s `_sections` (`scripts/workflow_eval_page.py`) and one threshold row in the rules file.
