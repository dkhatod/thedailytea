# SCORE — the lanes that already ran under the arm, scored with the control's rule

Lane `trial-score` · worktree `/tmp/wt-tscore` · branch `lane/trial-score`, cut off **`origin/land/ready`
@ `71781af91`** (`git rev-parse origin/land/ready` → `71781af91ab7b71eed437c6b329fd4927767b999`).
**Study lane: read-only over records.** `command -v rg` → `/Users/dkat/.pi/agent/bin/rg` (15.2.0).
Companions: `CONTROL.md` (4/16 and the two baselines), `DESIGN.md` (power, stopping rule, confounders).

## 1. The rule — copied from `CONTROL.md`/`DESIGN.md` §1, not re-invented

- **Rung order.** `LOG` (first non-setup `cmd` in the `## LOG` jsonl block) → else `prose` (the first
  command in §1–§2 / the opening section) → else `absent`. Excluded lanes are **counted, never 0**.
- **Setup** (`harness/session/utilization.py:51-55`): `git coworktree|worktree|checkout|switch|add|status|
  branch|commit|push|merge`, `cat *briefs/`, `cat *HEAD.md`, `ls`, `pwd`, **`make lanes CLAIM`**, `echo`, `mkdir`.
- **Narrow = PRIMARY**, the verbs the arm emits. Read off `scripts/claim_kit.py:333-371` (`VERBS`),
  then observed, twice, with `--dry-run` (writes no ledger row; `ls evidence/trial/` unchanged):
  `harness/*` → **`make explain` + `make fact`**; `docs/*` or any `.md` → **`make fact` + `make find`**;
  `backend|frontend|plugins/` → `make verdict` + `make cost`. Narrow set = **{find, fact, explain}**
  (primary), widened by {verdict, cost} for product claims — no lane here claimed product paths.
- **Broad = SECONDARY**, as pre-registered: `utilization.ROUTED` (`utilization.py:42-49`), which adds
  `lanes|evidence|who|concepts|reds|report|scorecard|verify-*|check-sizes|tests|…`, `harness/bin/harness.py`,
  `scripts/{report,explain,concepts,lanes,check_sizes}.py`. `make lanes` is **setup**, never routed.

## 2. The arm was on every lane's base — confounder 1 did not fire

```
for b in rev-gates rev-code rev-process rev-data-2 rev-law-2 law-gate reds-close cap-children \
         selftest-truth2 tree-reds; do git merge-base --is-ancestor 8cb82c817 $ref && echo YES; done
# 11 of 11 lane branches: arm_ancestor=YES
git merge-base --is-ancestor 8cb82c817 origin/{land/ready,land/final2,land/batch2,land/reviews,land/protect,land/unified}
# 6 of 6 heads: YES
```
**No lane scores `not printed (older base)`.** The remaining split is printed vs unknown, and the record
decides it — see §3.

## 3. Did the arm print? — `unknown` for 9 of 9 readable, `printed` derivable for 4

