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
| [`foundation.md`](foundation.md) | F1–F6, the engine modules | **T4 = B or C** |

Two files describe the process rather than a task:

- [`manager.md`](manager.md) — who decides what, how work is briefed and reviewed, how
  disagreement is settled, and what the owner can always ask for.
- [`visual-review.md`](visual-review.md) — the packet a subagent must produce for any visual
  change, the five questions the owner answers, and how the verdict becomes data.

T0 and T1 are independent and may run in parallel. T2 needs both. Nothing below T4 may
start before T4 lands.

## The standing rules (also printed inside each handoff)

1. **Read `AGENTS.md` first**, then the files the task names. `AGENTS.md` owns the
   invariants, doc triggers and verification gates.
2. **Read `.agents/skills/be-ambitious/SKILL.md`** and work at that altitude: the outcome
   beyond the task, the standard of the best person in the field, an outside judge for
   every claim, and abstract thinking about what the code is actually expressing.
3. **Visual work also reads `.agents/skills/blank-page/SKILL.md`**: references and numbered
   beats with a turn, never adjectives.
4. **Ask before you build** when the goal lacks an approach or two designs are plausible:
   up to three questions, each with a recommendation, then wait. Do not ask what the docs
   answer.
5. **One responsibility per module.** Read the callers before extending a symbol (`rg`).
   Never write a rule twice. Narrow typed interfaces. No speculative abstraction. A module
   near 700 lines is a design smell — split it in the Plan first.
6. **Prove with an outside judge**: a test, a measurement, a browser capture, a judge or
   critic run. A screenshot proves a look, never a composer.
7. **Never invent content**: no caption, deck, statistic, quote or reason that the source
   does not carry. Every decision is `{kind, code, params}`.
8. **Gate once per revision**: `make verify-fast`; add `make verify-full` when the change
   touches frontend, e2e, OpenAPI or Docker. Reuse the recorded result if the code has not
   changed since.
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
