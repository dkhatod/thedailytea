# AGENTS.md — The Daily Tea

A newspaper-style aggregator.
Design: `docs/ARCHITECTURE.md`. Its §1 ranks the principles: Finite,
Transparent, User-configured, Fail small, Self-hostable, Extensible, Lean.
Use that order to settle tradeoffs.

Harness CLI: `uv run harness/bin/harness.py <cmd>` (written `harness` below).
Run `--help` or read `harness/README.md` when you need detail. Do not guess flags.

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

## Production code and delegation
- Production-quality code is an acceptance requirement, not later cleanup.
- Before extending a module, inspect its responsibilities and callers. Do not
  keep adding unrelated concerns to an oversized file. Split by responsibility,
  not arbitrary line counts or a replacement monolith in a utility file.
- Keep state ownership explicit and interfaces narrow and typed. Reuse existing
  code and native platform features; do not add speculative abstractions,
  global mutable state, dependencies or generic frameworks to make a split.
- Prefer the same live implementation subagent for related stages to reuse
  context; use a fresh agent for independent review, not every small step.
- Every implementation subagent brief must name module boundaries, state and
  lifetime constraints, and behavioral verification. Preserve the product's
  interaction and appearance contracts during structural changes.
- Review the actual diff for cohesion, coupling and maintainability as well as
  correctness. Green tests or a lower line count alone do not establish
  production readiness; oversized multi-responsibility modules block acceptance.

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
   `harness task update <id> --status READY_FOR_REVIEW --full`.
   It runs the gate and refuses on failure. `--skip-verify` is for genuine
   emergencies; note any use in the task file.
6. When the user asks you to open a PR, the work is reviewed. Run it as one
   unit: gate each task to READY_FOR_REVIEW, `gh pr create`,
   `harness task done <id> --pr <URL>` for each task, commit the task
   files, push. Do not stop after `gh pr create`.

## Verification
- `make verify-fast`: ruff, Pyrefly, import-linter, backend + harness fast
  tests, svelte-check, `check`, `scrub`.
- `make verify-full`: adds Vitest, Playwright, OpenAPI drift, Docker boot.
  `fast` is the floor; `full` is the proof.

## Doc triggers (`harness.toml`)
When your diff touches certain paths:
- **auto**: CI regenerates. Do nothing.
- **gated**: draft an ADR in `docs/adr/`. A human merges it with the code.
- **spec**: STOP. The diff touches a reserved seam
  (`docs/extension-seams.md`). It needs an accepted ADR and human review
  before you continue. Do not merge code in this tier without one.

## Multi-agent routing (brl-subagent)

Goal: minimize total cost per verified task, not cost per individual model call.

- Default: work directly. Delegate only if a separate context or parallel investigation is valuable.
- Small and obvious changes: implement without a plan or subagent.
- Targeted lookup: delegate to `luna-scout` / `scout` template.
- Complex read-only analysis: delegate to `terra-scout` / `investigate` template.
- Implementation: delegate one bounded task to `terra-implementer` / `implement` template. Only one writer in a shared checkout; use separate worktrees for independent writers.
- Critical architectural decisions or high-risk review: use Sol / `sol-reviewer` / `review` template. Do not review every trivial diff.
- Prefer one concise follow-up to a *running* child via `steer_subagent` over launching another child. Completed `brl-subagent` child sessions are not documented as resumable; use a small current subsystem handoff instead.
- Keep task prompts self-contained: goal, scope, acceptance, critical context, output expected.
- After scouting, synthesize only durable project invariants in `docs/agent-context/<subsystem>.md`; do not dump raw transcripts.
- Refresh stored findings if the related files changed; never treat cached findings as proof of current code behavior.
- Default to `background: false` for short probes whose result is immediately required. Avoid automatic fan-out for dependent tasks.
- Avoid redundant nested agents, giant grep outputs, unnecessary full test suites, or repeated planning.
- Escalate after architectural disagreement, a security/concurrency concern, or repeated failed attempts—not ordinary lint/test fixes.
- Before declaring done: verify acceptance criteria, show tests actually run, and report remaining risks.
