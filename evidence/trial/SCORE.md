# SCORE — the lanes that already ran under the arm, scored with the control's rule

`lane/trial-score` · `/tmp/wt-tscore` · off **`origin/land/ready` @ `71781af91`** (`git rev-parse` →
`71781af91ab7b71eed437c6b329fd4927767b999`). **Study lane: read-only.** `command -v rg` →
`/Users/dkat/.pi/agent/bin/rg`. Companions: `CONTROL.md`, `DESIGN.md` (rule, power, confounders).

## 1. The rule, copied not re-invented

- **Rungs**: `LOG` (first non-setup `cmd` in `## LOG`) → `prose` (first command in the opening) → `absent`;
  excluded lanes **counted, never 0**.
- **Setup** (`utilization.py:51-55`): `git coworktree|worktree|checkout|switch|add|status|branch|commit|push|
  merge`, `cat *briefs/`, `cat *HEAD.md`, `ls`, `pwd`, **`make lanes CLAIM`**.
- **Narrow = PRIMARY** = the verbs the arm emits, from `scripts/claim_kit.py:333-371` (`VERBS`), observed with
  `--dry-run` (writes no row): `harness/*` → `explain`+`fact`; `docs/*` or any `.md` → `fact`+`find`;
  `backend|frontend|plugins/` → `verdict`+`cost`. Set **{find,fact,explain}**.
- **Broad = SECONDARY**, `ROUTED` (`:42-49`): adds `lanes|evidence|cost|verdict|reds|report|scorecard|
  verify-*|check-sizes|tests|…`, `harness/bin/harness.py`, `scripts/*.py`. **`make lanes` is setup.**

## 2. Arm live on every base — "older base" did not fire

`git merge-base --is-ancestor 8cb82c817 <ref>` → **YES for 11 of 11 lane branches and 6 of 6 heads** (all
`land/*`). No lane scores `not printed (older base)`; the split is printed vs unknown, record decides.

## 3. Did the arm print? `unknown` for 9 of 9 readable, derivable for 3

