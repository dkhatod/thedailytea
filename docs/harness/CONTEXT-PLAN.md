# The context economy — token spend, blockers, and a dataset a lane can actually parse

**TL;DR:** the metric is time-to-first-correct-action, not tokens, and the blocker dataset is what a lane can parse.
Three derived datasets are generated, never hand-maintained, and the redundancy between pages is made mechanical.
Eleven sections: the phases, the scouting telemetry, the two-arm workflow experiments, and the decision rule written before the data.
Measured section 11: 53 KB median to answer a 273 B question; section 7 says what would falsify this plan.

**The question this answers:** not *"are our docs good?"* but **"how many tokens must a lane spend before its first correct
action, and which bytes are buying that?"** Today nobody can answer it, and the supply side is measurable right now:

| body of text | files | bytes | ≈ tokens | who should read it |
|---|---|---|---|---|
`docs/adr/*.md` | **231** | 1 663 212 | ~416 k | nobody in full — a lane reads *one* ADR, chosen by a pointer |
`docs/*.md` | 54 | 1 120 792 | ~280 k | the page for the task, never the corpus |
workflow root `*.md` | **55** | 1 160 048 | ~290 k | **four of them are 780 KB of history** |
  ├─ `DECISIONS-LOG.md` | 1 | **261 171** | ~65 k | nobody, ever — it is an archive |
  ├─ `TESTING-VISIBILITY-DECISIONS.md` | 1 | **214 119** | ~54 k | an archive |
  └─ `engine-foundations-plan.md` | 1 | **145 936** | ~36 k | an archive |
`briefs/` | 50 | 176 999 | ~44 k | **one brief per lane** |
`recon/` | 12 | 67 563 | ~17 k | **one topical file per question** — the good shape |
`AGENTS.md` (root + 2 dirs) | 3 | 10 382 | ~2.6 k | every lane, every session |
`evidence/worklogs/` | 10 | 31 061 | ~8 k | the kaizen lane, monthly |

**Reading of the table:** the *routing* artefacts (`recon/` 17 k, `briefs/` one-of-fifty, `AGENTS.md` 2.6 k) are already
token-efficient. The *archive* is not — **780 KB ≈ 195 k tokens sits inside the searchable tree** and has no reader, and
`docs/adr` at 231 files has no question-shaped index. A lane that greps instead of routing pays for the archive, which is
exactly the failure `EXEMPLARS.md` names: *"an artefact the next lane cannot see does not exist"* has a twin — **an
artefact it can see and should not read is a tax.**

## 1. The metric that matters: TFA, not tokens

**TFA — tokens to first correct action.** Not "how many tokens did the lane burn" (that rewards small briefs and punishes
investigation) but **how many tokens before it ran the command that answered the question.** Two ways to get it:

- **Supply-side, cheap, honest today:** a **doc étude** — take the five questions lanes actually asked tonight, give each to
  a fresh agent with no context, count *files opened and bytes read* before its first correct command, and compare against a
  routed answer ("read `recon/gates.md`, then run `make verdict`"). Cost: three short lanes, ~20 min. **This is the number to
  publish first**, because it needs no platform change.
- **Demand-side, needs instrumentation:** the agent wrapper records `usage.input_tokens / output_tokens / cached` per turn.
  Receipts already carry a `cmd` and a `lane` (landing now); a `tokens` field on `lane.closed` makes "what a lane cost" a
  query. Until then, the work log's §9 estimate with `evidenced: false` is the only demand-side row, and it never enters a
  total.

**Budget, stated so it can fail:** a recon-only lane ≤ **60 k** tokens, a build lane ≤ **200 k**, and **no lane should read
more than 8 KB of prose before its first command**. The third one is the actionable one and it is checkable from work logs.

## 2. The blocker dataset — "what are agents facing", as data

