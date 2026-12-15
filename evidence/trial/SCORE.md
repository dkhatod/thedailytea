# SCORE — the lanes that already ran under the arm, scored with the control's rule

`lane/trial-score` · `/tmp/wt-tscore` · off **`origin/land/ready` @ `71781af91`** (`git rev-parse` →
`71781af91ab7b71eed437c6b329fd4927767b999`). **Study lane: read-only.** `command -v rg` → `~/.pi/agent/bin/rg`.
Companions: `CONTROL.md`, `DESIGN.md`.

## 1. The rule, copied not re-invented

- **Rungs**: `LOG` (first non-setup `cmd` in `## LOG`) → `prose` (first command in the opening) → `absent`;
  excluded lanes **counted, never 0**.
- **Setup** (`utilization.py:51-55`): `git coworktree|worktree|checkout|switch|add|status|branch|commit|push|
  merge`, `cat *briefs/`, `cat *HEAD.md`, `ls`, `pwd`, **`make lanes CLAIM`**.
- **Narrow = PRIMARY** = the arm's verbs, from `scripts/claim_kit.py:333-371` (`VERBS`), observed with
  `--dry-run` (writes no row): `harness/*` → `explain`+`fact`; any `.md` → `fact`+`find`; product →
  `verdict`+`cost`. Set **{find,fact,explain}**.
- **Broad = SECONDARY**, `ROUTED` (`:42-49`): adds `lanes|evidence|cost|verdict|reds|report|scorecard|
  verify-*|check-sizes|tests|…`, `harness/bin/harness.py`, `scripts/*.py`. **`make lanes` is setup.**

## 2. Arm live on every base — "older base" did not fire

`git merge-base --is-ancestor 8cb82c817 <ref>` → **YES for 12 of 12 lane branches and 6 of 6 heads**. No lane
scores `not printed (older base)`; the split is printed vs unknown, and the record decides.

## 3. Did the arm print? `unknown` for 11 of 11 readable, derivable for 2

