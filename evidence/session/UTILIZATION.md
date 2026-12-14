# Utilization study — is the kit reached for, where is it skipped, which class dominates

**Sample: 15 lane work logs** (`harness-local/agent-workflow/evidence/worklogs/lanes/`, 152 689 B,
pin digest `4772f1d9fd4a50b2`, also in `evidence/session/aggregate.json`) against **310 lane branches**
that exist in the repo. Counts only: no prompt, command line or file
content is copied from a log.

Reproduce: `make session-report ARGS="--worklogs harness-local/agent-workflow/evidence/worklogs/lanes --known-lanes 310"`
— the per-lane rows are `--json` → `study.lanes`.

## The three answers

1. **Is it reached for?** No — it is the lane's first move in 3 of
   15 readable lanes (20%), and
   7 of 15 work logs never considered it at all.
2. **Where is it skipped?** Inside lanes that did use it: 39 skip rows across
   8 lanes, and every `not_known` names the page that failed to say so.
3. **Which class dominates — that class IS the fix.** `not_needed` at
   20 of 39 rows, and it is a *correct choice*, not a
   defect: the fix is to stop counting a lane that decided a verb was unnecessary as a miss. The
   class that is a real defect is `not_known` (10 rows, each naming a
   page in `HEAD.md`), and `wrong_shape` (7 rows, each naming a verb
   whose interface did not fit).

## Totals

| column | value |
|---|---|
| work logs read | 15 |
| with a §10 row | 8 |
| **silent** (no §10 row: never considered the kit) | **7 of 15** |
| **silent entirely** (lane branches that left no work log) | **295 of 310** |
| first move `routed` / `re-derived` / `unknown` | 3 / 12 / 0 |
| skip rows | 39 over 8 lanes |
| verbs named (mentions, not uses) | find 15 · verdict 18 · cost 18 · lanes 30 · evidence 4 |
| skip classes | not_known 10 · not_needed 20 · blocked 2 · wrong_shape 7 |

`routed share` has **no denominator** for 12 of 15 lanes: only 3 work logs keep the
`LOG` jsonl block (`ci-coverage` 54 rows, `devx-synthesis` 24, `doc-etude` 6), so their share is
`null` + `missing`, never 0. The last column below is a **mentions proxy** (backticked commands in
the whole log), labelled because a mention is not a run.

## Per lane

| lane | first move | first repo-fact command | verbs named | skip classes | routed share (mentions) |
|---|---|---|---|---|---|
| `capacity` | routed | `make verify-static` | find1/verdict1/cost1 | not_·2 not_·3 wron·1 | 0.8 |
| `ci-coverage` | re-derived | `gh run list --workflow=nightly.yml --event=push` | verdict2/lanes5 | — (no §10) | 0.238 |
| `devx-synthesis` | re-derived | `git ls-tree -r` | cost5/lanes3 | — (no §10) | 0.333 |
| `doc-etude` | routed | `make lanes` | find3/verdict1/cost1/lanes3 | not_·2 wron·1 | 0.667 |
| `friction-fixes` | routed | `make scorecard` | find3/verdict3/cost4/lanes5/evidence4 | not_·3 not_·2 wron·1 | 0.815 |
| `green-base` | re-derived | `uv run pytest scripts/tests -q --timeout=60` | find1/verdict1/cost2/lanes1 | not_·1 not_·1 bloc·1 wron·1 | 0.789 |
| `instrument-review` | re-derived | `git log --all --oneline -1 -- <path>` |  | — (no §10) | 0.0 |
| `lane-identity` | re-derived | `git log --all | grep e49e7776f` | find1 | — (no §10) | 0.111 |
| `lean-repo` | re-derived | `make worktrees` | lanes1 | — (no §10) | 0.0 |
| `recovery-2` | re-derived | `git cherry 1084f1eaa <br> | cut -c1-2 | sort | uniq ` | find1/verdict2/cost1/lanes1 | not_·1 not_·3 wron·1 | 0.462 |
| `scorecard` | re-derived | `grep -n 'def ' scripts/report.py` | verdict1/lanes1 | — (no §10) | 0.438 |
| `session-miner` | re-derived | `python3 - <<PY` | find1/verdict1/cost1/lanes2 | not_·1 not_·3 bloc·1 wron·1 | 0.667 |
| `suite-stratum` | re-derived | `gh api .../artifacts` | find1/verdict3 | — (no §10) | 0.25 |
| `tables-port` | re-derived | `git log --oneline -1 origin/main` | find2/verdict1/cost2/lanes5 | not_·1 not_·1 wron·1 | 0.645 |
| `tables-split` | re-derived | `wc -l backend/app/plugins/blocks.py` | find1/verdict2/cost1/lanes3 | not_·1 not_·5 | 0.35 |

