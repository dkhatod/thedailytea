# Until GA: every lane is a trial, and the trial reports its own data

**The framing change.** We have been building instruments and *hoping* they get used. From now on the harness is in **beta** and
every lane is a trial with a labelled arm, an outcome and a debrief. The question each week is the owner's, verbatim: *what is
working, what is a bottleneck, is it the documentation or how agents operate, and what does the data say we should decide?*

## What we already measure (tonight's numbers, not a promise)

| channel | rows | what it answers |
|---|---|---|
`receipts.jsonl` | **87** | what ran, `cpu_s`, peak, exit, `guard`, `lane` (2 of 87 carry a lane — the rest predate the field) |
work logs | **16** | §5 what could not be found · §10 `not_known/not_needed/blocked/wrong_shape` |
`blockers.jsonl` | **23** | 7 classes, priced, ranked `cost × lanes` — **visibility 390 s, 4 lanes = rank #1** |
utilization study | 16 lanes | **4 of 16** first moves routed; 7 of 16 never considered the kit |
`claims.jsonl` | 6 | predictions with confidence; 1 resolved and **quarantined as backfilled** — no forward evidence yet |
`ETUDE.md` | 5 questions | **53 KB median** read to answer what a 160–273 B routed answer covers |
`session-usage.jsonl` | 431 | manager vs subagent output **1 : 11.25**; 5 compactions |

**So the data exists and is already decision-grade for three questions** (visibility, adoption class, token allocation). What is
missing is *attribution*, *lifecycle* and *cadence*.

## The four gaps, in dependency order (each with the lane that closes it)

1. **Lane attribution** — `lane` on every receipt. *`pytest-receipts` built it; it lands with the queue.* Without it, per-lane
   adoption is a guess and the utilization study falls back to counting mentions.
2. **Lifecycle events** — `events.jsonl`: `lane.claimed → first commit → green → landed → later red`. That is what yields **lead
   time** and **change-failure rate**, the two numbers that correlate with everything the owner cares about. Closes with a
   `lifecycle` lane (one file, four event types, append-only).
3. **Content-keyed verification** — `verified.jsonl` (`INCREMENTAL.md`), which yields **false-skip rate** and the **flake
   detector** as one mechanism (`FLAKES.md`).
4. **Owner-time** — autonomy metrics (`FRAMEWORK.md` §10): interventions per lane, stalls while inactive, time-to-unblock. Needs
   only the escalation queue and the session log we already mine.

## The weekly beta report — five questions, one page

`make beta` (planned: built once gaps 1–2 land), every Monday:

1. **Adoption**: verbs per lane class, and the `not_known / not_needed / blocked / wrong_shape` split — *doc defect, interface
   defect, or correct choice?*
2. **Bottleneck**: top three `blockers.jsonl` classes by `cost × lanes`, with the change since last week.
3. **Speed**: median time-to-first-correct-command per class (from the étude protocol), and **lead time p50** from events.
4. **Quality**: change-failure rate, `reds` open, flake rate, false-skip rate, `selftest` green/red.
5. **Prediction accuracy**: Brier score per lane from `claims.jsonl` — *are the agents' own estimates worth trusting?*

**Every row names the command that produced it.** A beta report without commands is a newsletter.

## GA criteria — written now, so "beta" cannot become permanent

The harness leaves beta when, over **20 consecutive lanes**:

- **≥ 3 of 4** lanes use a routed answer before re-deriving (today: 4 of 16);
- **`not_known` = 0** (today: 10) — the routed index answers the twenty real questions in ≤ 2 KB;
- **stalls while the owner is inactive = 0**, owner interventions ≤ 1/lane;
- **`reds` 0 open**, `make selftest` green, **flake rate 0**, **false-skip ≤ 0.5 %**;
- **change-failure rate** measured and ≤ `main`'s (today: unmeasured);
- **Brier**: forward claims exist and the register can say *"confidence 0.8 was right X % of the time."*