`grep -c '## LOG' evidence/worklogs/lanes/*.md` → **0 in all 10 files**; `grep -n 'next  make' …` → **0 hits**.
The corpus **changed shape** with the arm: 3 of the control's 16 lanes had jsonl `LOG` blocks, the 10 logs in
the new directory have none — but that directory is not a post-arm marker: `harness-audit` (14:51) and
`instrument-review` (13:31) sit in it and `merge-base` says **NO** for both, because 8cb82c817 landed 16:27 — the **strict rung is empty for the treatment: N = 0 of 15** (control's: 0 of 3 readable).

**Printed, derivably, none quoted** — only where the log names its claim *and* its paths: `rev-code`
(`rev-code.md` + `reviews.jsonl`, doc) → `fact`+`find`; `land-protect2` (5 code paths, harness) → `explain`+
`fact`. `law-gate` names a count, not paths; `rev-gates` names neither. All 11 others **`unknown (no LOG
block)`**. `land-protect2` is the one documented "shown and ignored".

## 4. Table A — control, 4 of 16 (`control.jsonl`)

| lane | first repo-fact command | broad / narrow |
|---|---|---|
| capacity | `make verify-static` | **Y** / – |
| ci-coverage | `gh run list --workflow=nightly.yml` | – / – |
| devx-synthesis | `git ls-tree -r` | – / – |
| doc-etude | `make lanes` (the claim vehicle) | **Y** / – |
| friction-fixes | `make scorecard` | **Y** / – |
| green-base | `uv run pytest scripts/tests -q` | – / – |
| instrument-review | `git log --all --oneline -1 -- <path>` | – / – |
| lane-identity | `git log --all \| grep e49e7776f` | – / – |
| lean-repo | `make worktrees` | – / – |
| recovery-2 | `git cherry 1084f1eaa <br>` | – / – |
| scorecard | `grep -n 'def ' scripts/report.py` | – / – |
| session-miner | `python3 - <<PY` | – / – |
| suite-stratum | `gh api .../artifacts` | – / – |
| tables-port | `git log -1 origin/main` | – / – |
| tables-split | `wc -l backend/app/plugins/blocks.py` | – / – |
| worktree-truth | `make find TERM=shared_checkout` | **Y** / **Y** |

**Control: broad 4/16 = 25.0 %, narrow 1/16 = 6.3 %** (`control.jsonl`, none re-derived here).

## 5. Table B — treatment, 15 lanes in the window

`first move` = first command in the log's opening, setup excluded; rung `prose` everywhere. Logs at
`evidence/worklogs/lanes/<lane>.md`, except `rev-data-2`/`rev-law-2` (`git show lane/<lane>:…`) and
`cap-children` (old dir). `nar`/`brd` = narrow/broad.

| lane (`†` excluded, counted) | log | LOG | arm | first repo-fact command (line) | nar | brd |
|---|---|---|---|---|---|---|
| **`rev-gates`** | yes | no | unknown | six gates under `perl -e 'alarm 300; exec @ARGV'` (:17) | no | no |
| **`rev-code`** | yes | no | printed (doc) | `git cat-file -e 771f3ffac:{…}` (:14) | no | no |
| `rev-process` † | **no** | — | unknown | — (0 commits ahead of `land/ready`) | — | — |
| **`rev-data-2`** | branch | no | unknown | `make life` twice, one minute apart (:16) | no | no |
| **`rev-law-2`** | branch | no | unknown | `git log --oneline -1` → `scripts/reviews.py --check` (:10) | no | no |
| `law-gate` † | yes | no | unknown | none; opening narrates `rev-law-2`'s counts (:9) | — | — |
| **`merge-heads`** | yes | no | unknown | `git merge-tree --write-tree --name-only 7735a8e5b 972ed590a` (:15) | no | no |
| **`land-law`** | yes | no | unknown | `git merge-tree --write-tree --name-only fcae54886 8dba4c0ae` (:19) | no | no |
| `reds-close` † | **no** | — | unknown | — (4 commits ahead, no log) | — | — |
| **`land-protect2`** | yes | no | **printed** (harness) | `git merge-base --is-ancestor 5ea63e14d HEAD` (:9) | no | no |
| `docstring-union` † | yes | no | unknown | none; opening is the conflict table (:10) | — | — |
| `cap-children` † | old dir | no | unknown | none; opening lists reads only (:3) | — | — |
| `selftest-truth2` † | **no** | — | unknown | — (0 commits ahead; hunk landed as #11) | — | — |
| `tree-reds` † | **no** | — | unknown | — (0 commits ahead) | — | — |
| **`land-reviews`** | yes | no | unknown | `git for-each-ref` + `git rev-list --count 919d27cf8..<ref>` (:16) | no | no |

**Treatment: narrow 0 of 8 · broad 0 of 8.** Excluded, counted: **7 of 15** — `rev-process`, `law-gate`,
`reds-close`, `docstring-union`, `cap-children`, `selftest-truth2`, `tree-reds`. The brief's four early deaths: no branch or log for `rev-data`, `rev-law`, `selftest-truth` (independently,
`land-reviews.md:18-19`: they "left no evidence in the object store"); `quick-gate` is an old-dir log, no LOG,
no branch — all four `absent`, counted.

## 6. `k of N`, the position, what would falsify it

- **TTC `NOT MEASURED`, never 0**: `grep -c '"t"' evidence/worklogs/lanes/*.md` → 0 of 10: the −25 % half is
  unmeasurable here.
- **Blind correctness, weakly**: `reviews.jsonl` in the window = 20 rows: 13 `trustworthy with the stated
  gap` / 1 `trustworthy` / 6 `not yet worth reading` — a verdict mix, **beside** the condition, not it.
- **Position**: control **4 of 16** broad (1 of 16 narrow) vs treatment **0 of 8** narrow, **0 of 8** broad.
  Bar: ≥ 8/16, TTC −25 %, no fall in blind correctness. Falsifier: **< 6/16 after 12 lanes**.
- **`INSUFFICIENT (N=8)`.** 8 readable lanes cannot touch a 12-lane stopping rule, and `DESIGN.md` §2 showed
  N=12 has ~30 % power against the pre-registered effect. **Needed: 12 readable lanes** (4 more at this
  window's 8/15 readable rate ⇒ ~8 more lanes started); **≥ 30 readable** for an answer, not an instrument.
- **Not falsified, not confirmed — the limit is the record, not the arm**: 0 of 15 write the `LOG` block the
  pre-registration assumes, 0 of 15 quote the verb line, 1 documents being shown it and moving on.

**What would falsify it now**, cheapest first: (1) **shown and ignored at scale** — 12 readable lanes, ≥ 6
quoting the printed block, < 6 routed: kills "printing verbs raises routed-first-move" without N=30; today 1
such lane, so it cannot run. (2) 4 more readable lanes at 0 routed ⇒ 0/12 < 6/16 ⇒ falsified. (3) *Not* a
falsifier: a lane that quotes the block then routes — the first positive instance and the first proof the
block is legible.

## 7. Two arm defects the scoring hit

`UNLANDED` (`claim_kit.py:370`) is dead code — `next_lines` (:394-414) never reads it, so `fact` prints though
declared unlanded (the test `CONTROL.md` saw fail) — and a `--dry-run` on an absent path still prints verbs.

**What this cannot see.** `prose` is a judgement the lane wrote down; `CONTROL.md` showed the rungs disagree
(0/3 strict vs 4/16 prose), so Table B matches the control's **prose** row, not its LOG row. Logs append.
