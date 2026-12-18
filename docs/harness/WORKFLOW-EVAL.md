---
governs: scripts/workflow_eval.py scripts/workflow_eval_page.py scripts/workflow_eval_rules.json
verified: 2026-12-18
---
# WORKFLOW-EVAL — the process eval: is the machine running well, and what moved?

**TL;DR:** `uv run python scripts/workflow_eval.py --write` derives the machine's scorecard from real
artefacts (reviews, git landings/receipts, tip_stamps seconds, suite_green, census, reds,
worklogs, SELF-IMPROVE rows) into `harness-local/agent-workflow/records/workflow-eval/latest.{md,json}`
plus dated snapshots; `--check` refuses drift, `--delta` prints what moved, thresholds are data in
`scripts/workflow_eval_rules.json`. Every figure carries its source; missing data prints NOT MEASURED.

This is the **process** eval (how the workflow runs). The **product** eval (where the reader's wait
goes) is `PERF.md` (`make eval`, `make check-perf`).

## Run it

```
uv run python scripts/workflow_eval.py --write     # derive; write latest.{md,json} + snapshots/<date>.json
uv run python scripts/workflow_eval.py --check     # exit 1 when the committed snapshot no longer matches the tree
uv run python scripts/workflow_eval.py --delta     # what moved since the previous dated snapshot
```

In a **lane worktree** pass `--records /Users/.../thedailytea/harness-local/agent-workflow/records/workflow-eval`
(the records store is shared with the main clone; `harness-local/` is untracked and copied per worktree).
`--root`, `--ref` (default `origin/land/final5`), `--rules` and `--now` exist for tests and re-runs.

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
`alerts`), `latest.json` (the same figures as data), `snapshots/<DATE>.json` (one per run, so the
trend survives). The rot section reads `SELF-IMPROVE.md`'s rows and repeats each row's own fix cell;
it never claims a row is fixed that does not say so.

## Thresholds are data

`scripts/workflow_eval_rules.json` holds every threshold (`metric`, `direction`, `limit`, `why` beside
the measured floor value, `brief` = the recommended rot brief) and the rot-row -> metric map. A breach
or a near-miss (ratio >= 0.8) ranks into the top 3. Moving a limit is a rot brief, not a quiet edit.

## What it cannot see

A lane that failed and left no review or worklog; a defect fixed inside a lane branch before landing;
gate fallback/cap cost (no artefact records it); reviewer time; whether a `trustworthy` verdict was
earned. The `hygiene` block is a live reading at write time: `--check` compares the artefact-derived
metrics (and `latest.md` bytes) and excludes `hygiene` by name. The escape figure is a proxy: a
post-receipt `fix(...)` commit is work that reopened a tree the land-suite had called green.

## The second user

The page has two consumers today: the manager reads `latest.md` after a landing batch, and
`--delta` is the one command for "what changed since yesterday". A second caller can reuse
`derive()` (data) or `scoreboard()` (page) without re-deriving a number; a new metric is one
function in `scripts/workflow_eval.py` plus one threshold row in the rules file.
