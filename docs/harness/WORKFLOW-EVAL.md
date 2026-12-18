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
figure carries its source; missing data prints NOT MEASURED. `--check` refuses a snapshot whose tip differs
from the floor (`--allow-behind` for an intentional back-check), reports SELF-IMPROVE rows that name landed
work without saying landed, and drops a blocked review from the waiting queue only when
`evidence/workflow/superseded_lanes.json` names a replacement whose merge git proves is an ancestor.

This is the **process** eval (how the workflow runs). The **product** eval (where the reader's wait
goes) is `PERF.md` (`make eval`, `make check-perf`).

## Run it

```
uv run python scripts/workflow_eval.py --write     # derive; write latest.{md,json} + snapshots/<UTC-stamp>.json
uv run python scripts/workflow_eval.py --check     # exit 1 when the committed snapshot no longer matches the tree
uv run python scripts/workflow_eval.py --delta     # what moved since the previous snapshot (by as_of)
uv run python scripts/workflow_eval.py --check --allow-behind  # compare even when the snapshot tip differs from the floor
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

**Stale snapshots are refused, not believed.** `--check` resolves the floor `origin/land/final5` and refuses
(exit 1) whenever the committed snapshot's `tip` differs from the floor tip today — behind, ahead or on
another branch: `workflow_eval: STALE — snapshot at <snapshot-tip>, floor <floor-tip> — run workflow_eval`.
`--allow-behind` skips the refusal and runs the byte/metric comparison, so an intentional back-check still
names the drift. `--check` also prints every SELF-IMPROVE landed-row drift finding (below) to stdout; it is a
report, never a rewrite.

## What it measures, and from where

| area | figures | source |
|---|---|---|
| lanes | landed (git merges), reviewed-clean waiting (raw and after dropping superseded tips), awaiting re-review (after git-verified supersessions), oldest waiting age | `reviews/*.json` + git ancestry of `origin/land/final5` + `evidence/workflow/superseded_lanes.json` |
| review outcomes | blocker rate, blockers mean/median, verdicts, re-review families from `-passN` stems, follow-ups, could-not-check | `reviews/*.json` |
| landing | batch sizes, first-try land-suite rate (batches with no `fix(...)` before their `chore(receipt)`), rerun receipts, receipt delay, last suite receipt | git first-parent history + `evidence/suite_green.json` |
| wall cost | re-read seconds total/mean/per wall, wall refreshes per landing, stale-catch location | `scripts/tip_stamps.json` + `chore(walls)` commits |
| gate health | verify-changed fallback, observer cap hits | **not measured**: `land_check` persists no receipt and the observer `runs` row holds counts, not argv (never a zero; follow-up brief: a per-stage gate row owned by `land_check`) |
| register | SELF-IMPROVE rows that name landed work (a lane or a commit sha) while the fix cell says neither landed, in review nor superseded | `SELF-IMPROVE.md` x git ancestry |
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
say so. It also reports **landed-row drift**: a row whose fix cell names a lane (a whole-token match against
ancestor commit subjects) or a commit sha that is an ancestor of the floor while the cell says neither
landed, in review nor superseded. The finding names the row and the landed work, in `latest.md`, in
`latest.json` (`rot.landed_drift_rows`, `metrics.register.landed_drift`), and on `--check` stdout; the register
prose is never rewritten.

## Supersession ledger, one owner

`evidence/workflow/superseded_lanes.json` (tracked) maps a blocked review lane — its `reviews/<lane>.json`
stem — to the lane whose merge replaced its work, each with `by_sha` (the replacement's reviewed sha) and a
one-line evidence note. `awaiting_rereview` drops a lane only when git proves the recorded `by_sha` is an
ancestor of the floor (`git merge-base --is-ancestor <by_sha> <measured_at>`), so a fresh clone or CI with
no lane refs and no `harness-local` proves every row from tracked data; rows without `by_sha` fall back to
the `lane/<by>` branch tip or `reviews/<by>.json`, and a wrong recorded sha fails instead of falling back.
An unverifiable claim stays counted and is named in `lanes.awaiting_unverified_claims`; populate only claims
provable from git or artefacts. At the
`8b4a44baa` floor 14 blocked lanes were verified superseded (docs-truth and docs-truth-pass2 ->
docs-truth-pass3, lint-imports-gate and lint-imports-gate-pass2b -> lint-imports-gate-redo-1,
telemetry-chain -> telemetry-chain-pass2, legacy-composer-s2-backend -> ...-pass2, and ci-calls-floor,
demo-name-removal, demo-sample-removal, p7-night-dispatch, quick-clean-tree-sizes, selection-cost -> their
`-pass2`; base-reds-fix-pass2 -> base-reds-fix-redo-1 which carried its three 3de1e22e5 doc truth fixes;
base-reds-fix-redo-1-pass2 -> docs-art-direction-recuth-1 which re-cut its one surviving truth edit).
`base-reds-fix` itself and unmerged backend-reds-at-land77-1 stay counted because no artefact proves a
landed replacement for them.

## Thresholds are data

`scripts/workflow_eval_rules.json` holds every threshold (`metric`, `direction`, `limit`, `why` beside
the measured floor value, `floor_metrics` = the snapshot paths `why` cites, `brief` = the recommended rot
brief) and the rot-row -> metric map. `scripts/workflow_eval_floor_snapshot.json` is the tracked
floor-metrics extract of the shipped snapshot (its `as_of` and `tip` are recorded in the file, 34
`floor_metrics` paths across 17 thresholds, including `register.landed_drift`):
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
gate fallback/cap cost (no artefact records it: `land_check` prints its stage lines to stdout and the
observer `runs` row holds counts, not argv, so both gate-health rows stay `not measured` until a
`land_check`-owned gate row exists); reviewer time; whether a `trustworthy` verdict was earned; a
supersession that cannot be proven from git (the claim stays counted). The `hygiene` block is a live reading at write time: `--check` compares the artefact-derived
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
