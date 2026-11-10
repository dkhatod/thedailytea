# Brief template (copy this when launching an agent)

Replace the bracketed parts. Everything here exists because a child starts cold and may not
load the repo's skills.

```text
You are implementing [TASK ID + NAME] in the repository root.

Read first: AGENTS.md, [handoff path], [the two or three docs that handoff names].

## Required opening of your Plan (before you run anything)
Answer in writing:
1. The four ambitious questions for THIS task: Altitude (the outcome beyond the task, in the
   sentence a future agent should read), Depth (what the best person in this field would do
   that nobody asked — do it if cheap, else say why not), Range (which other field's METHOD
   applies), and the outside judge that decides success.
2. Abstract thinking in three lines: the abstraction, the invariant it implies, one
   observation that would falsify it.
3. A plan of at most six bullets, each a command.

## Authority and boundaries
- Instance: dev, dummy data. You may read the database (`DATABASE_URL` in .env; never print
  or write it) and create/log in throwaway accounts. Never write a credential to a file.
- Write only inside [allowed paths]. Do not edit production code, tests, or existing docs.
- Browser: headless Chrome by default (Playwright `headless: true`, or
  `chrome --headless=new`). Headful only if the task needs a real interaction or the owner is
  watching; say why. Record the viewport in every capture.

## The job
[The task, in numbered steps, with the exact commands and paths that already exist so the
child does not rebuild them.]

## If you are being continued

This may be a follow-up in a session you already own. If so: do not re-derive what you already
established, take the reviewer's findings verbatim, fix them with a failing test each, and report
the delta only — not the whole task again.

## Three rules for the report (required)

These are `.agents/skills/evidence-discipline`: trace the output, try to disprove the claim, bound
the report. Written out here because a child may not load the skill:

1. **Prove output, not declarations.** If your check reads the plan, it proves the plan. Reconcile
   emitted output against the frozen source.
2. **State the evidence boundary** in this shape, once per substantive claim:
   `Claim: … / Evidence: … / Not proved: … / Viewed: …`. Label each as measured, viewed,
   inferred or not tested. Never a stronger summary than the evidence supports.
3. **Try to falsify the fix.** Name and test the closest realistic case in which your invariant is
   false (two stories sharing a block, a pointer after its target, a device claiming a
   multi-sentence paragraph, the same image URL twice, correct metadata with missing text).

## Method: test-driven
No production code without a failing test first. Write it, watch it fail, make the smallest change
that passes, refactor. Report the failing output then the passing output. Use
`.agents/skills/test-driven-development` if you can load it; the rules above hold either way.

## Rules
- Reuse what exists. Do not build a new harness; if you must, keep it under ~40 lines and
  say why.
- **Ask the supervisor, do not guess.** You have `ask_user_question`: use it for any genuine
  fork, missing credential, or fact the repo cannot answer — up to three questions in one
  call, each with a recommendation. Stopping to ask is a success; guessing is not. Do not ask
  what the repo answers; read the code first.
- **Run the gate once.** When you have run `make verify-fast` (or the task's named checks),
  report the command and its result; the supervisor will not re-run it on the same revision.
- A refusal or a missing artifact is a result: record it with its code/reason.
- Prove with an outside judge: a test, a measurement, a capture with its viewport, a run.
- Time box: [N] minutes. If not done, stop and report what is blocking.
- Do not run `make verify-*` unless the task changes app code.

## Ask, and the forks I expect

Asking is part of the job, not a courtesy. The channel is `harness-local/questions.md` (a subagent
has no UI tool): one block per question — `## Q<n> · one line`, `where:`, `blocks:`, `options:`,
`recommend:` — and `harness-local/answers.md` carries my reply. Keep working on whatever does not
depend on the answer. No answer means take the most reversible option and say which.

Forks I expect you to hit in this task, and how I will answer them:

1. [fork] — my likely answer, and the number that would change it
2. [fork]
3. [fork]

Anything outside this list that you are unsure about: ask. A question the brief should have
answered is a defect in the brief, and I want to know about it.

## Report back
1. [the artifact, verbatim where it is structured]
2. [counts / hashes / paths]
3. What it proves and what it cannot.
4. Anything you refused or chose not to build, and why.
```
