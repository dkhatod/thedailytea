# CONTROL — the pre-arm arm, re-measured rather than inherited

Lane `trial` · `/tmp/wt-trial` · branch `lane/trial` · base **`origin/land/batch2` @ `771f3ffac`**
(`git rev-parse HEAD` → `771f3ffac3309fbf29973224d17764938fb1abbb`). Read-only.
Search binary where searches ran: `command -v rg` → `/Users/dkat/.pi/agent/bin/rg` (15.2.0).

**Arm on this base: CONFIRMED LIVE** — `8cb82c817 feat(lanes): the claim names up to three verbs` is
an ancestor of HEAD, `scripts/claim_kit.py` is in the tree, and the behaviour was observed:

```
make lanes LANE=trial CLAIM="scripts/lanes.py evidence/trial/CONTROL.md"   # prints `next  make explain|fact|find` per path (<=3)
make lanes LANE=trial2 CLAIM="README.md"                                   # prints NO `next` line  -> silent on a doc-only claim
```
Run under `TDT_LANES_DIR=/tmp/trial-ledger`, shared ledger untouched.

## The control: 4 of 16, and why that denominator is the one to attack

The pre-registered baseline is **not** something I had to invent — it is already frozen in the record:

- `docs/harness/BETA.md:14` — `utilization study | 16 lanes | **4 of 16** first moves routed; 7 of 16 never considered the kit`
- `evidence/session/UTILIZATION.md:32` — `| first move routed / re-derived / unknown | 4 / 12 / 0 |`
- `evidence/session/aggregate.json` → `study.first_move` = `{"routed": 4, "re-derived": 12, "unknown": 0}`

Reproduced, not trusted:

```
python3 -c "import json;print(json.load(open('evidence/session/aggregate.json'))['study']['first_move'])"
# {'re-derived': 12, 'routed': 4, 'unknown': 0}
```

**Control arm = 4 routed of N=16 pre-arm lanes.** Lanes named (pinned per-lane table,
`evidence/session/UTILIZATION.md:46-61`, extracted mechanically into `control.jsonl`):

| # | lane | pinned first move | first repo-fact command |
|---|---|---|---|
| 1 | `capacity` | **routed** | `make verify-static` |
| 2 | `ci-coverage` | re-derived | `gh run list --workflow=nightly.yml --event=push` |
| 3 | `devx-synthesis` | re-derived | `git ls-tree -r` |
| 4 | `doc-etude` | **routed** | `make lanes` |
| 5 | `friction-fixes` | **routed** | `make scorecard` |
| 6 | `green-base` | re-derived | `uv run pytest scripts/tests -q --timeout=60` |
| 7 | `instrument-review` | re-derived | `git log --all --oneline -1 -- <path>` |
| 8 | `lane-identity` | re-derived | `git log --all \| grep e49e7776f` |
| 9 | `lean-repo` | re-derived | `make worktrees` |
| 10 | `recovery-2` | re-derived | `git cherry 1084f1eaa <br> \| cut -c1-2 \| sort \| uniq` |
| 11 | `scorecard` | re-derived | `grep -n 'def ' scripts/report.py` |
| 12 | `session-miner` | re-derived | `python3 - <<PY` |
| 13 | `suite-stratum` | re-derived | `gh api .../artifacts` |
| 14 | `tables-port` | re-derived | `git log -1 origin/main` |
| 15 | `tables-split` | re-derived | `wc -l backend/app/plugins/blocks.py` |
| 16 | `worktree-truth` | **routed** | `make find TERM=shared_checkout` |

**The rule, stated** (`harness/session/utilization.py`, on this base): setup is not a move
(`git coworktree add`, `cat briefs/…`, `ls`, `pwd`, `git commit` = *where the lane stood*); the first
move is the first command seeking a repo fact; **routed** is a kit verb answering it.
`session-adapters` is excluded by `utilization.EXCLUDED` — it built the instrument, so including it
grades its own homework (routed 3 → 4).

## The finding that governs the whole experiment: 4/16 is measured on verbs the arm cannot print

