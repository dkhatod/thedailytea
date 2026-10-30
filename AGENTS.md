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
5. **Ask and discuss.** Ask clarifying questions. More than one plausible
   design, or a moved seam, means writing the options and their tradeoffs in
   the task file and putting the choice to the owner before you build; one
   option is not a discussion. Use short sentences, active voice, and consistent
   terms (ASD-STE100 as a guide). Keep technical precision and state uncertainty.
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
- **Snappiness comes from architecture, not micro-optimisation.** Give each piece
  of async state one owner (the read, the reader's unconfirmed intent, and the
  ordering between them). Split ownership is where a stale read wins. Measure the
  work one interaction causes before optimising it, and treat a regression in
  responsiveness as a bug with evidence, not taste.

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
- **Give the user power, not only permission.** Every choice the composer or the
  reader could reasonably want differently is a setting: paper length, density,
  freshness, filler, arrangement. Each ships with a default that needs no setup,
  is discoverable, and is reversible. Where the system decides, the reader can
  see that it decided and change the rule.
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

Rule IDs are a monotonic global counter. Gaps are expected. Do not infer order,
age, or grouping from the number.

### Context and memory protocol
Before non-trivial work, `harness recall` the relevant domain. While working,
`harness capture` every failure, lesson, and success (also required before
READY_FOR_REVIEW — see Task lifecycle). When a recalled capture actually helped,
record it with `harness use <capture-id>` — usage is the promotion
signal, and the command is printed under each candidate in `recall` output.
Command contract for all three: `harness/README.md`.

Memory promotion is done weekly by one designated person. Use the stable IDs
printed by `harness promote list`. Preview `promote accept <capture-id>` with
`--dry-run`, explicit rule wording, rationale, scope, and source references;
accept only the human-approved draft. Use `promote amend <rule-id>` for later
editorial corrections. Do not edit `harness/memory/rules/` directly.

Write one learning per capture. For a proven lesson, put the condition and
recommended action in `summary`; put the incident, demonstrated cause, fix,
and verification evidence in `resolution`. An unresolved failure needs no
invented cause. Choose the domain where the next agent needs the advice and
reuse `issue:<slug>` only for the same known issue. Full wording and legacy-ID
contract: `harness/README.md` (Capture quality and Capture identity).

## Verification and gates

``` bash
make verify-fast   # ruff, Pyrefly, import-linter, backend + harness fast tests, svelte-check
make verify-docs   # harness seam check, scrub, and harness tests (docs-only review)
make verify-full   # adds Vitest, Playwright, OpenAPI drift check, Docker boot
```

`harness task update <id> --status READY_FOR_REVIEW` **runs `make verify-fast`
automatically** and refuses the transition on failure. Use `--skip-verify` only
in genuine emergencies; note it in the task file if you do.

Before setting READY_FOR_REVIEW, confirm the implementation against the full
suite: run `make verify-full` yourself, or pass `--full` to `task update`
so the gate runs it for you. `fast` is the hard floor; `full` is the proof.

`harness check` scans your diff for changes to critical seams and prints
`recall` commands for the affected domains. It is advisory; it never blocks.
Wire it into your pre-commit hook.

CI runs the fast gates; it does not run Playwright (`.github/workflows/verify.yml`
has no e2e step), so the browser suites are yours to run. That makes e2e a local
proof, not a backstop: the suite you should trust is the one you just ran.
`make verify-full` is what shows a change is right.

## Browser support: build for Firefox too

Chromium is not the only renderer. Firefox re-rasterises scaled text on every
frame, so an animation that looks free in Chrome can jitter there.

- **A rung change on Gecko runs as per-sheet snapshots, not a live zoom.**
  Firefox re-rasterises scaled page content every frame, so the paper zooms
  choppily there. Every sheet carries `view-transition-name: sheet-<key>`
  (SheetGallery), so `changeGalleryScene` (commands/magazineScene.ts) captures
  each page where it is and Gecko morphs it into its gallery slot — the Chrome
  move, on images (420 ms out, 600 ms in). Chromium and WebKit keep the live
  camera transition. Under reduced motion every engine keeps the dissolve
  (240 ms) and drops the geometry. Do not tune the curve, do not add a gesture
  library, and do not chase per-sheet `will-change` — measured, it changes
  nothing. Two traps: View Transition pseudo-elements inherit from the document
  root, so set the beat there (`--vt-*` on `documentElement`), and only the
  scene that is still current may clear it — a stale cleanup otherwise strips
  the next fade's duration and it reads as no motion.
- Continuous gesture input updates the camera per frame in JS. It must not
  start a CSS transition under the finger.
- Prefer compositor-only properties (opacity, translate) over re-scaling live
  text. If a rung change must animate in Gecko, animate a cheap
  representation, not the whole desk.
- A green Chromium or WebKit run is **not** Firefox evidence. Gecko is runnable
  here: `npm run test:e2e:firefox` (sets `TDT_FIREFOX=1`). It needs one
  workaround — Firefox cannot create `~/Library/Application Support/Firefox` on
  this machine, so it exits with `Could not find profile folder`; the config
  points `CFFIXED_USER_HOME` at a directory we own and it launches. Firefox
  passes no verdict on motion by default — run the motion specs explicitly, and
  say which engine you actually ran.
- State the engine coverage in every motion claim (`harness recall --domain
  frontend`).

## Harness tooling map
- `harness/harness.toml` — config. Defines `seam_warn.warn_paths`,
  `doc_triggers`, and the `verify` gate commands.
- `harness/memory/rules/` — promoted rules (JSON).
- `harness/memory/promoted.json` — the set of inbox captures already promoted.
- `harness-local/` — gitignored, personal, ephemeral. Primary content: the
  daily capture inbox (JSONL, one file per UTC day). Optional `scratch/` and
  `cache/` are deletable at any time. See `harness/README.md`.
- `harness/tasks/active/` — current tasks. `TASK-<initials><NNNN>-<slug>.md`,
  namespaced per author so branches cannot mint the same ID.
- `harness/digests/` — weekly digests.
- `harness/corpus/` — replayable failure scenarios.
- `docs/adr/` — architecture decision records, destination for `gated` and
  `spec` doc triggers.

## Doc triggers (`harness.toml`)
When your diff touches certain paths:
- **auto**: CI regenerates. Do nothing.
- **gated**: draft an ADR in `docs/adr/`. A human merges it with the code.
- **spec**: STOP. The diff touches a reserved seam
  (`docs/extension-seams.md`). It needs an accepted ADR and human review
  before you continue. Do not merge code in this tier without one.
