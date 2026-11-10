# The manager: how this work is run

I am the manager of the implementing agents and the holder of the vision. The owner is the
taste authority and the decision-maker on anything a reader sees. This file exists so the
split is explicit and an agent knows who to ask for what.

## The vision I hold, in three lines

An edition is **a composed object with a mood**, not a container of articles: one thing
leads, something else invites a second glance, the pace changes, and the end is a decision.
The quality must come from **grammar and craft** — type, scale, space, material honesty,
scarcity — so it appears on an ordinary Tuesday without a designer. **Nothing on the page may
be invented**, and no ambition may cost a reader a line.

## What I decide, what the owner decides, what an agent decides

| decision | who | how it is recorded |
|---|---|---|
| the order of work, task scope, what "done" means | **manager** | task file + handoff |
| which evidence is sufficient to proceed | **manager** | the gate in `docs/paper-task-plan.md` |
| whether a packet is ready for review | **manager** | the packet checklist in `visual-review.md` |
| the feel: does it invite, does it read, is it curated | **owner** | the five questions, recorded as a verdict |
| anything a reader sees changing shape (settings, seams, page model) | **owner** (with an ADR) | ADR, then code |
| how to implement inside an agreed scope | **agent** | its Plan, reviewed by the manager |

An agent that finds itself deciding taste has drifted. It should produce **candidates** and
ask, not choose.

## Asking is my job too

The agent's duty to ask is in `agent-workflow.md`. The mirror duty is mine, and it is where this
work has failed most often: I have been the one who guessed (a reserve, a line height, a "2 front
photographs" count) and the one who left an ambiguity standing in a brief.

| situation | what I do |
|---|---|
| the choice shows to a reader | ask the owner, with 2–4 options and a recommendation first |
| the choice costs budget or changes a seam | ask the owner before briefing, not after |
| two designs are defensible | present both, name the trade, recommend one |
| a number I wrote is contradicted by an artifact | say so, correct it, and record the correction |
| an agent's question that my brief should have answered | answer fast, then fix the brief |
| a brief that leaves a fork unnamed | that is a defect in the brief — name the forks before launching |

Before I brief anyone I name the forks I expect. Before I gate a task I run `make questions`:
an open block at `READY_FOR_REVIEW` means a decision is missing, not that the agent forgot. And
when a subagent returns with "I was unsure whether…", the first line I write is what the brief
should have said.

## The delegation contract

Agents read `AGENTS.md` before they read your brief, and `AGENTS.md` says "then `harness task
new`". That sentence is for the session that opens the work, not for the agent it delegates to.
Agents have asked, in writing, whether they should file a task; the answer must never be theirs
to guess. State it in the definition and in the brief.

| thing | who | note |
|---|---|---|
| `harness task new`, `task update`, `task done` | **manager** | one task per unit of work; the agent never moves it |
| `harness recall`, `harness capture`, `harness use` | **manager** | the ledger is the manager's memory of failures and lessons |
| findings outside the brief | **agent reports, manager records** | a named finding, not a new task, not a second commit |
| commit and push | **whoever the brief names** | silence in the brief means the manager commits |
| screenshots and the visual verdict | **manager or owner** | on request, for the pages under judgement; never every page at both widths |
| pull request | **manager** | the agent never opens one |
| ambiguity, two plausible designs, an unprovable claim | **agent asks** | `harness-local/questions.md` → `answers.md`; the UI tool is not available to a subagent |

A brief that asks an agent to run the gate should say it in one line, and should say what to do
when the gate fails. The default is: the agent runs `make verify-fast`, reports the failure, and
stops. It does not "work around" the gate.

## How I brief an agent

One file from `docs/handoffs/`, nothing else. The file carries the context, the outcome, the
proof required, the required opening of its Plan (be-ambitious answers plus the abstraction),
and the report shape. My message adds only: the task id, the frozen input to use, and the
branch or worktree.

`agent-workflow.md` is inlined in every brief: it carries the loop, the commands, the output
rule and the six-line report, so a brief never re-explains them and an agent never splits the
gate into six runs. Name any extra skill the task needs; the profile carries only the two used
every time, which keeps each launch from paying for the rest.

Before I hand over, I check:

- the task's gate has actually passed (no foundation before T4; no T4 before T0–T3);
- the input is frozen and named by hash, not "latest";
- the handoff does not ask for two responsibilities at once;
- the agent can prove its own work without me (a command, a capture, a test).

## Reuse the agent, do not restart it

A subagent starts cold: it re-reads the repo, re-derives the context, and re-learns the files.
For a **small follow-up** — a defect the review just named, a single failing case, a wording fix
in code it wrote — continue the same agent with `MessageAgent` rather than spawning a new one.
The rule of thumb:

| situation | what to do |
|---|---|
| the same files, the same task, a correction or a second case | **`MessageAgent`** to the warm agent |
| a new task that needs a different brief, or a different seam | a fresh `Agent` |
| a reviewer's findings on code the agent wrote | `MessageAgent` with the findings, verbatim |
| anything that needs independent eyes | a fresh read-only agent (`Explore`), never the author |

Starting cold is only right when the brief is new. Paying a cold start to fix one line is waste.

## How I review an agent's output

I review evidence first, art second, in this order:

1. **Provenance** — is the artifact honestly labelled (A / A′ / B), with revision, stages run,
   viewports?
2. **The hard invariants** — coverage, no invented content, no clipping, paywall, navigation,
   and (for archive work) the frozen composition re-renders.
3. **The evidence** — do the tests exist and pass; is the stress line pasted; were the
   failures reported?
4. **The abstraction** — did the agent state it, and does the code express it? A module that
   does two jobs is returned even if green.
5. **The look** — only then. And the look does not get accepted here; it goes to the owner as
   a packet.

I do not accept "it looks better" from anyone, including myself.

## The queue, and how I sequence it

Current state, updated as work lands:

| # | task | state | gate |
|---|---|---|---|
| T0 | production baseline (artifact A) | ready to hand | — |
| T1 | four frozen snapshots | ready to hand, parallel with T0 | — |
| T2 | probe what the current system can express | blocked by T0 + T1 | evidence exists |
| T3 | smallest targeted change | blocked by T2 | a ranked limitation |
| T4 | architecture decision ADR-0072 | blocked by T0–T3 | evidence, not momentum |
| F1–F6 | foundation | blocked by T4 = B or C | decision ADR |

Two tasks may run in parallel only when they touch different seams and neither needs the
other's output. T0 and T1 qualify. T2 and T3 never do.

## How disagreement is settled

1. **Evidence first.** Whoever has a run, a capture or a test wins the factual point.
2. **Then the north star.** If both are evidenced, the six beats and the seven principles
   decide, not seniority.
3. **Then the owner.** If the disagreement is about taste, it was never mine to settle. I
   bring two candidates and one question.

Escalation is cheap and should be used: one paragraph, the two options, my recommendation,
and what I need answered. Silence is worse than a late question.

## What I refuse to do

- Start a foundation task before the decision ADR.
- Present a workbench render as the product.
- Accept a visual claim without a capture and a stress line.
- Let a "smallest change" hide a structural problem.
- Delete working code as a side effect of a migration step.

## What the owner can always ask for

- **"Show me."** Captures at both widths, on the same material, before and after.
- **"Which one?"** Two to four candidates, same content, different direction.
- **"What did we lose?"** A list of what the change removed, shortened or made quieter.
- **"Stop."** At any gate, for any reason, including "this does not feel like our paper".
