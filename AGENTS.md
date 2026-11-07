# AGENTS.md — The Daily Tea

A newspaper-style aggregator. Design considering scale: `docs/ARCHITECTURE.md`.

- **Frontend work** (`frontend/`): read `frontend/AGENTS.md` first.
- **Backend work** (`backend/`): read `backend/AGENTS.md` first.
- `harness` means `uv run harness/bin/harness.py`; use `<command> --help` for
  syntax. `harness/README.md` documents the workflow and capture rules.
- Personal workflow: read `harness-local/AGENTS.md` if it exists.

## Communication
Use ASD-STE100 as a writing guide: short sentences, active voice, and
consistent terms.

- Think before coding. State assumptions explicitly — If uncertain, ask rather than guess
- Present multiple interpretations — Don't pick silently when ambiguity exists
- Push back when warranted — If a simpler approach exists, say so
- Be proactive, ask clarifying questions.

## Work with the owner

Align before building when the goal lacks an approach, multiple designs are
plausible, or a change affects a seam, setting, or user-visible behavior.
Restate the ask and assumptions, compare options and tradeoffs, recommend one,
then ask up to three focused questions and wait. Record the confirmed outcome
in the task's `## Definition`; disagree when needed and explain why.

For a specific request with one reasonable approach, state your reading in one
sentence and proceed. If new facts change the plan, realign. In non-interactive
runs, record options and choose the most reversible one. No implicit state machines.

## Configurability and transparency
Expose a choice as a setting only when it changes a perceivable outcome, has a
good default, and can be explained in one sentence. Keep other choices internal
or advanced. Users must be able to ignore settings and still get a good paper.
Show automated decisions and why; use structured reasons. If unsure whether a
choice should be configurable, discuss it with the owner first.

## Production code
Quality is part of acceptance.
- Before extending a module, read its callers. If it has multiple
  responsibilities, propose a split in the task Plan.
- Keep interfaces narrow and typed. Reuse existing code and platform features;
  avoid speculative abstractions, global mutable state, and dependencies.
- Review cohesion and coupling as well as correctness. import-linter covers
  Python boundaries; review frontend component and state boundaries yourself.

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
1. `harness task new`. It needs git `user.name`. Read and apply
   `.agents/skills/be-ambitious/SKILL.md` when framing every task; keep routine
   tasks lightweight. Fill `## Definition` before Plan. Do not start work until
   it is answered and, for a vague request, the owner has confirmed it (see
   "Work with the owner").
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
  tests, svelte-check, `check`, `scrub`.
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