`grep -c '## LOG' evidence/worklogs/lanes/*.md` → **0 in all 10 files**; `grep -n 'next  make' …` → **0 hits**.
The corpus **changed shape** with the arm: 3 of the control's 16 lanes had jsonl `LOG` blocks, the 10 post-arm
logs have none — the **strict rung is empty for the treatment: N = 0 of 14** (control's: 0 of 3 readable).

**Printed, derivably, none quoted**: `rev-gates` + `rev-code` (doc claims) → `fact`+`find`; `land-protect2`
(5 code paths, harness) → `explain`+`fact`; `law-gate` ("6 paths, unnamed") → unknown class. All others:
**`unknown (no LOG block)`**. `land-protect2` is the one documented "shown and ignored".

## 4. Table A — control, 4 of 16 (`control.jsonl`)

| # | lane | first repo-fact command | broad / narrow |
|---|---|---|---|
| 1 | capacity | `make verify-static` | **Y** / – |
| 2 | ci-coverage | `gh run list --workflow=nightly.yml` | – / – |
| 3 | devx-synthesis | `git ls-tree -r` | – / – |
| 4 | doc-etude | `make lanes` (the claim vehicle) | **Y** / – |
| 5 | friction-fixes | `make scorecard` | **Y** / – |
| 6 | green-base | `uv run pytest scripts/tests -q` | – / – |
| 7 | instrument-review | `git log --all --oneline -1 -- <path>` | – / – |
| 8 | lane-identity | `git log --all \| grep e49e7776f` | – / – |
| 9 | lean-repo | `make worktrees` | – / – |
| 10 | recovery-2 | `git cherry 1084f1eaa <br>` | – / – |
| 11 | scorecard | `grep -n 'def ' scripts/report.py` | – / – |
| 12 | session-miner | `python3 - <<PY` | – / – |
| 13 | suite-stratum | `gh api .../artifacts` | – / – |
| 14 | tables-port | `git log -1 origin/main` | – / – |
| 15 | tables-split | `wc -l backend/app/plugins/blocks.py` | – / – |
| 16 | worktree-truth | `make find TERM=shared_checkout` | **Y** / **Y** |

**Control: broad 4/16 = 25.0 %, narrow 1/16 = 6.3 %** (`control.jsonl`, none re-derived here).

## 5. Table B — treatment, the 14 named lanes

`first move` = first command in the log's opening, setup excluded; rung `prose` everywhere. Logs at
`evidence/worklogs/lanes/<lane>.md`, except `rev-data-2`/`rev-law-2` (`git show lane/<lane>:…`) and
`cap-children` (old `harness-local/…`). `nar`/`brd` = narrow/broad routed.

| # | lane (`†` = excluded, counted) | log | LOG | arm | first repo-fact command (line) | nar | brd |
|---|---|---|---|---|---|---|---|
| 1 | **`rev-gates`** | yes | no | printed (doc) | six gates under `perl -e 'alarm 300; exec @ARGV'` (:17) | no | no |
| 2 | **`rev-code`** | yes | no | printed (doc) | `git cat-file -e 771f3ffac:{…}` (:14) | no | no |
| 3 | `rev-process` † | **no** | — | unknown | — (0 commits ahead of `land/ready`) | — | — |
| 4 | **`rev-data-2`** | branch | no | unknown | `make life` twice, one minute apart (:16) | no | no |
| 5 | **`rev-law-2`** | branch | no | unknown | `git log --oneline -1` → `scripts/reviews.py --check` (:10) | no | no |
| 6 | `law-gate` † | yes | no | unknown | none; opening narrates `rev-law-2`'s counts (:9) | — | — |
| 7 | **`merge-heads`** | yes | no | unknown | `git merge-tree --write-tree --name-only 7735a8e5b 972ed590a` (:15) | no | no |
| 8 | **`land-law`** | yes | no | unknown | `git merge-tree --write-tree --name-only fcae54886 8dba4c0ae` (:19) | no | no |
| 9 | `reds-close` † | **no** | — | unknown | — (4 commits ahead, no log) | — | — |
| 10 | **`land-protect2`** | yes | no | **printed** (harness) | `git merge-base --is-ancestor 5ea63e14d HEAD` (:9) | no | no |
| 11 | `docstring-union` † | yes | no | unknown | none; opening is the conflict table (:10) | — | — |
| 12 | `cap-children` † | old dir | no | unknown | none; opening lists reads only (:3) | — | — |
| 13 | `selftest-truth2` † | **no** | — | unknown | — (0 commits ahead; hunk landed as #11) | — | — |
| 14 | `tree-reds` † | **no** | — | unknown | — (0 commits ahead) | — | — |

**Treatment: narrow 0 of 7 · broad 0 of 7.** Excluded, counted: **7** — `rev-process`, `law-gate`,
`reds-close`, `docstring-union`, `cap-children`, `selftest-truth2`, `tree-reds`. The brief's four early
deaths: `git for-each-ref` finds no branch and no log for `rev-data`, `rev-law`, `selftest-truth`;
`quick-gate` is a work log in the old dir, no LOG, no branch — all four `absent`, counted.

## 6. `k of N`, the position, what would falsify it

- **TTC `NOT MEASURED`, never 0**: `grep -c '"t"' evidence/worklogs/lanes/*.md` → 0 of 10. The −25 % half is
  unmeasurable in this window.
- **Blind correctness, weakly**: `reviews.jsonl` in the window = 20 rows: 13 `trustworthy with the stated
  gap` / 1 `trustworthy` / 6 `not yet worth reading` — a verdict mix, **beside** the condition, not it.
- **Position**: control **4 of 16** broad (1 of 16 narrow) vs treatment **0 of 7** narrow, **0 of 7** broad.
  Bar: ≥ 8/16, TTC −25 %, no fall in blind correctness. Falsifier: **< 6/16 after 12 lanes**.
- **`INSUFFICIENT (N=7)`.** 7 readable lanes cannot touch a 12-lane stopping rule, and `DESIGN.md` §2 showed
  N=12 has ~30 % power against the pre-registered effect. **Needed: 12 readable lanes** (5 more at this
  window's 7/14 readable rate ⇒ ~10 more lanes started); **≥ 30 readable** for an answer, not an instrument.
- **Not falsified, not confirmed — the limit is the record, not the arm**: 0 of 14 write the `LOG` block the
  pre-registration assumes, 0 of 14 quote the verb line, 1 of 14 documents being shown it and moving on.

**What would falsify it now**, cheapest first: (1) **shown and ignored at scale** — 12 readable lanes, ≥ 6
quoting the printed block, < 6 routed: kills "printing verbs raises routed-first-move" without N=30; today 1
such lane, so it cannot run. (2) 5 more readable lanes at 0 routed ⇒ 0/12 < 6/16 ⇒ falsified. (3) *Not* a
falsifier: a lane that quotes the block then routes — the first positive instance, and the first proof the
block is legible.

## 7. Two arm defects the scoring hit

1. **`UNLANDED` is dead code**: `claim_kit.py:370` declares `fact` unlanded, `next_lines` (:394-414) never reads
   it (`grep -n UNLANDED` → the definition only) — the cause of the test `CONTROL.md` reported failing.
2. **A verb can point at an absent path**: `--dry-run evidence/trial/SCORE.md` (then absent) → `fact`+`find`.

**What this cannot see.** `prose` is a judgement rung — the command a lane *chose to write down*; `CONTROL.md`
showed the rungs disagree (0/3 strict vs 4/16 prose), so Table B matches the control's **prose** row, not its
LOG row. Logs are append-only: a re-derivation may differ.