Work logs already contain the answer in §5 (*what I could not find*) and §4 (*dead ends with their price*). Nobody
aggregates them. `evidence/worklogs/blockers.jsonl`, one line per blocker, extracted from the logs (and, once
`make interview` (planned, not built) exists, from the interview's `tool_not_found` and `command_that_wasted_most`):

```json
{"lane":"suite-stratum","blocker":"lake has no meta.json","class":"stale brief premise","cost_s":420,
 "tried":["ls runs/<id>","json manifest.json","ls summary.json"],"fix":"brief names manifest.json; recon/lake.md updated",
 "evidenced":"recon/lake.md + the lane's LOG rows","status":"fixed by this lane"}
{"lane":"lane-identity","blocker":"the ingest line grew receipts= and two pins still assert the old shape","class":"stale pin",
 "cost_s":90,"fix":"owner decision: update the pins, or the line should not have grown","status":"open"}
```

**Classes, so the count is meaningful:** `stale brief premise` · `missing instrument` · `stale pin/test` · `naming ambiguity`
(one lane, three names: `debloat-delete` / `deletions` / `3fbfa3092`) · `wait on the machine` · `tool not found` ·
`doc contradicts tree`. The scorecard then prints `blockers: N open · M closed this week`, and the kaizen lane eats the top
class. **This is the "roadblocks agents are facing" answer, in the form the next brief can consume.**

## 3. Three derived datasets, each generated, never hand-maintained

1. **`HARNESS.md` (≤ 4 KB, generated, `--check`-guarded)** — the twelve facts that answer most questions: the five commands,
   the lane lifecycle, where the lake lives, what a receipt is, the gate's two strata, the four refusals. Every line carries
   a source (`file:line` + the command that proves it). *Why generated:* the moment it is hand-written it becomes a sixth
   copy of facts that already have owners — the exact drift `make report --check` exists to prevent.
2. **`facts.jsonl`** — one claim per line: `{claim, source, line, verify_command, verified_at_sha}`. We already have the
   machinery: `check_doc_citations` parses citations; this inverts it into a queryable index. An agent greps **one line**
   instead of reading eight files, and a stale fact is a failing row rather than a paragraph nobody rechecks.
   **Built 14 Dec:** `evidence/facts.jsonl`, generated by `scripts/facts.py` (`make facts`) as
   `{id, claim, source, verify, kind, verified_at}` — the `line` lives inside `source` as `path:line`, and `kind` was
   added because a brief needs to know *which* class of premise it holds (`path` · `count` · `target` · `env`).
   Measured at `3b6fa5b67`: **42 rows, all 42 holding**; `make facts ARGS=--check` re-runs every `verify` at `HEAD`
   and exits 1 naming the row, 2 on a dirty tree. Coverage of the study's 44 mechanical premises: **30 (68 %)** —
   `target_absent` 7/7, `path_absent` 15/22, `already_exists` 2/2, `count_stale` 6/13; the 14 uncovered are 8
   clone-local (a ref or commit that a fresh clone does not have, so the fact could not hold there) and 6 prose
   with no checkable object ("the append-only register"). Readers: `make fact ID=…` prints one pasteable row, and
   `scripts/facts.py --lint <brief>` is called by the private `briefs/lint.py` — it fails on a brief naming an absent
   path and warns on a number that disagrees with a count row (it caught `scorecard.md`: "57 targets", tree 67).
3. **`question-index.md`** — the top twenty questions **lanes actually asked** (from blockers.jsonl §5), each mapped to the
   minimal file set and the one command. Routed by *question*, not by topic: `answer = question → (file, command)`. Twelve of
   those twenty today are answerable in ≤ 2 KB.

## 4. Make redundancy mechanical, not moral

- **Supersession front-matter**: every doc/ADR/brief declares `status: live | superseded-by: <path> | archive`. A reader
  (and the search index) skips archives by default; `make find` still returns them with a tag, because history should be
  findable and not read by accident.
- **Shingle check** (`make docs-dupes`, planned, in `verify-docs`): tokenise pages into 5-grams, fail when **> 40 % of a page's
  shingles also appear on another page**, listing the pair and the overlap. That is how six duplicated metrics were caught by
  humans tonight; a script catches the seventh before it lands.
- **The three archives** (780 KB) move to `evidence/archive/` with a pointer each — searchable by path, excluded from
  defaults. `.ignore` already excludes `evidence/`.

## 5. `AGENTS.md`: a ladder, not a wall

Root `AGENTS.md` holds **contracts that change a decision** (ten today, ~2.6 k tokens with the two directory files). The test
for a line: *delete it — does any decision change?* If not, it is culture, and culture belongs in `EXEMPLARS.md`. Directory
`AGENTS.md` files keep local invariants only. Nothing in `AGENTS.md` may describe a command whose existence is not checked by
`make explain`'s census — a doc that names a missing target is worse than silence.

## 6. Phases, with what each unlocks

| phase | work | what becomes measurable |
|---|---|---|
**P0 (today, ~30 min, no code)** | doc étude on five real questions (files opened + bytes before the first correct command); blockers.jsonl seeded from the ten existing work logs; the three archives tagged and moved | **TFA**, blocker classes, and how much of the 780 KB nobody needed |
**P1 (a lane)** | `HARNESS.md` + `facts.jsonl` + `question-index.md`, all generated with `--check`; `make docs-dupes` (planned) in `verify-docs` | answers per KB; duplication ratio; a routed first read ≤ 2 KB |
**P2 (platform)** | `tokens` on `lane.closed`; `make context-report` (planned) beside the scorecard | token spend per lane class, cache hit rate, cost per landed commit |
**Rungs** | brief max bytes (6 KB), recon file max (8 KB, enforced today), archive exclusion on/off, docs-dupe threshold 40 % → 25 % | each one a number the owner moves and sees |

## 7. What would falsify this plan

- **TFA does not fall after P1** → the routing was not the problem; the lanes were not reading at all, and the fix is
  prompting, not datasets.
- **Blockers.jsonl grows faster than it closes** → we are recording obstacles rather than removing classes; the kaizen lane's
  amendments are the wrong lever.
- **A `HARNESS.md` line drifts from its source** → generated-with-`--check` was the right call; a hand-written digest would
  have been a sixth copy of the truth (this is the ADR-0192 lesson applied to prose).
- **Token spend per landed commit rises while commits/hour stays flat** → the harness is buying ceremony.

## 8. Scouting telemetry — measure the diet, then divide the docs from it

**The idea.** Every lane runs a *scout* before it builds: a sequence of searches, reads, `ls`s and one-line commands. That
sequence is the most honest record of how the harness is used, and we throw it away. Capture it cheaply and three questions
become answerable with data instead of taste: *where do lanes look first*, *which pages are read together*, and *which
workflow shape reaches a correct answer fastest*.

**What to capture (no platform change needed in phase 1).** The work log's `LOG` block gains three fields per row —
`bytes` returned, `kind` (`search` | `read` | `tree` | `command`), and whether the lane referenced it again. Then a lane's
diet is a small table:

```
lane x   kind     target                        bytes   reused?   first correct command at row 7
         search   "verdict stratum"              1 812   no
         read     recon/gates.md                 6 940   yes (2 later rows)
         read     docs/testing-visibility.md    18 400   yes
         command  make verdict                   2 100   yes (this was the answer)
```

**The five numbers that fall out, each with a decision it changes:**

| number | definition | the decision it drives |
|---|---|---|
**first move** | the kind+target of row 1 | if `search` dominates, the pointer index is not being trusted → fix the pointer, not the searchers |
**bytes before the first correct command** (TFA, supply side) | sum of `bytes` up to the row that answered | > 8 KB prose ⇒ that question needs a routed answer or a generated dataset |
**reuse rate** | reads referenced again ÷ reads | a page with a low reuse rate is being skimmed for one fact — it should be a `facts.jsonl` line |
**re-read rate** | same target read twice | the highest-signal waste in the system: the page did not answer on the first pass |
**dead-end ratio** | dead-end rows ÷ all rows | per lane class; if it rises, briefs are drifting from the tree |

**Doc division, from co-reads rather than tidiness.** Build a co-read graph: two pages are joined when the same lane reads
both. Cluster it. **A cluster is a document**; a page whose sections land in two clusters is two pages, and a fact read by
every cluster belongs in `HARNESS.md`. That is the mechanical version of "is our docs inefficient": not "is the page long"
but **"is this page read by the same lanes its sections are"**. It also tells us what to *archive*: pages read by no lane in
90 days, with the count beside them.

## 9. Workflow experiments — same task, two arms, one number

The exemplar's rule is that a seam is proven by a second user. The same discipline applies to **our own workflow**: a brief
shape, a routing scheme or a search habit is a hypothesis, and hypotheses get two arms.

**The template (`briefs/EXPERIMENT.md`):** one task with a known answer (reuse a finished lane's question — the answer
already exists, so correctness is checkable without a suite), two arms, N pairs:

| arm A | arm B |
|---|---|
brief + pointer index only (no recon page named) | brief + the one recon page named, nothing else |
exact search (`rg` with the repo's `.ignore`) | fuzzy/agentic search over the same tree |
code-first (read the consumer, then the doc) | doc-first (`docs/` entry, then the consumer) |

**Measure per arm:** bytes before the first correct command · wall time · commands to the answer · **correctness judged by a
blind reviewer against the recorded answer**, not by the lane. **Minimum N = 3 pairs per claim**, and the arms must run on
the same material at the same sha, or the comparison is folklore — the same rule `make cover`'s before/after obeys.

**What we already know, without an experiment** (so the first experiment is targeted):
`make find` (retired 18 Dec) was used in **2 of 85** guarded runs while lanes grep; three lanes tonight reported **10 false brief premises**
between them (ci 2, suite-stratum 3, scorecard 5) — a median of ~3 per lane. That is the strongest doc signal we have and
nobody has to be asked for it: **every "the brief's premise was false" line is a located documentation defect with an
owner.** Aggregate them by class (`stale fact`, `wrong path`, `missing instrument`, `wrong counting rule`) and the docs that
are wrong most often are the ones to split, generate, or delete — decided by a count, not by a feeling.

## 10. The data-driven decision rule (write it before the data arrives)

A change to docs, briefs or routing is adopted when, over **≥ 6 lanes**, it lowers *bytes before the first correct command*
by **≥ 25 %** with **no fall in blind-review correctness**; a change is reverted when it fails either half. Retention: a doc
with **no read in 90 days** and no incoming citation is archived with its count printed. **These two rules are the whole
"ambitious data-driven" claim** — without them the datasets are a diary.

## 11. Measured (14 Dec, `evidence/context/ETUDE.md`): 53 KB median to answer a 273 B question

Five questions asked in anger tonight, measured from the record:

| # | question | actual bytes → first correct command | minimal routed path | ratio | verdict |
|---|---|---|---|---|---|
1 | does a run dir carry `selector`/`sha`/`exit`? | **54 267** (8 files) | 273 (`sed -n '73,80p' lake.py`) | **199×** | stale fact |
2 | how does a PR get green with no review? | **67 656** (8 files + 4 greps) | 12 327 (`make explain` + a job grep) | 5.5× | missing pointer |
3 | what does the harness cost, who uses it? | 7 297 (2 files) | 160 (one fold over `receipts.jsonl`) | 46× | **routed** |
4 | does a receipt know its lane? | 10 996 | 241 (`recon/lake.md:25-26`) | 46× | stale fact |
5 | where is the stratum's floor defined? | 54 451 | 184 (`make find TERM=stratum`, retired 18 Dec) | **296×** | **no artefact** |

**Median actual 54 267 B · 1 of 5 questions had a pointer that worked · 1.2 % of the minimal path was a routed artefact,
93.5 % had to be re-derived.** Two of those verdicts are `stale fact` — a page that *routes* to a wrong answer is worse than no
page, because it is trusted.

**What this changes, concretely:**
1. **The routed answer is the product, not the page.** Q3 is 160 B and *routed*: that is what every question should look like.
   Q2's minimal path is 12 327 B — **over the 8 KB read cut** — and no prose can fix a *join* of two files, so it must be
   **generated** into `facts.jsonl` (`{"gate": …, "runs_in": "local|ci|none"}` × the workflow jobs).
2. **`LOG` rows need `bytes` + `kind` + `reused?`** (this is why the numbers are *lower bounds*: two of four logs have no LOG
   block at all, so the étude measures the logs' brevity as much as the lanes' diet).
3. **A brief may cite a page only with a line range** (`file:line`), never a filename — the étude's own premise failed by
   naming `recon/lake.md` where the wrong claim was in `briefs/suite-stratum.md:22`. That is now the `facts.jsonl` schema.

**The adoption bar this sets:** if a change does not move the median from 54 KB toward 8 KB, it is not a routing fix — it is
another page nobody reads.

## 12. The operator's ledger — what session mining measured, and the determinism contract

`session-miner` produced the first numbers about how *the fleet* spends effort, not just how one lane spends time
(`evidence/context/SESSION-MINING.md`, `session-usage.jsonl`, 431 rows; `mine.py` recomputes in 20 s).

### What it measured (and where each number is trustworthy)

| finding | value | trust |
|---|---|---|
manager turns | **3 021** | reconciles 3 021/3 021 (`totalTokens == input + output + cacheRead`) |
**subagent output tokens** | **23 063 762 — 11.25×** the manager's 2 050 378 | from 380 launch/complete notices; **output only** |
compactions | **5**, not 30 (my brief's tally came from a different, larger log) | the log's own records |
`grep '"input":'` | overstates by **2.25×** (3 keys collide: `usage.input`, `usage.cost.input`, lane-notice `input`) | a **determinism bug**, not a measurement |
`contextPercent` vs `turnCount` | correlate **0.935** | one of those field names is lying — do not pick the flattering reading |

**The reading that matters:** the fleet burns **eleven parts subagent to one part manager**, so thrift belongs in briefs,
reports and durabilily rules — *not* in making the manager read less. And the manager's 1.09 B `totalTokens` is dominated by
**cacheRead**, i.e. re-reading context it already paid for: that is the cost of *not* having a routed 160 B answer.

### What is valuable, what is not

- **Valuable:** the manager/subagent ratio (allocation), compactions (context pressure), per-lane output (effort proxy), tool
  histogram with error rate (which verbs fail), and lane wall-clock from launch→complete.
- **Not valuable:** `totalTokens` as "cost" (cache-dominated), any per-lane **prompt** spend (not recoverable: notices carry no
  `cacheRead`, and `input/turn`=870 is below any real prompt), and message content of any kind.
- **A trap to name:** three different keys call themselves `input`. Any script that greps for a metric name instead of reading
  its schema will be wrong by 2.25× — the same class of error as a doc claiming a path that does not exist.

### The determinism contract (this is the price of using the data at all)

The session log is **live and append-only**, so every published number must state the cut it was computed on:

1. **Pin the snapshot** by `(byte_size, sha256_prefix)`; `mine.py` pins `35 190 392` bytes and its output (minus the volatile
   `DISK` line) hashes to `b162b996…` on every run. **No cut, no number.**
2. **Separate volatile rows** (on-disk size, wall clock of the run) from deterministic rows; a `--check` compares only
   deterministic rows against a committed aggregate.
3. **Commit the aggregate, never the log**: `evidence/context/aggregates/<sha>-<bytes>.json` — small, diffable, reviewable, and
   free of content. The log stays local.
4. **Reprocess to verify**: `make session-report --check` re-runs `mine.py` against the same cut and fails if a deterministic
   row moved — the same guard as `report --check` and `scorecard --check`, so one mental model covers all three.
5. **Join by lane, not by time**: subagent notices carry ids; map them to lane names from the prompt's first line, then to
   `lane.closed` events when the event log lands. **Cost per landed commit** is the only fleet number worth defending.

### What we should build, in order

1. `make session-report` (+ `--json`, `--check`) over the pinned cut, printing five rows: turns · manager vs subagent output
   share · compactions · tool error rate · lane wall-clock p50. **One page, under 8 KB, no content.**
2. The **lane join** once `events.jsonl` exists: `lane → tokens_out → landed? → cost per landed commit`. That single line
   decides whether the fleet is worth its tokens, and nothing else on this page does.
3. A **trade study** (two arms, N≥3): the same five questions from the étude, answered with (a) the current brief and (b) a
   brief carrying its five routed answers inline at 160–273 B each. Measure tokens to first correct action. **That is the
   experiment the 11.25× ratio pays for.**