```
grep -c '## LOG' evidence/worklogs/lanes/*.md   # 10 files x 0  -> no lane in this window writes a LOG block
grep -l '## 10\.' evidence/worklogs/lanes/*.md | wc -l          # 0  -> no §10 either
grep -n 'next  make' evidence/worklogs/lanes/*.md               # 0 hits -> no lane quotes the verb block
```
The log corpus **changed shape** with the arm: the control's 16 lanes included 3 with jsonl `LOG` blocks;
the 10 post-arm logs carry **none**. So the pre-registered **strict rung is empty for the treatment**:
**N_strict = 0 of 14** (control's strict rung was 0 of 3 readable — same wall, worse denominator).

What *can* be established: a claim whose paths the log names, and whose class the table maps, **was shown
the verbs** — mechanically, not by testimony. Four lanes name their claim paths:

| lane | claim in the log | class | arm would print | block quoted? |
|---|---|---|---|---|
| `rev-gates` | `evidence/reviews/GATES.md` | doc | `fact` + `find` | no |
| `rev-code` | `evidence/reviews/rev-code.md` + `reviews.jsonl` | doc | `fact` + `find` | no |
| `land-protect2` | 5 code paths (`harness/core/life_sources.py` …) | harness | `explain` + `fact` | no |
| `law-gate` | "6 paths, two calls" (paths unnamed) | unknown | unknown | no |

Everything else: **`unknown (no LOG block)`** — the claim made and the lines printed are unrecoverable
from the record. `land-protect2` is the one lane in the window where "shown and ignored" is *documented*:
`harness` class ⇒ `explain`+`fact` printed, and the first move was `git merge-base --is-ancestor …`.

## 4. Table A — control, 4 of 16 (from `CONTROL.md`, `control.jsonl`)

| # | lane | first repo-fact command | routed (broad / narrow) |
|---|---|---|---|
| 1 | `capacity` | `make verify-static` | yes / no |
| 2 | `ci-coverage` | `gh run list --workflow=nightly.yml` | no / no |
| 3 | `devx-synthesis` | `git ls-tree -r` | no / no |
| 4 | `doc-etude` | `make lanes` (the claim vehicle) | yes / no |
| 5 | `friction-fixes` | `make scorecard` | yes / no |
| 6 | `green-base` | `uv run pytest scripts/tests -q` | no / no |
| 7 | `instrument-review` | `git log --all --oneline -1 -- <path>` | no / no |
| 8 | `lane-identity` | `git log --all \| grep e49e7776f` | no / no |
| 9 | `lean-repo` | `make worktrees` | no / no |
| 10 | `recovery-2` | `git cherry 1084f1eaa <br>` | no / no |
| 11 | `scorecard` | `grep -n 'def ' scripts/report.py` | no / no |
| 12 | `session-miner` | `python3 - <<PY` | no / no |
| 13 | `suite-stratum` | `gh api .../artifacts` | no / no |
| 14 | `tables-port` | `git log -1 origin/main` | no / no |
| 15 | `tables-split` | `wc -l backend/app/plugins/blocks.py` | no / no |
| 16 | `worktree-truth` | `make find TERM=shared_checkout` | yes / **yes** |

**Control: broad 4/16 = 25.0 %, narrow 1/16 = 6.3 %** (`python3 /tmp/gen_ctl.py` in `CONTROL.md`; the
16 rows are `control.jsonl`).

## 5. Table B — treatment, the 14 named lanes, same rule

`first move` = the first command the log's opening section records, setup excluded. Rung is `prose` for
every row (`LOG` absent in all). Lane logs: `evidence/worklogs/lanes/<lane>.md` (`land/ready`), except
`rev-data-2`/`rev-law-2` (`git show lane/<lane>:evidence/worklogs/lanes/<lane>.md`) and `cap-children`
(`harness-local/agent-workflow/evidence/worklogs/lanes/`).

| # | lane | log? | LOG block | arm | first repo-fact command (source) | narrow | broad | in N? |
|---|---|---|---|---|---|---|---|---|
| 1 | `rev-gates` | yes | no | printed (doc claim) · block unquoted | run six gates under `perl -e 'alarm 300; exec @ARGV'` (rev-gates.md:17-19) | no | no | **yes** |
| 2 | `rev-code` | yes | no | printed (doc claim) · unquoted | `git cat-file -e 771f3ffac:{…}` (rev-code.md:14) | no | no | **yes** |
| 3 | `rev-process` | **no** | — | unknown | — (branch 0 commits ahead of `land/ready`) | — | — | no, counted |
| 4 | `rev-data-2` | yes (branch) | no | unknown | `make life` twice, 1 min apart (rev-data-2.md:16) | no | no | **yes** |
| 5 | `rev-law-2` | yes (branch) | no | unknown | `git log --oneline -1` → `python3 scripts/reviews.py --check` (rev-law-2.md:10-14) | no | no | **yes** |
| 6 | `law-gate` | yes | no | printed? paths unnamed · unquoted | none recorded; opening narrates `rev-law-2`'s counts (law-gate.md:9) | — | — | no, counted |
| 7 | `merge-heads` | yes | no | unknown | `git merge-tree --write-tree --name-only 7735a8e5b 972ed590a` (merge-heads.md:15) | no | no | **yes** |
| 8 | `land-law` | yes | no | unknown | `git merge-tree --write-tree --name-only fcae54886 8dba4c0ae` (land-law.md:19) | no | no | **yes** |
| 9 | `reds-close` | **no** | — | unknown | — (4 commits ahead, no work log) | — | — | no, counted |
| 10 | `land-protect2` | yes | no | **printed** (harness claim, `explain`+`fact`) · unquoted | `git merge-base --is-ancestor 5ea63e14d HEAD` (land-protect2.md:9) | no | no | **yes** |
| 11 | `docstring-union` | yes | no | unknown | none recorded; opening is the conflict table (docstring-union.md:10-17) | — | — | no, counted |
| 12 | `cap-children` | yes (old dir) | no | unknown | none recorded; opening lists reads only (cap-children.md:3-9) | — | — | no, counted |
| 13 | `selftest-truth2` | **no** | — | unknown | — (0 commits ahead; its hunk landed as #11) | — | — | no, counted |
| 14 | `tree-reds` | **no** | — | unknown | — (0 commits ahead) | — | — | no, counted |

**Treatment: narrow 0 of 7 · broad 0 of 7. Excluded and counted: 7** (`rev-process`, `law-gate`,
`reds-close`, `docstring-union`, `cap-children`, `selftest-truth2`, `tree-reds`).
The brief also named four early deaths — `rev-data`, `rev-law`, `selftest-truth`, `quick-gate`:
`git for-each-ref` finds **no branch** for the first three (deleted, no log anywhere → `absent`, counted);
`quick-gate` survives only as a work log in the old dir with **no LOG block and no branch** (`absent`).

## 6. `k of N`, the position, and what would falsify it

- **TTC: `NOT MEASURED`, and not 0.** `grep -c '"t"' evidence/worklogs/lanes/*.md` → 0 of 10 logs carry a
  single timestamped row, because none has a LOG block. `DESIGN.md` §1's rule (no clock ⇒ not measured)
  fires on the whole treatment window: the −25 % half of the claim is **unmeasurable in this window**.
- **Blind correctness: no fall observed, weakly.** `evidence/reviews.jsonl` in the window: 20 rows,
  13 `trustworthy with the stated gap` / 1 `trustworthy` / 6 `not yet worth reading` (15 of them dated
  `2026-12-15`). That is a *verdict mix*, not the blind-correctness measure `DESIGN.md` requires — so
  report it beside, not as, the third condition.
- **Position.** Control **4 of 16** broad (1 of 16 narrow) vs treatment **0 of 7** narrow and **0 of 7**
  broad. Pre-registered bar: **≥ 8/16**, **TTC −25 %**, no fall in blind correctness; falsifier
  **< 6/16 after 12 lanes**.
- **Verdict: `INSUFFICIENT (N=7)`.** 7 readable lanes cannot touch a 12-lane stopping rule, and `DESIGN.md`
  §2 already showed N=12 has ~30 % power against the effect it pre-registers. **Number needed: 12 readable
  lanes** to fire or spare the falsifier (5 more at the window's readable rate of 7/14 = 50 % ⇒ ~10 more
  lanes started); **≥ 30 readable lanes** for a result that is an answer rather than an instrument.
- **Not falsified, not confirmed — and the reason is the record, not the arm.** 0 of 14 lanes write the
  `LOG` block the pre-registration assumes; 0 of 14 quote the verb line the arm printed; 1 of 14
  (`land-protect2`) documents being shown `explain`+`fact` and moving on.

**What would falsify it now** (in priority order, each cheap):
1. **Shown and ignored, at scale** — 12 readable lanes, ≥ 6 of them with the printed block *quoted in the
   log*, and < 6 routed. That falsifies "printing verbs raises routed-first-move" without needing N=30,
   because it measures the mechanism's precondition directly. Today: 1 such lane, so the test cannot run.
2. **The trend holds** — 5 more readable lanes at 0/5 more narrow-routed ⇒ 0/12 < 6/16 ⇒ falsified on the
   pre-registered rule.
3. **Any lane that quotes the block and then routes within one command** would *not* falsify the claim; it
   would be the first positive instance, and it would also prove the block is legible — the datum the
   corpus currently lacks entirely.
4. **A doc-class lane reaching `make find` on its own** would show the arm's silent class is a briefing
   defect, not a null effect (`claim_kit.py:352-369` prints nothing for `README`).

## 7. Two defects the scoring hit, both in the arm, neither mine

1. **`UNLANDED` is dead code.** `scripts/claim_kit.py:370` declares `fact` unlanded; `next_lines` (394-414)
   never consults it, and `grep -n UNLANDED` finds only the definition — so `make fact` prints while the
   table calls it unlanded. `CONTROL.md` caught the failing test
   (`test_the_unlanded_list_only_holds_targets_this_tree_lacks`); the cause is that the dict is unused.
2. **The arm prints for a path that does not exist.** `python3 scripts/claim_kit.py --dry-run
   evidence/trial/SCORE.md` (absent at the time) → `fact` + `find`. Class comes from the extension, so a
   lane can be pointed at a verb whose subject is missing — confounder 4 of `DESIGN.md`, re-confirmed.

## 8. What this file cannot see

- Lanes that keep no work log at all: **5 of 14** here, **294 of 310** ever (`UTILIZATION.md:33`). The
  excluded 7 are named, not dropped, and they are the largest honest uncertainty in `k`.
- `prose` is a judgement rung: the first command in an opening section is what the lane *chose to write
  down*. `CONTROL.md` §"strict rule" already showed the two rungs disagree (0/3 vs 4/16), so this table is
  comparable to the control's prose row — not to its LOG row.
- Logs are append-only and the corpus drifts (`doc-etude` 6 → 34 rows). Scores are as of `71781af91`;
  a later reader who re-derives may get a different first move with no error anywhere.
