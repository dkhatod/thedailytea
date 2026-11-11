# AGENTS.md — The Daily Tea

A newspaper-style aggregator. Design considering scale: `docs/ARCHITECTURE.md`.

- **The manager/subagent workflow is personal, not product.** Handoffs, the brief template,
  the question channel and the claim audit live in `harness-local/agent-workflow/` and are not
  tracked. Older notes that cite `docs/handoffs/…` refer to that directory.
- **Frontend work** (`frontend/`): read `frontend/AGENTS.md` first.
- **Backend work** (`backend/`): read `backend/AGENTS.md` first.
- `harness` means `uv run harness/bin/harness.py`; use `<command> --help` for
  syntax. `harness/README.md` documents the workflow and capture rules.
- **Composition experiments** (`scripts/composition_workbench/`): read its
  `README.md`. `make workbench` composes, then `/workbench` in the dev app draws
  the result with the real reader. Dev-only; not part of `make verify-fast`.
- Personal workflow: read `harness-local/AGENTS.md` if it exists.

## Before you start

Five rules. Each one has a field in the task's `## Definition`, and
`harness check` fails a task that leaves one as a placeholder. Write the
answers; do not hold them in your head.

1. **State your reading.** One sentence on what you think the ask is. If it is
   ambiguous, name the interpretations you saw and say which you chose.
2. **Say your assumptions.** Explicitly. If you are uncertain, ask instead of
   guessing.
3. **Ask before you build** when the goal lacks an approach, when more than one
   design is plausible, or when the change touches a seam, a setting, or what a
   reader sees. Up to three focused questions, each with a recommended option.
   Then wait.
4. **Think abstractly, and be ambitious.** Read
   `.agents/skills/be-ambitious/SKILL.md`. Its four questions plus the rewritten
   ask are the Definition. Ask what the goal beyond the goal is, and what the
   best person in this field would do that was not asked for. Read the
   `ponytail` skill for the mechanism: the outcome is ambitious, the mechanism
   is the smallest one that achieves it.
5. **Push back when warranted.** If a simpler approach exists, say so and say
   why. Disagree when the evidence says so.

A specific request with one reasonable approach needs one sentence per field.
That is enough; routine work stays light. Writing uses ASD-STE100: short
sentences, active voice, consistent terms.

### Delegation: the task file belongs to the session that opened the work

The session that opens the work owns the task file. It runs `harness task new`,
`recall`, `capture`, `use`, and `task update`, and it decides what "done" means.

A delegated agent does not run `harness task`, `harness recall`, `harness
capture`, or `harness use`. It works in the tree, runs the checks its brief
names, and reports. The session that briefed it records the result.

An agent that finds a second defect outside its brief names it in the report. It
does not open a task, and it does not fix it in the same commit. If the brief
and this file disagree about the process, the brief wins.

A delegated agent also does not open a pull request, commit, or push unless the
brief says so, and does not take screenshots or issue a visual verdict unless
the brief asks for one.

Everyone asks when unsure: the manager asks the owner, and the delegate asks the manager.
Asking is a duty, not a courtesy, and an unasked question that reached the report too late is a
defect in the brief. A delegated agent **asks** instead of guessing. A subagent cannot reach the UI, so
it asks through a file: it writes the question, the options and its
recommendation to `harness-local/questions.md`, and the session that briefed it
answers in `harness-local/answers.md`. Silence is not a decision: with no answer,
the agent takes the most reversible option and says which one it took.

### Aligning, when the ask is vague

Restate the ask and the assumptions, compare the options and their tradeoffs,
recommend one, then ask your three questions. A change that touches a seam, a
setting, or a user-visible behavior always aligns first, even when the request
looks specific. For a specific request with one reasonable approach, state your
reading in one sentence and proceed. If new facts change the plan, realign. In
a non-interactive run, record the options and choose the most reversible one.
No implicit state machines.

## Where a document lives

`docs/` is the product's documentation and it ships to everyone: architecture, ADRs, API, data model,
tests, the studies that record what the engine does. Write there when the document is true for anyone who
reads the repo.

