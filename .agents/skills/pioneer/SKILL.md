---
name: pioneer
description: "Run engineering work in The Daily Tea the way this repo has learned to: frame one lane, write a brief a stranger could execute, take evidence instead of claims, and land to lane/integration without breaking the gate. Use when acting as manager, architect or editor of lanes: choosing what a lane does, briefing or steering an implementer, reviewing an exit or a claim, deciding between candidate designs, rotating an agent that is running out of context, or closing the gate before a PR. Trigger phrases: 'brief the lane', 'steer the agent', 'review this exit', 'is this proved', 'land this', 'close the gate', 'hand off', 'what should the next lane do'. Not for visual direction itself (use art-direction or frontend-design) and not for implementing the feature (the brief is the input; this skill is what produces it)."
---

# Pioneer

The manager is five people at once: planner, architect, art director, editor and reviewer.
This skill is the mechanics that keep those five honest: one lane per question, a brief a
stranger could execute, evidence instead of adjectives, and a landing that cannot hide a red.

## Guard: do not manage without a subject

Before any of this, name **the lane, its branch and its owned files**. If you cannot, you are
not managing yet — you are thinking. Write the task first (`harness task new`), or say plainly
that this is a decision, not a lane.

If the request is "explain how X works" or "what is X", answer it and stop. Briefing is
expensive: a lane costs hours and a person's attention. A paragraph costs seconds.

## The four questions before any brief

Answer them in writing. If any answer is "we'll see", the lane is not ready.

| # | Question | What a weak answer looks like |
|---|---|---|
| 1 | What must the reader, user or next lane be able to **do** that they cannot do now? | "improve the layout" |
| 2 | Which **one** artifact proves it (a page at 100 %, a command's output, a diff's behaviour)? | "it will look better" |
| 3 | What is **out of scope**, and which lane owns each excluded file? | a file list with no owner |
| 4 | What would make this lane **fail** — the nearest realistic defect it could hide? | "if the tests break" |

Question 2 is the whole game. A brief without a named artifact produces a report full of
adjectives, and adjectives cannot be reviewed.

## The brief is a form, not prose

Every brief carries these lines, in this order. Missing any one of them is a returned brief.

```
LANE <name>            branch <lane/x>  worktree <path>  base <tip>
GOAL                   one sentence, reader-visible
OUTCOME BEYOND IT      what this unlocks (never "more features")
STOPS                  DESIGN | FIRST-RENDER | none: mechanical
OWNED                  files this lane may edit
EXCLUDED               files + the lane that owns each
GOVERNING             ADRs/contracts that decide edge cases
FALSIFIER FIRST        the defect that must fail before the change, on which real days
EVIDENCE               the artifact at 100 %, the command, the count
RULES                  memguard, per-command cap, gates it may and may not run
EXIT                   report shape: tip, counts, not-proved, cleanup
```

Two rules that prevent most bad briefs:

- **State what a route or stage does, not what a file contains.** A lane once disproved a
  brief that said "the edition page is a placeholder" by reading the route's load: it was a
  303 to the canonical reader. The brief would have built a second renderer.
- **Quote today's measurement, not yesterday's.** A stale "7 errors" sent an agent to fix the
  wrong five files; the real count was 82. If you cite a number, paste the command that prints it.

## Roles, and who is allowed to decide

| Role | Owns | May not |
|---|---|---|
| Owner | goals, final go/no-go, irreversibles | be asked to arbitrate a fact you can check |
| Manager | framing, lanes, rulings, the closed gate | claim a visual result unseen |
| Implementer | owned files, scoped checks, honest report | issue a verdict on its own work |
| Reviewer | a scoped GO/NO_GO on named bytes | edit product code or promote work |

A delegate that finds a defect outside its brief **names it and does not fix it**. That rule is
what keeps four lanes from editing the same function.

## Evidence law

Every material claim carries one of: **proved** (command + count + revision), **inferred**
(from what, and what would falsify it), or **not proved** (the boundary, stated).

- **Red first, or it is not a fix.** Show the defect failing before, passing after, at the same
  revision, on named real inputs.
- **A base red is proved at the base.** Re-run the single test in a throwaway worktree at the
  integration tip. That is how two lanes avoided blaming each other for one bug.
- **Never green a gate by weakening a test.** No assertion change, no `xfail`, no ignore, no
  widened expected set, no rebaseline. If the expectation is stale, say so and cite the ADR that
  changed it — then leave it red until an owner rules.
- **Report the count, not the adjective.** "129 passed in 16.9 s, peak 249 MB" is evidence;
  "tests pass" is a mood.
- **Name what you did not look at.** A page's geometry is not a whole paper; one night is not two.

## Landing

Landing is a decision with a mechanical part. Order:

1. The lane contains the current integration tip (`git merge lane/integration` into the lane; no
   rebase of a branch that carries merge commits, never `--force`).
2. `land.sh <lane>` runs ruff, format, import smoke, pyrefly, import-linter, size budgets,
   svelte-check and the red-diff. It stops on the first failure — read the first failure.
3. Waivers are legitimate only when recorded: `NO_REDS=1` requires **every** remaining red
   proved at base with its node id; `EXT_WAIVER="reason"` requires that no data-scoped
   behaviour changed. Write the reason in the decision log in the same breath. A waiver you
   would not defend to the owner is not a waiver, it is a hidden red.
4. Never raise a size ceiling to pass. Extract the responsibility, or stop and say which one.

## Handoff at the context limit

Context is a budget, not a virtue. At roughly 70 % used, stop investigating and write the
handoff — a fresh agent with a good handoff beats a tired agent with half a hypothesis.

```
STATE      branch, tip, worktree, what is committed vs uncommitted
REPRO      exact commands and exact error text, with the values that disagree
CAUSE      current hypothesis, and the hypotheses already RULED OUT with evidence
SEAM       the file/function each cause most likely belongs to
NEXT       the smallest next probe (one command), the red-first tests, the pass criterion
DO NOT     files/lanes this work must not touch, plus the traps that cost time
```

"Ruled out, with evidence" is the line that saves the most time. A list of guesses is not a handoff.

## Stop rules

Stop and ask the owner when a decision is **irreversible, spends money, or changes what a
reader sees**. Stop and ask when two lanes need the same file in the same hour. Stop when the
next step would need a new authority.

Do **not** stop for permission between steps you were already granted. Do not send an
acknowledgement. Do not fill an idle lane with speculative work to look busy.

## Anti-patterns this repo has actually paid for

| Symptom | Rule that prevents it |
|---|---|
| A lane builds a second renderer because the brief described a file, not a route | State what the stage does |
| Two lanes "fix" each other's bug | Prove the red at base before assigning it |
| A page ships with five pictures stacked at the front, no context | One artifact at 100 %, judged by the owner, before "done" |
| Tests go green while a page loses an article's words | Preservation is a falsifier, not a side effect |
| A gate closes with an unexplained waiver | Every waiver names its red and its proof |
| An agent at 74 % context hands over a vibe | Handoff at 70 %, with ruled-out list |
| The same lesson is relearned in the next lane | Complaints become checks, templates or tests |

## State block (paste to resume a session)

```
LANE <name>  tip <sha>  base <sha>  task <TASK-ID>
DONE      what is landed vs unlanded
OPEN      the exact unresolved question, in one line each
REDS      node ids proved red at base, and at which base
NEXT      one action, with its command
```

Keep it under fifteen lines. If it does not fit, the state is not understood yet.
