# Handoffs: one file, one agent, one task

A handoff is self-contained on purpose. An implementer receives **one file** and nothing
else from this directory, so the file must carry its own context, the behaviour expected,
the proof required, and the shape of the report.

## The ladder

| task | produces | gate |
|---|---|---|
| [`T0-baseline.md`](T0-baseline.md) | artifact A: a published edition rendered by the real reader, with provenance | none |
| [`T1-freeze.md`](T1-freeze.md) | four frozen input snapshots, with what each cannot replay | none |
| [`T2-probe.md`](T2-probe.md) | `docs/e2-probe.md`: what the current system can and cannot express | T0, T1 |
| [`T3-targeted-change.md`](T3-targeted-change.md) | the smallest change that removes the top limitation, or proof it cannot be | T2 |
| [`T4-decision.md`](T4-decision.md) | ADR-0072: A, B, C or D | T0–T3 |
| **S0** | correctness pass on the foundations (tests first) | — |
| [`S1-slice.md`](S1-slice.md) | one rendered, source-faithful lead + continuation, with a small intent contract | S0 |
| **S2** | decide the vocabulary from what S1 proved | S1 |
| [`foundation.md`](foundation.md) | **superseded** — the old F1–F6 list; kept only for its acceptance tests | — |

Two files describe the process rather than a task:

- [`agent-workflow.md`](agent-workflow.md) — **inline this in every brief.** The loop, the two
  commands, the output discipline, the ask rule, and the six-line report.
- [`manager.md`](manager.md) — who decides what, how work is briefed and reviewed, how
  disagreement is settled, and what the owner can always ask for.
- [`visual-review.md`](visual-review.md) — the packet a subagent must produce for any visual
  change, the five questions the owner answers, and how the verdict becomes data.

## What a delegated agent does not do

The session that opens the work owns the task file. A delegated agent does **not** run
`harness task`, `harness recall`, `harness capture`, or `harness use`, does not open a pull
request, and does not commit unless the brief says so. It does not take screenshots or issue a
visual verdict unless the brief asks. It names a finding outside its scope in the report; the
manager files it. `AGENTS.md` carries the same rule under "Delegation".

T0 and T1 are independent and may run in parallel. T2 needs both. Nothing below T4 may
start before T4 lands.

## The ambition protocol (inline it in every brief)

A subagent may not load the repo's skills, so a brief that says "read the be-ambitious
skill" can silently produce nothing. **Put the method in the brief, and require the answers
in the Plan.** Copy this block into every launch:

```text
Before you run anything, write these three blocks at the top of your Plan.

1. The four ambitious questions, answered for THIS task, not in general:
   - Altitude — the outcome beyond the task. Write the sentence you would want the next
     agent to read after you are gone. Not "capture pages" but "a reference a future
     reader can trust and measure against".
   - Depth — what the best person in this field would do that nobody asked for. Name one
     thing. Do it if it is cheap; if it is not, say why you left it.
   - Range — which other field's METHOD applies (not its vocabulary). For evidence work:
     archival science (provenance, chain of custody, frozen manifests). For a probe:
     a capability walkthrough, not a demo.
   - The outside judge — the test, measurement, capture or run that decides whether you
     succeeded, and why you cannot grade it yourself.

2. Abstract thinking, three lines:
   - the abstraction you are working at;
   - the invariant that abstraction implies;
   - one observation that would falsify it.
   Then map each deliverable to the abstraction in one clause. If a deliverable does not
   fit, either the abstraction is too small or the deliverable does not belong.

3. The plan: at most six bullets, each a command you will actually run.

For visual work, also use the blank-page method: name the references, then write numbered
beats with a TURN (something revealed, changed or reframed), not adjectives.
```

A Plan without these three blocks is returned, not reviewed.

## Browser policy

Use **headless Chrome** by default:
- Playwright: `chromium.launch({ headless: true })`.
- CLI: `"Google Chrome" --headless=new --disable-gpu --hide-scrollbars --screenshot=...`.

Use a **headful** browser only when the task needs it: a real interaction the headless
build cannot perform, a timing/animation observation, or a capture the owner must watch
live. Say why in the report. The CDP endpoint on `127.0.0.1:9341` is a headful instance —
treat it as the exception, not the default, and never leave a window you opened.