**Anything short of that is beta, and the report says which line is short.** The value of writing the criteria now is that the
data decides graduation, not a mood.

## The discipline that makes this a beta test rather than a dashboard

1. **Arm labels are mandatory.** Every lane's report names which brief shape and which tool set it ran under (`arm: brief-v3 /
   kit-5 / docs-harness`), so a change in the numbers can be attributed to a change in the harness.
2. **Compare to the last report, never to a feeling.** Each row prints `Δ vs last week`.
3. **A change is adopted only on the rule already written** (`FRAMEWORK.md` §5): ≥ 6 lanes, ≥ 25 % better on the target metric, no
   fall in blind correctness.
4. **The bottleneck class, not the loudest complaint, becomes the next lane.** Rank by `cost × lanes`, then act once.

## The first study — 30 lanes, coded (14 Dec, `evidence/study/`)

Corpus pinned (**N = 30**, 278 330 B, `sha256 637b9550…`), codebook pre-registered, **self-agreement 22 of 28 cells (79 %)**,
counter-search run before each finding. Five answers, each changing a decision:

| finding | number | the decision |
|---|---|---|
**wrong model dominates waste** | **68 of 95** priced dead ends are `wrong_model`, ~**159 s each**; `budget_wall` is 447 s × **9** | the expensive mistake is *picking the wrong approach*, not tooling — so the design paragraph and the exemplars earn their keep, and the claim register should ask for one line of approach before code |
**bounding commands separates fast from slow** | fast ≤35 min: `bounded_every_command` **4 of 8**; slow ≥60 min: **0 of 9** | our "never run unbounded" rule is now evidence-backed; put it first in `HEAD.md`, not third |
**false premises are mechanical** | **55** premises failed in **28 of 30** lanes; **44 of 55** are a path or a count a command would correct (`path_absent` 22, `count_stale` 13) | `facts.jsonl` (generated, `--check`-guarded) is the single highest-value instrument left |
**skip data is mostly absent** | **14 of 30 (47 %)** lanes record no §10 row (the brief guessed 30 %); `not_known` 28 vs `not_needed` 62; **3 values outside the enum** (`not_used`, `not_run`, `not_present` = 9 rows) | lint the work log for §10, and extend the enum with those three — a lane inventing a value is telling us the enum is wrong |
**most questions were not the owner's** | of 12 recorded asks: **tool 6**, **procedure 4**, **owner-only 2** | autonomy is cheap: two-thirds are answerable by `make find` (retired 18 Dec) and by an `ANSWERING.md` procedure — the owner was the bottleneck **once** in 30 lanes (900 s) |

**Silent lanes: 310 of 338 (91.7 %)** — and the reason is mechanical: `harness-local/` is gitignored, so a lane's log needs
`git add -f` to survive. The study lane had to do it too. **Until the standard lives in tracked paths, most lanes leave nothing.**

**The headline correction the counter-search produced:** *“the size budget costs 74 minutes”* became **“checking after writing
costs 74 minutes; checking first is free in 8 lanes.”**

### Correction to the study's Q2 table (15 Dec, from `worklog-lint` on the same corpus)

The §10 row counts were **inflated ~2× by row-splitting** — one line was counted as two rows in `capacity` and four in
`session-adapters` — and **one attribution was wrong**: `green-base`'s `wrong_shape` belongs to `make verdict`, not `make find` (retired 18 Dec).
Recomputed on lanes: **`make find` `not_known` is 3 lanes, not 9 rows.** **The decisions survive** (`find`/`explain`/`cost` → docs;
`make lanes` → interface: blocked 3 + wrong_shape 2); **the magnitudes do not**, and a decision that survives a corrected
magnitude is a better decision than one that needed the number.

And **`not_found` is a fourth invented value** (`deadends`, ×2 — *“`rg` prints nothing on this host”*). It joins the enum: a lane
that cannot express "the target is absent" invents a word, **and the invention is the finding.**
