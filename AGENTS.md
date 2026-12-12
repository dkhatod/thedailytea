# AGENTS.md — The Daily Tea

Personal newspapers from reader-chosen sources. Design for scale: `docs/ARCHITECTURE.md`.

- **Frontend work** (`frontend/`): read `frontend/AGENTS.md` first.
- **Backend work** (`backend/`): read `backend/AGENTS.md` first.
- `harness` means `uv run harness/bin/harness.py`; use `<command> --help` for
  syntax. `harness/README.md` documents the workflow and capture rules.
- [Start by task](docs/README.md#start-by-task). [Product scope](docs/product-architecture.md) describes intent; verify behavior at the consumer.

## The standard: one of one
The Daily Tea has no reference product; it is the reference. Every change to the composition engine obeys these
laws, and review refuses a change that breaks one:
1. **The page negotiates with its material** (`docs/adr/0121-the-page-negotiates-with-its-material.md`). The material
   offers; the layout asks; one negotiation chooses by measured fit. When nothing fits, the layout changes, never the
   material by force.
2. **Choices are data; procedures are code.** A number a designer would tune is a style row, not a Python constant.
3. **Every form has a second consumer.** A form, negotiation or style mechanism lands with a knob test (change only
   data; the paper changes) and a second-consumer test (another desk or source uses it with data only).
4. **Every choice states its reason** (`{kind, code, params}`, naming its knob), so the colophon can explain the paper.
5. **Foundations before features.** A defect seen twice is a missing foundation: record it in an ADR before a third fix.
6. **Judge the page in the real reader at 100 %**, beside a world-class reference. Tidy is not done.
Every task states its bar, and the contributor self-reviews until the work passes it before asking anyone to review
it. It stops early only for a blocker outside its files or the end of its turns. A question does not stop the work: ask
it with a recommendation, continue on that recommendation, and adjust when the answer comes. For a visual change the bar includes what a world-class art director
must see at 100 %: it starts from an idea, references from other art forms and a mock with real material, and is
reviewed, fixed and re-rendered with no round limit, aiming for work that stops the reader. For engine and backend work
the bar is evidence: a falsifier that fails first, the real consumer proved, and the gate green. Read `.agents/skills/be-ambitious/SKILL.md` before you plan.

## Before you start: understand and align

- **State your reading and assumptions.** Name ambiguity and the interpretation
  you chose. If uncertain, ask; do not guess.
- **Ask before you build** when the approach is unclear, multiple designs are
  plausible, or the change touches a seam, a setting, or reader-visible behavior.
  Restate the goal, compare tradeoffs, and ask up to three focused questions with
  recommendations. Wait for the owner. If new facts change the plan, realign.
  In a non-interactive run, record the options and choose the most reversible.
- **Aim high; keep the mechanism small.** Read `.agents/skills/be-ambitious/SKILL.md`
  and the `ponytail` skill. Consider the goal beyond the goal and what an expert
  would do. Push back when evidence or a simpler approach warrants it.
- **Write the answers in the task Definition.** A specific, routine request needs
  only one sentence per field. Use ASD-STE100: short, active, consistent sentences.
  No implicit state machines.

## Where a document lives

- On product work, trace one reader action through [intent](docs/product-direction.md), [ownership](docs/product-architecture.md) and the current consumer. Record the gap in the task, not as a new requirement. [Review guidance](harness/README.md#checking-a-product-decision).
- `docs/` ships to everyone. Update the topic owner; link instead of duplicating. Keep search terms and incoming anchors stable.
- **Expired** documents and sections named in **Partly expired** notices are historical, never instructions. Verify the active contract before relying on other sections. Check ADR status and successor scope in [the decision guide](docs/decision-guide.md).
- Keep plans, PR notes, handoffs, briefs and agent procedures in untracked `harness-local/agent-workflow/`. Publish durable facts in the product’s voice, not the notes.

## Configurability and transparency
Expose a choice as a setting only when it changes a perceivable outcome, has a
good default, and can be explained in one sentence. Keep other choices internal
or advanced. Users must be able to ignore settings and still get a good paper.
Show automated decisions and why; use the structured reasons in Hard invariants.
If unsure whether a choice should be configurable, discuss it with the owner first.

## Evidence discipline

For non-trivial implementation, fixes, refactors, integrations, and reviews,
read `.agents/skills/evidence-discipline/SKILL.md`. Match the evidence to the
risk and real consumer; trivial mechanical changes need only proportionate checks.

## Production code

Quality is part of acceptance. These structural rules are not taste:

1. **Read callers first.** Search the symbol before adding to a module.
2. **One responsibility per module.** If a module has several jobs, propose the
   split in the task Plan before extending it.
3. **Split before you grow.** Hand-written ceilings are about 700 Python lines
   and 1,900 for a Svelte surface. A new file near the ceiling is a design smell;
   a file past it needs a reason in the Plan. Before crossing a ceiling, extract
   the unrelated responsibility, give it a narrow interface, use tests as the
   oracle, and name the new module and reason in the Plan. `make check-sizes`
   enforces recorded budgets; named generated code and dev-only experiments are
   exempt in `scripts/check_sizes.py`. Oversized files need not shrink on touch.
   Never raise a ceiling instead of designing a module, or trade readability for
   a line count.
4. **Do not write it twice.** Search for the concept and reuse or widen the
   existing function. During a move or split, collapse exposed duplicates into
   one helper with the narrowest signature for all callers; unchanged tests prove
   the collapse was a move, not a rewrite.
5. **Keep interfaces narrow and typed.** Prefer existing code and platform
   features. No speculative abstraction, global mutable state, or new dependency
   without a reason the owner agreed to.
6. **Review cohesion and coupling, not only correctness.** import-linter covers
   Python boundaries; inspect Svelte component and state boundaries yourself.

## Hard invariants
When a file and this list disagree, the file wins.
- **Repo scoping.** Every repository query takes `user_id`. No unscoped reads.
  Another user's resource returns 404, not 403.
  (`docs/data-model.md`, `docs/auth-and-api.md`)
- **Immutability.** Never `UPDATE` `editions` or `item_versions`. Append-only.
  (`docs/data-model.md`)
- **Plugin boundary.** Plugins import only the plugin SDK. No services,
  repositories, or direct DB. Network only via `ctx.http`. (`docs/plugins.md`)
- **Structured reasons.** Reasons are `{kind, code, params}`, never prose.
  A ranker that returns an item without a reason is rejected.
  (`docs/composition.md`)
- **FastAPI is internal.** The browser talks only to SvelteKit.
  (`docs/ARCHITECTURE.md`, `docs/auth-and-api.md`)
- **No logging** of secrets or item content. (`docs/testing-and-deployment.md`)

## Workflow
**Every contributor creates and maintains a harness task.** The session that
opens the work owns its task and records its evidence. Local delegation notes do not replace this workflow.

**Managing lanes is a skill, not improvisation.** Framing a lane, writing a
brief, taking an exit as evidence, waiving a red, rotating a context-limited
agent and landing to integration are mechanics this repo has learned the hard
way. Read `.agents/skills/pioneer/SKILL.md` when you do any of them, and copy
`BRIEF-TEMPLATE.md` from the same directory: an unfilled brief line is a
returned brief. The skill states the anti-patterns we have already paid for;
it does not repeat the laws above.

1. **Frame and create the task.** Read the ambition skill and align with the
   owner as required above. Run `harness task new` (requires git `user.name`),
   then answer every `## Definition` field before Plan or implementation. The
   skill's four questions and rewritten ask inform the Definition; for routine
   work, add one sentence saying why it is routine. `harness check` rejects
   placeholders.
2. Before non-trivial work: `harness recall --domain <d> --for <task-id>`.
   `make verify-docs` runs `harness check --fail-on-seam` to check recall records.
3. While working: `harness capture --type <failure|lesson|success>` for every
   failure, lesson, and success. Always pass `--type`; the default is `note`,
   which never reaches recall. Run `harness use <capture-id>` when a recalled
   capture actually helped.
4. Before review: fill `Claims`, `Artifacts`, `Blockers`, `Terminal Status`.
   Capture what the work taught you (skip if nothing; do not manufacture one).
   Then run `harness task update <id> --status READY_FOR_REVIEW`. It runs
   `make verify-fast` and refuses on failure.
   - Add `--full` when the change touches frontend, e2e, OpenAPI, or Docker.
   - Already ran that exact gate on the final revision, with no change since?
     Do not repeat it: gate with `--skip-verify` and record the command and
     result in task evidence.
   - Docs-only task: use `--docs-only`. Executable, config, and test changes
     are not docs-only. Record the gate level and command in task evidence.
   - Run complete verification on the final revision before merge.
5. When the user asks you to open a PR, the work is reviewed. Run it as one
   unit: gate each task to READY_FOR_REVIEW, `gh pr create`,
   `harness task done <id> --pr <URL>` for each task, commit the task files,
   push. Do not stop after `gh pr create`.

## Verification
- `make verify-fast`: ruff, Pyrefly, import-linter, backend and harness fast
  tests, svelte-check.
- `make verify-docs`: harness seam check, `scrub`, harness tests.
- `make verify-full`: adds slow backend tests, Vitest and Playwright. OpenAPI drift and Docker boot run separately in CI.
- CI runs the Playwright `@smoke` subset in `.github/workflows/verify.yml`; the full local suite is not covered by that job.

## Doc triggers (`harness/harness.toml`)
When your diff touches certain paths:
- **auto**: CI regenerates. Do nothing.
- **gated**: draft an ADR in `docs/adr/`. A human merges it with the code.
- **spec**: STOP. The diff touches a reserved seam (`docs/extension-seams.md`).
  It needs an accepted ADR and human review before you continue. Do not merge
  code in this tier without one.