Planning, PR notes, handoffs, briefs, and anything about how I run the agents are **not** product
documentation. They live in `harness-local/agent-workflow/`, which is untracked. If a planning note seems
to matter to everyone, promote the fact into `docs/` in the product's voice — do not move the note.

## Configurability and transparency
Expose a choice as a setting only when it changes a perceivable outcome, has a
good default, and can be explained in one sentence. Keep other choices internal
or advanced. Users must be able to ignore settings and still get a good paper.
Show automated decisions and why; use structured reasons. If unsure whether a
choice should be configurable, discuss it with the owner first.

## Production code

Quality is part of acceptance. These are structural rules, not taste:

1. **Read the callers before you add to a module.** `rg` the symbol first. A
   change made without knowing who calls it is a guess.
2. **One responsibility per module.** A file is not a place to put things. If a
   module has several jobs, propose the split in the task Plan *before* you
   extend it.
3. **Split before you grow.** A module that grows because the change had to go
   somewhere is a monolith in the making. The hand-written ceiling here is about
   700 lines for Python and 1,900 for a Svelte surface; a new file near that is a
   design smell, and a file past it needs a reason in the Plan.
   **Hitting the ceiling is the signal to design a module, not to raise the
   number.** When a change would push a file past it, extract the responsibility
   that does not belong there — one job per module, a narrow interface, the tests
   as the oracle — and say in the Plan which module you created and why. The gate
   is `make check-sizes`: a file may not grow past its recorded budget. It does
   **not** require an oversized file to shrink when touched, because that rule
   made people compress code to satisfy a counter — statements tucked onto one
   line, names shortened, docstrings thinned. **Never trade readability for a line
   count.** A file that grew a little and reads better is fine; a terser file is a
   style regression wearing a tidy diff. Generated code and dev-only experiments
   are exempt by name in `scripts/check_sizes.py`.
4. **Do not write it twice.** Search for the concept before you implement it.
   Reuse or widen the existing function. Two copies of one rule is a defect even
   while both pass tests, because the next change will fix only one of them.
   **Debloating is part of a refactor, not a later pass.** When you move or split
   code, collapse the duplicates the move exposes: extract one helper, give it the
   narrowest signature that serves every caller, and point them all at it. A helper
   that exists once and is used three times is the desired shape; three near-copies
   that agree today is the defect. Tests unchanged is the proof that the collapse
   was a move and not a rewrite.
5. **Keep interfaces narrow and typed.** Reuse existing code and platform
   features. No speculative abstraction, no global mutable state, no new
   dependency without a reason the owner agreed to.
6. **Review cohesion and coupling, not only correctness.** import-linter covers
   Python boundaries. For Svelte, check component and state boundaries yourself:
   a child that fetches, a store that knows a route, and a button that saves are
   three components wearing one name.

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
1. **Framing any task: read and apply `.agents/skills/be-ambitious/SKILL.md`.**
   Its four questions plus the rewritten ask are the `## Definition` fields; fill
   them before Plan. Routine work says in one sentence why it is routine. Do not
   start work until the Definition is answered and, for a vague request, the
   owner has confirmed it (see "Work with the owner"). Then `harness task new`;
   it needs git `user.name`. Only the session that opened the work runs it —
   see "Delegation" above.
2. Before non-trivial work: `harness recall --domain <d> --for <task-id>`.
   A diff that touches a seam fails `make verify-fast` without a recall record.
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
- `make verify-full`: adds Vitest, Playwright, OpenAPI drift, Docker boot.
- CI does not run Playwright (`.github/workflows/verify.yml` has no e2e step).
  `make verify-full` is the only e2e proof, so run it yourself.
- Run a gate once per revision. If the code did not change, reuse the recorded
  result instead of running `make verify-fast` or `make verify-full` again.

## Doc triggers (`harness/harness.toml`)
When your diff touches certain paths:
- **auto**: CI regenerates. Do nothing.
- **gated**: draft an ADR in `docs/adr/`. A human merges it with the code.
- **spec**: STOP. The diff touches a reserved seam (`docs/extension-seams.md`).
  It needs an accepted ADR and human review before you continue. Do not merge
  code in this tier without one.
