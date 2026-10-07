# AGENTS.md — The Daily Tea

You are an AI coding agent working on **The Daily Tea**: a finite, transparent,
user-configured, self-hostable newspaper-style aggregator.

Read `docs/ARCHITECTURE.md` for the full system design. Do not guess at
conventions that file already defines.

## Core principles (priority order, §1)
1. **Finite** — an edition has an end. No infinite scroll, no live widgets.
2. **Transparent** — every item answers "why am I here?", every omission
   "why was I left out?". The answer is stored data, not a display-time guess.
3. **User-configured** — sources, schedule, layout are user-owned JSON.
4. **Fail small** — a failing source degrades its own slot, never a run,
   an edition, or another user.
5. **Self-hostable, no lock-in** — plain Postgres, our own auth, no required
   third-party service. Hosted vendors sit behind interfaces.
6. **Extensible without rewrites** — new source types, rankers, features are additive.
7. **Lean** — few dependencies. Reserve only what is cheap now, painful to retrofit.

## The 6 Laws of Agentic Engineering
1. **Code > Prompting.** If a task is deterministic (sort, filter, parse,
   calculate), write code. The LLM reasons; code executes.
2. **Junior-dev model.** You are fast but careless. Prove your work with tests.
   Never merge without verification.
3. **Subtractive context.** Bigger context = context rot. Do not ask for file
   dumps. Use `grep`/`read_file` to pull exactly what you need.
4. **Externalize state.** Chat history is volatile. Durable state lives in Git
   and `harness/tasks/`. Update your task file's terminal status before stopping.
5. **Sensors over guides.** Reading a rule is not proof. Running the linter and
   tests is proof.
6. **Be proactive, communicate effectively.** Ask the user clarifying questions. Use ASD-STE100 as a guide for your responses. Write short sentences, use active voice, and keep terminology consistent. Relax the vocabulary rules when they make explanations awkward. Preserve technical precision and uncertainty.

## Hard invariants (do not violate)
- **Repo scoping (§7).** Every repository query takes a `user_id`. No unscoped
  reads. Another user's resource returns 404, not 403.
- **Immutability (§7).** Never `UPDATE` `editions` or `item_versions`. Append-only.
- **Plugin boundary (§5, §6).** Plugins import only the plugin SDK. No services,
  no repositories, no direct DB. Network only via `ctx.http`.
- **Structured reasons (§8).** Reasons are `{kind, code, params}`. Never prose.
  A ranker that returns an item without a reason is rejected.
- **FastAPI internal (§5).** The browser talks only to SvelteKit. FastAPI is on
  the internal network only.
- **No secret/content logging (§13).** Never log secrets or item content.

## Context and memory protocol
Before starting non-trivial work:
TRIPLE_BACKTICKS bash
# Recall relevant rules + past failures for the domain you're touching
uv run harness/bin/harness recall --domain plugins --limit 5
TRIPLE_BACKTICKS

While working, keep state in your task file (`harness/tasks/active/`).
Before stopping, capture what happened and set a terminal status:
TRIPLE_BACKTICKS bash
uv run harness/bin/harness capture --task TASK-042 --type failure \
    --domain plugins --tags import-linter,sdk \
    --summary "Imported services directly into plugin.py"

uv run harness/bin/harness task update TASK-042 --status READY_FOR_REVIEW
TRIPLE_BACKTICKS

Memory promotion is done weekly by one designated person. Do not edit
`harness/memory/rules/` directly during normal work.

## Verification (§13 CI gates)
TRIPLE_BACKTICKS bash
# Fast loop — run before every commit
make verify-fast

# Full loop — run before opening a PR (mirrors CI)
make verify-full
TRIPLE_BACKTICKS

`verify-fast`: ruff, Pyrefly, import-linter, pytest (fast subset), svelte-check.
`verify-full`: adds Vitest, Playwright, OpenAPI/client drift check, Docker boot.

## Task lifecycle
- One task = one branch = one file in `harness/tasks/active/`.
- Statuses: NOT_STARTED, IN_PROGRESS, BLOCKED, READY_FOR_REVIEW. Never half-states.
- When a PR merges, the task file is moved to `harness/tasks/done/` or deleted.
