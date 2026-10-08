---
id: TASK-0003
title: "harness: make rules and seams actually govern agent behavior"
owner: ""
branch: ""
status: NOT_STARTED
subproject: "tooling"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-08"
updated: "2026-10-08"
---

## Goal

Close the gap between what the harness *says* and what it *enforces*. Today the
memory system is pull-based: a rule reaches an agent only if the agent chooses
to run `harness recall`. `AGENTS.md` calls that a requirement, but nothing
checks it — and Law 5 of `AGENTS.md` says a guide is not proof.

"Done" means: touching a `seam_warn` path without a recall fails a gate, and
the CI workflows described in `docs/testing-and-deployment.md` §1 exist.

## Non-goals

- Implementing feature steps 10+ of `PLAN-foundation.md`. This task is tooling.
- Changing the promotion policy to allow agents to self-promote rules. That is
  a deliberate human-in-the-loop design (`AGENTS.md`: promotion is weekly, by
  one designated person). It stays.
- Authoring a rule for each of the notes below. Notes are inputs; rules are
  promoted deliberately.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Findings (verified by reading `harness/bin/harness`, 778 lines)

The harness has exactly **one** mechanism that can change agent behavior:
`recall` prints text that lands in an agent's context. Everything else is
either a record (`capture`, `promote`) or an advisory print (`check`).

| Note | Mechanism today | Gap |
|---|---|---|
| Auto-create rules | `promote accept`, human-only | Working as designed; see Non-goals |
| Git workflows | none | No `.github/` dir exists at all |
| Codebase organization | `domain_paths` maps paths→domains; `warn_paths` warns | Advisory, opt-in, **fails silently if a prefix matches nothing** |
| Library tradeoffs | none | Prompt-level instruction only |

Specific defects found:

1. **`check` never blocks.** It prints seam warnings to stderr and exits 0.
   It is wired into nothing — not the Makefile, not a git hook.
2. **`promote accept` only promotes `type == "lesson"`.** `_candidates()`
   filters out `failure` and `success` captures. Those are recallable for 14
   days (`recall` injects them as `INBOX` candidates) but can never become a
   durable rule. This asymmetry is undocumented.
3. **`harness/memory/promoted.json` does not exist.** Declared in
   `harness.toml` line 9. `_load_promoted()` tolerates its absence, so this is
   latent rather than broken — but the first `promote accept` will create it
   untracked.
4. **`stale_rule_days = 90`** will flag any rule not cited in 90 days,
   regardless of whether it is permanently true (RULE-003 is). Tuning issue.
5. **`source_refs` may be empty.** `promote accept` prints a note and proceeds,
   producing a rule with no evidence trail.

## Plan

### Part A — make recall non-optional (the decided direction)
1. Add `--fail-on-seam` (or equivalent) to `harness check` so a seam touch with
   no recall cited exits non-zero.
2. Record the recall in a durable place the gate can read: a
   `harness-local/` marker file, or a `## Recall` section in the task file.
   Decide which; the task file is committed, `harness-local/` is not.
3. Call `harness check` from `make verify-fast` (and therefore from the
   `harness task update --status READY_FOR_REVIEW` gate, which already runs it).
4. Test: touching `backend/app/plugins/` without a recall fails; with a recall
   passes.

### Part B — CI workflows
5. Create `.github/workflows/verify.yml`: `ruff`, `pyrefly`, `import-linter`,
   `pytest`, `svelte-check`, Vitest, Playwright (per `docs/testing-and-deployment.md`
   §1) — with a Postgres **service container**, never SQLite.
6. Add the Docker build-and-boot check asserting `/readyz`.
7. Add the OpenAPI/client drift check (blocked until `openapi.json` exists).

### Part C — close the small defects
8. Document (or fix) the `lesson`-only promotion filter.
9. Commit `harness/memory/promoted.json` once it exists, or document why not.
10. Make `domain_paths` a validated table: fail or warn when a prefix matches
    no existing path, instead of silently suggesting nothing.
11. Reconsider `stale_rule_days`, or add a `permanent: true` field to rules
    that should never be considered stale.

## Progress
- 2026-10-08: Task created from four dev notes. Analysis above is from reading
  the harness source, not from documentation, which does not describe these
  behaviors. Direction for Part A decided: wire `check` into the gate.

## Artifacts
- none yet

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: file_exists
  path: .github/workflows/verify.yml
- kind: criterion_met
  criterion: touching a seam_warn path without a recall fails a gate
  evidence: <command output>

## Blockers
- none

## Terminal Status
- **Current state:** NOT_STARTED. Four notes captured; direction for the
  enforcement half decided.
- **Next action:** Part A step 1 — decide where the recall marker lives.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