Always record the viewport in the artifact (`innerWidth`, `innerHeight`, `devicePixelRatio`)
so a capture cannot claim a width it did not have.

## Test-driven by default (inline this too)

The repo ships `.agents/skills/test-driven-development`, and a subagent can load it (the agent
frontmatter whitelists it). The brief must still say the law out loud:

> **No production code without a failing test first.** Write the test, **watch it fail**, write the
> smallest change that passes, then refactor. If you did not watch it fail, you do not know it
> tests the right thing. Report the failing output and the passing output, in that order.

This is not ceremony. Four defects in this codebase — an accepted `nan`, a silent truncation, a
lead extent that crossed into another story, and a pointer that could point backwards — were all
validated data or plausible-looking code that no test would have let through.

## The three rules that stop a wrong conclusion

The canonical skill is [`.agents/skills/evidence-discipline/SKILL.md`](../../.agents/skills/evidence-discipline/SKILL.md);
[`evidence.md`](evidence.md) elaborates it for composition. In one line each:

1. **Prove output, not declarations.** Reconcile what the renderer emitted against the frozen
   source; an oracle that trusts the plan's own ranges proves nothing.
2. **State the evidence boundary.** Every claim in `Claim / Evidence / Not proved / Viewed`
   form. Never a stronger summary than the evidence supports.
3. **Try to falsify the fix.** Name and test the closest realistic case in which the claimed
   invariant is false, before calling it done.

## The standing rules (also printed inside each handoff)

1. **Read `AGENTS.md` first**, then the files the task names. `AGENTS.md` owns the
   invariants, doc triggers and verification gates.
2. **Read `.agents/skills/be-ambitious/SKILL.md`** and work at that altitude: the outcome
   beyond the task, the standard of the best person in the field, an outside judge for
   every claim, and abstract thinking about what the code is actually expressing.
3. **Visual work also uses the blank-page method**: references and numbered beats with a
   turn, never adjectives. Do not assume a subagent loads skills — inline the method in the
   brief (see the protocol above).
4. **Ask the supervisor before you build** when the goal lacks an approach, two designs are
   plausible, or a fact is missing: `ask_user_question`, up to three questions in one call,
   each with a recommendation, then wait. Do not ask what the docs answer — but do not guess
   either. A subagent that stops to ask is working correctly; one that silently guesses is
   the failure mode this rule exists to prevent.
5. **One responsibility per module.** Read the callers before extending a symbol (`rg`).
   Never write a rule twice. Narrow typed interfaces. No speculative abstraction. A module
   near 700 lines is a design smell — split it in the Plan first.
6. **Prove with an outside judge**: a test, a measurement, a browser capture, a judge or
   critic run. A screenshot proves a look, never a composer.
7. **Never invent content**: no caption, deck, statistic, quote or reason that the source
   does not carry. Every decision is `{kind, code, params}`.
8. **Gate once per revision**: `make verify-fast`; add `make verify-full` when the change
   touches frontend, e2e, OpenAPI or Docker. Report the command and its result in your handover.
   **The manager does not re-run a gate the agent already ran on the same revision** — a
   re-run is for a changed tree, not for reassurance.
9. **Capture what you learn**: `harness capture --type failure|lesson|success`.
10. **Visual work stops for review.** A subagent may say "ready for visual review"; it may
    not say "this looks good". The packet format is in
    [`visual-review.md`](visual-review.md): captures at 1440 and 390, the stress line, a
    provenance header, and one falsifiable claim per line.
11. **Report in the shape the handoff asks for.** A missed hard target with honest numbers
    is a good result; a polished claim without evidence is not.

## The visual gate (every task that draws anything)

A visual change is not done when it renders. It is done when the owner has answered the five
questions in [`visual-review.md`](visual-review.md) and the manager has recorded the verdict.
A subagent that finishes a visual task hands back a packet, not a conclusion.

## What a handoff never asks for

- A new engine before the evidence decides one is needed.
- A workbench render called a product baseline.
- Deleting working code as part of a migration step.
- A visual claim without a capture, or a composer claim without a run.