## Corrections to the numbers I was handed

| claim | verdict |
|---|---|
| verb mentions `lanes 30 · cost 18 · verdict 18 · explain 16 · find 15` | **confirmed exactly** — whole-file counts of ``make X``; `evidence 4` was not in the claim and is added |
| skip classes `not_known 10 · not_needed 20 · blocked 3 · wrong_shape 7` | **`blocked` 3 → 2.** The third is prose: `ci-coverage.md` §2 says *"the escape-sequence guard is what blocked it"*. The other three match exactly, and the honest total is **39 rows**, not 40. |
| a lane that ignored the kit leaves no row | **confirmed, and it is the largest number here**: 7 of 15 work logs have no §10, and 295 of 310 lane branches left no work log |

## What this cannot see

- **Subagent internals.** A manager's notice is one row; a subagent's turns are invisible.
- **Session-level token/output share, compactions, tool error rate.** No telemetry plugin is
  installed, so `make session-report` prints `NOT MEASURED` for those and says why. This study
  answers the *lane* question only.
- **A mention is not a use.** `verbs` counts the string ``make cost`` in a log — a lane naming a verb
  to explain skipping it raises the count. The skip classes are the honest signal.
- **Lanes with no work log.** 295 of 310 branches: the population the instrument
  exists for and the one it cannot measure, counted rather than dropped.
- **The private tree is per checkout.** This study read 15 logs; a worktree created before the
  last five lanes landed has a 10-file snapshot and reports 10. The page prints the directory and
  the pin it read, so two runs are compared instead of argued about.

## Method (so a reader can disagree with the rule, not the number)

- **§10 only**: the enum is counted inside `## 10`, never in the whole file (rule 1 of `utilization.py`).
- **first move**: the first command in §1–§2 that seeks a repo fact, else the first anywhere.
  `git coworktree add`, `cat briefs/…`, `ls`, `pwd`, `git commit` are *where the lane stood*, not
  moves; a path with no argument (`harness/verdict`, `scripts/tests/*.py`) is a mention, not a run.
- **routed**: `make find|explain|cost|verdict|lanes|evidence|who|concepts|reds|report|scorecard|
  capacity-report|mem-map|friction|sabotage|page-end|mttc|cover|judge|tests|engine-ab|flake-test|
  verify-*|check-sizes`, `harness/bin/harness.py`, `scripts/{report,explain,concepts,lanes,check_sizes}.py`.
  Anything else that runs is `re-derived`.
- **silent**: no §10 section. **silent_lanes_of_known**: lane branches minus work logs, deduped by name.
- **This lane is excluded from its own study.** `session-adapters.md` is written by the lane that built
  the instrument; adding it moves `routed` 3 → 4, skip rows 39 → 45, silent still 7 of 16. A lane
  grading the kit it is currently using is not an independent observation, so the sample stays 15 and
  the exclusion is stated rather than silent.
- The three sentences are generated by `utilization.three_sentences`, so the page and this file cannot
  disagree; a change to one is a change to both.
