# AGENTS.md — The Daily Tea

A newspaper-style aggregator.
Design: `docs/ARCHITECTURE.md`. Its §1 ranks the principles: Finite,
Transparent, User-configured, Fail small, Self-hostable, Extensible, Lean.
Use that order to settle tradeoffs.

Harness CLI: `uv run harness/bin/harness.py <cmd>` (written `harness` below).
Run `--help` or read `harness/README.md` when you need detail. Do not guess flags.

Read `harness-local/AGENTS.md` for personal workflow if it exists.

## How you work
1. **Code over prompting.** If a step is deterministic (sort, filter, parse,
   calculate), write code. Use your reasoning for judgment, not execution.
2. **Prove it.** Claim nothing without a test or a passing gate.
3. **Pull, don't dump.** Use `grep`/`read_file` for exactly what you need.
   Do not ask for file dumps. Bigger context means worse reasoning.
4. **Externalize state.** Chat history is volatile. Git and `harness/tasks/`
   are durable. Set your task file's terminal status before you stop.
5. **Ask and discuss.** Ask clarifying questions. Present tradeoffs. Use short
   sentences, active voice, and consistent terms (ASD-STE100 as a guide).
   Keep technical precision and state uncertainty.
6. **Keep modules small and single-purpose.** import-linter checks Python
   boundaries; review frontend component and state boundaries explicitly too.

## Production code
Quality is an acceptance requirement, not later cleanup.
- Before you extend a module, read its callers. If it already has more than one
  responsibility, propose a split in the task's Plan before adding to it.
- Keep interfaces narrow and typed. Reuse existing code and platform features.
  Add no speculative abstraction, global mutable state, or dependency.
- Review your own diff for cohesion and coupling, not only correctness. Green
  tests do not prove either.
- import-linter checks Python boundaries. Check frontend component and state
  boundaries yourself.

## Product design quality
- Aim for high-end Apple-like polish with Notion-like coziness and
  personalization. Take the qualities, not literal UI copies; preserve the
  product's newspaper identity and ranked architecture principles.
- Polish means precise typography, spacing and alignment, clear hierarchy,
  restrained motion and predictable interactions. Give focus, loading, empty,
  error and recovery states the same care as the happy path.
- Coziness means a calm, welcoming reading and writing space: readable text,
  subtle warmth and considerate copy, not decorative clutter or visual noise.
- Personalization must be user-controlled, optional and reversible, with
  thoughtful defaults. Let users make the space their own without making setup
  a prerequisite or hiding essential controls.
- Evaluate changes through concrete HCI personas and tasks: a first-time reader,
  a daily reader scanning an edition, or a writer returning to unfinished work.
  Explain which friction a change removes; do not justify it by taste alone.
- Accessibility and performance are part of polish. Preserve keyboard and touch
  access, visible focus, contrast and reduced-motion support; check affected
  viewport sizes and interaction states. Never trade usability for decoration.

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
1. `harness task new`. It needs git `user.name`. Fill `## Definition` before
   Plan; do not start work until it is answered.
2. Before non-trivial work: `harness recall --domain <d> --for <task-id>`.
   A diff that touches a seam fails `make verify-fast` without a recall record.
3. While working: `harness capture` every failure, lesson, and success.
   Run `harness use <capture-id>` when a recalled capture actually helped.
4. Never edit `harness/memory/rules/`. A human promotes rules weekly.
5. Before review: fill `Claims`, `Artifacts`, `Blockers`, `Terminal Status`.
   Capture what the work taught you (skip if it taught nothing; do not
   manufacture one). Then run
   `harness task update <id> --status READY_FOR_REVIEW` for code, plus
   relevant regression checks. For a genuinely docs-only task, use `--docs-only`;
   record the gate level and command in task evidence. Executable, configuration,
   and test changes are not docs-only. This choice applies only to the task's
   declared scope, not unrelated dirty work or branch readiness. The gate refuses
   on failure. `--skip-verify` is for genuine emergencies; note any use in the task file.
   Run complete verification on the final revision before merge, preferably in CI.
6. When the user asks you to open a PR, the work is reviewed. Run it as one
   unit: gate each task to READY_FOR_REVIEW, `gh pr create`,
   `harness task done <id> --pr <URL>` for each task, commit the task
   files, push. Do not stop after `gh pr create`.

## Verification
- `make verify-fast`: ruff, Pyrefly, import-linter, backend + harness fast
  tests, svelte-check, `check`, `scrub`.
- `make verify-docs`: harness seam check, scrub, and harness tests for docs-only review.
- `make verify-full`: fast checks, slow Python tests, Vitest and Playwright.
  CI separately checks OpenAPI drift and Docker boot but excludes some browser
  tests; run those locally on the final revision too. Install browsers explicitly
  with `make setup-browsers`. A task review gate is not a merge gate.

## Doc triggers (`harness.toml`)
When your diff touches certain paths:
- **auto**: CI regenerates. Do nothing.
- **gated**: draft an ADR in `docs/adr/`. A human merges it with the code.
- **spec**: STOP. The diff touches a reserved seam
  (`docs/extension-seams.md`). It needs an accepted ADR and human review
  before you continue. Do not merge code in this tier without one.