The arm prints, per path class, at most three verbs — observed above: **`find`, `fact`, `explain`**.
The control's `routed` set is far wider: `make find|explain|cost|verdict|lanes|evidence|who|concepts|
reds|report|scorecard|…|verify-*|check-sizes`. Intersecting the 16 pinned first moves with *what the
arm can actually emit*:

```
python3 /tmp/gen_ctl.py
# broad routed     = 4 of 16
# narrow (arm verbs) routed = 1 of 16 -> ['worktree-truth']
```

- three of the four "routed" lanes were routed by a verb the intervention **does not print**
  (`capacity` → `make verify-static`, `doc-etude` → `make lanes`, `friction-fixes` → `make scorecard`);
- one of those, `doc-etude`, is routed *by the claim kit itself* — the vehicle of the intervention,
  which 4 of 4 lanes run anyway. Counting it as "used a routed answer" credits the arm for the
  act of asking, not the answer.

So there are two honest baselines and the trial must pick one **before** the 12 lanes:
**4 of 16 (broad, as pre-registered)** or **1 of 16 (narrow, the verbs the arm emits)**.
The pre-registered target "≥ 8 of 16" is a *broad* target. If the arm can only emit `find`/`fact`/
`explain`, reaching 8/16 broad requires lanes to start moving to `find`/`fact`/`explain` — and the
8 must come from inside a 3-verb set that today accounts for 1/16. **A broad-defined win is
therefore reachable only by a narrow-defined miracle**; DESIGN.md fixes the primary to the narrow
set and keeps broad as a secondary so the number cannot be won by relabelling.

## The brief's strict rule, applied: 0 of 3, and 13 excluded **and counted**

The brief says the first action is read "from its `LOG` block", and that a lane with no `LOG` block
is excluded and counted. Applied literally to the 16:

```
python3 /tmp/gen_ctl.py
# has LOG block today = 3 of 16 -> ['ci-coverage', 'devx-synthesis', 'doc-etude']
```

| lane | LOG jsonl rows | first non-setup command in the LOG | routed? |
|---|---|---|---|
| `ci-coverage` | 54 | `read briefs/ci-coverage.md (limit 200)` | no |
| `devx-synthesis` | 24 | `git log --oneline -5; git status --short; git branch --show-current` | no |
| `doc-etude` | 34 | `awk 'NR<=60' HEAD.md` | no |

**0 routed of 3 readable; 13 of 16 excluded, named above, not dropped** (`UTILIZATION.md:37`: 13
shares are `null` + `missing`, *never 0*). The strict rule **cannot measure the baseline at all** —
N=3, and 0/3 contradicts the published 4/16 — so DESIGN.md reads the first move from §1–§2 prose with
the study's rule and keeps the LOG-block arm as the strict check.

## Two drift facts that would silently re-denominator any re-run

1. **The corpus is live and tripled since the pin.** Same instrument, same directory, today:
   ```
   python3 -c "import sys;sys.path.insert(0,'.');from harness.session.utilization import study;\
   r=study('harness-local/agent-workflow/evidence/worklogs/lanes');print(r['totals']['worklogs'],r['totals']['first_move'])"
   # 55 {'routed': 10, 're-derived': 45, 'unknown': 0}
   ```
   Pinned **4/16 = 25.0 %**; live **10/55 = 18.2 %**. The routed share *falls* as lanes accumulate,
   so the control is the **pinned 16-lane cut** and the live recount is drift, not a control.
2. **`doc-etude`'s LOG grew 6 → 34 rows** since the cut, moving its first non-setup command from
   `make lanes` to `awk 'NR<=60' HEAD.md` — logs are append-only, so re-deriving "first move" later
   gives a *different* answer with no error anywhere.

## A live defect in the arm, caught by the arm's own test

```
uv run pytest scripts/tests/test_lanes_claim_verbs.py -q
# 1 failed, 17 passed — test_the_unlanded_list_only_holds_targets_this_tree_lacks
#   AssertionError: declared unlanded but the Makefile has it: ['fact'] — drop the row
```
`scripts/claim_kit.py:371` declares `fact` unlanded; `Makefile:695` defines `fact:`. **Pre-existing,
not mine**: with my work stashed the result is identical, and my diff touches neither file
(`git diff --name-only` = 4 files). It matters to the experiment: the doc-class row is
designed to print `make find` alone (`claim_kit.py:367-369`), but on this base it prints
**`fact` + `find`**, observed on `evidence/trial/CONTROL.md`. So the treatment emits one verb more
than its design says, for exactly the class this lane's own claim falls in.

## What this control cannot see

- 294 of 310 lane branches left no work log (`UTILIZATION.md:33`) — the population the instrument
  exists for is the one it cannot measure. A mention is not a use: `verbs` counts ``make X`` strings.
- `evidence/session/gen_utilization.py` (`UTILIZATION.md:5`'s regenerate command) is **absent on
  this base**; the rule lives in `harness/session/utilization.py`.
