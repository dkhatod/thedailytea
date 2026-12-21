# The dev-x plan: measure the harness, prove the speedup, improve on purpose

**The claim we are going to be able to defend:** *a lane in this repo reaches a trustworthy answer faster than it did
this morning, and we can name the command, the seconds, and the artefact that prove it — and the loop that keeps
improving it is itself measured.*

Nothing below is aspirational without a source. Every row is either an artefact that exists (✓), a lane that is running
(→), or a cell that says `NOT MEASURED (<reason>)`.

## 1. The metric tree — four levels, four owners, no duplication

| level | question | owner of the fact | today |
|---|---|---|---|
**L0 outcome** | did the work land, and how long did it take? | git + receipts | 318 commits ahead · 20 landed by the queue · landing latency **NOT MEASURED** (lane end stamp missing) |
**L1 workflow** | what does one job cost now vs before? | the paired measurement in each lane | compose 651.8 s → **1.34 s** (`make cover`) / 0.58 s (`make judge`) · join 17.7 s → **6.3 s** · `verify-docs` 142 s → **6 s** · `find` 2 of 84 runs (a *usage* hole, not a cost one) |
**L2 cost** | what does a run cost the machine? | `receipts.jsonl` | 84 runs · 1 130 s · peaks 2 359 / 1 231 / 604 MB · 39 non-zero exits |
**L3 trust** | can we believe a green? | the studies, each with a kill criterion | gate 8/19 → **14/19**; specificity **0 of 10 clean blocked**; mutation 90 % at n=10 (rung 75 %) |

The rule that keeps it honest: **L0 never restates L1 or L2.** The page links to the artefact; the artefact owns the number.

## 2. Instrumentation — what we must add, in the order that unlocks the most

1. **Lane identity in every receipt** (#170). 83 of 84 rows say the shared branch, so per-lane adoption is currently
   unknowable. `TDT_LANE` + `cwd` in the receipt makes L0 and L2 joinable. **This is the highest-value single field in
   the system.**
2. **`make scorecard`** (briefed): the page that prints L0–L3 with `NOT MEASURED` reasons. Without it the tree is a
   pile of separate numbers.
3. **`make capacity-report`**: per command group, n · p50/p95 peak and seconds · kill rate. It replaces the guessed tiers
   in `CAPACITY.md` with measured ones and tells the owner what a rung (6 000 → 4 000 MB) costs them.
4. **The lane interview** (new): at completion every lane answers six fixed questions into
   `evidence/worklogs/interviews.jsonl` — `first_thing_tried · tool_not_found · longest_wait · duplicate_measurement ·
   command_that_wasted_most · one_deletion`. Fixed fields, so the rows can be counted instead of read. **The receipts say
   what was guarded; the interviews say what was *reached for and missed*.** Neither alone is the truth.
5. **The lake join**: run dirs already hold `meta.json`/`stdout`; receipts carry the sha. One join gives *"this command,
   at this sha, cost this"* — the row the scorecard's "cost per workflow" column needs.

## 3. The proof that we sped up — paired, on the same material

A speedup only counts when both halves ran on the **same input at the same sha**:

| workflow | before (the path a lane took this morning) | after (the tool) | proof |
|---|---|---|---|
compose a plan to read one surface | 651.8 s (edit 11.5 · a4 392.9 · phone 243.7) | `make cover` **1.34 s** · `make judge` **0.58 s** | both in `recon/pages.md` with the run ids |
find the owner of a fact | RAG-grep, two lanes derived the same metric twice | `make find` (0.4 s, retired 18 Dec) — **but only 2 of 84 runs used it** | receipts + `EXEMPLARS.md` §moves |
answer "is this green?" | a suite run (minutes–hours) | `make verdict` ~5 s + `make verify-commit` 6.3 s | receipts `seconds` per command |
prove a doc still true | `verify-docs` 142 s | **6 s** after the split | 636/636 counts in `recon/tests.md` |
read what changed in my base | `git diff` + regressions | `static_delta --base` (~3 s) | `EVIDENCE.md` rows |

**The counterfactual is runnable, not argued:** the "before" column is not folklore — each is a command that still works
(the raw compose, the unsplit `verify-docs`, a bare `pytest`). The scorecard prints both, so a sceptic can rerun the
slow path and watch it cost what we said.

## 4. The improvement loop, with rungs the owner turns

```
receipts + lake + interviews  ──▶  make scorecard (p50/p95, adoption, cost per workflow)
                                        │
                     top cost by seconds  ──▶  one lane fixes it  ──▶  paired before/after (same sha)
                                        │                                        │
                                        └────────  re-measure next week  ◀───────┘
```

**Rungs** — a parameter the owner moves, each with the outcome it changes:

| rung | values | what the owner sees |
|---|---|---|
capacity `cpu_budget` | **4 → 2 cores** | fewer concurrent CPU-bound runs; the owner's editor stops waiting
`load_ceiling` | 0.35 → 0.2 × nproc | the queue starts refusing before the machine feels slow
`max_njobs` | **2 → 1** | `pytest -n` capped harder on a shared laptop
`nice` | +10 → +15 | suites yield to the owner's interactive work |
mutation score floor | 45 % → 60 % → 75 % | more mutants killed per landing, longer per PR |
gate blocking floor | 8/19 → 14/19 → ≥16/19 | more true defects caught, more false blocks to argue |
suite budget | 300 s → 240 s | earlier kill, more `UNKNOWN` strata |
`wait_s` in the queue | 900 → 300 | lanes bypass sooner; the queue loses authority |

## 4b. The qualitative half: the work log, and the loop it feeds

Receipts answer *what was guarded*. They cannot answer *why a lane grepped instead of calling `make find`* (retired 18 Dec), and that "why"
is where the next instrument comes from. So every lane writes `evidence/worklogs/lanes/<lane>.md` (`docs/harness/WORKLOG.md`
gives the shape): where it started, the recon that paid and the recon that did not, each dead end with its price, **what it
could not find**, where it waited, one deletion it believes in, three lines for the next lane, and estimates tagged
`evidenced` / `unevidenced`.

That closes the improvement loop *on the briefing itself*:

```
work logs (N lanes)  ──▶  one kaizen lane, monthly  ──▶  HEAD.md + briefs amended
        ▲                                                        │
        └──────────  next lanes hit fewer dead ends  ◀────────────┘
```

**Its own spend and saving are measured**: each amendment names the log line and the estimated minutes it removes; if the
next month's dead ends do not fall, the amendment is reverted. A brief that nobody reads is a failure of the brief, not of
the lane — the logs are how we find out which one it is.

## 5. What would falsify this plan

- **Guarded seconds rise while commits-per-hour stays flat** → the tools are being used, not helping.
- **Bypass rate above one third** → the queue is theatre; delete it (already a kill criterion in `CAPACITY.md`).
- **Interviews contradict receipts** (a lane says "I saved 10 minutes" with no command) → the interview is a rumour
  channel; keep only the fields a receipt can corroborate.
- **The scorecard's L1 numbers move without a paired before/after** → they are folklore; the row goes back to
  `NOT MEASURED`.

## 6. Cadence

- **Every landing**: its PR body carries the paired numbers (already the §7 rule) and one interview row.
- **Every session end**: `make scorecard` regenerated; the top cost row becomes the next lane's subject.
- **Weekly**: the seven studies' kill criteria re-checked; a rung may move; ADRs 0186/0187/0191/0192/0193 re-read.
- **Never**: a number promoted from prose to the scorecard without a command behind it. `make verify-docs` and
  `make report --check` fail the build when a page drifts; the scorecard gets the same guard.
