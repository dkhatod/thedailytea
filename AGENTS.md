# AGENTS.md — The Daily Tea

You are an AI coding agent working on **The Daily Tea**: a finite, transparent,
user-configured, self-hostable newspaper-style aggregator.

Read `docs/ARCHITECTURE.md` for the full system design. Read `harness/README.md`
for the harness command contract. Do not guess at conventions those files define.

## Core principles (priority order)

Finite, Transparent, User-configured, Fail small, Self-hostable/no lock-in,
Extensible without rewrites, Lean — in priority order. Full text:
`docs/ARCHITECTURE.md` §1 (Purpose and principles).

## The 6 Laws of Agentic Engineering
1. **Code > Prompting.** If a task is deterministic (sort, filter, parse,
   calculate), write code. The LLM reasons; code executes
2. **Junior-dev model.** You are fast but careless. Prove your work with tests and linter.
3. **Subtractive context.** Bigger context = context rot. Do not ask for file
   dumps. Use `grep`/`read_file` to pull exactly what you need.
4. **Externalize state.** Chat history is volatile. Durable state lives in Git
   and `harness/tasks/`. Update your task file's terminal status before stopping
5. **Be proactive, communicate effectively.** Ask clarifying questions. Use
   ASD-STE100 as a guide for responses. Short sentences, active voice, consistent
   terminology. Relax vocabulary rules when they make explanations awkward.
   Preserve technical precision and uncertainty. Discuss design and tradeoffs.
6. **Keep code modular & maintainable**; aim for "production holy grail" repo

## Hard invariants

Each invariant names the file that owns it. When a file and this list disagree,
the file wins.

- **Repo scoping.** Every repository query takes a `user_id`. No unscoped
  reads. Another user's resource returns 404, not 403.
  Owner: `docs/data-model.md` (Invariants), `docs/auth-and-api.md` (API
  conventions).
- **Immutability.** Never `UPDATE` `editions` or `item_versions`. Append-only.
  Owner: `docs/data-model.md` (Invariants).
- **Plugin boundary.** Plugins import only the plugin SDK. No services, no
  repositories, no direct DB. Network only via `ctx.http`.
  Owner: `docs/plugins.md` (Installation and trust).
- **Structured reasons.** Reasons are `{kind, code, params}`. Never prose. A
  ranker that returns an item without a reason is rejected.
  Owner: `docs/composition.md` (Ranker interface, Reason codes).
- **FastAPI internal.** The browser talks only to SvelteKit. FastAPI is on
  the internal network only.
  Owner: `docs/ARCHITECTURE.md` (System overview),
  `docs/auth-and-api.md` (SvelteKit side).
- **No secret/content logging.** Never log secrets or item content.
  Owner: `docs/testing-and-deployment.md` (Observability).

## Memory: rules and captures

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

CI runs the fast gates plus a Playwright **smoke** subset on every PR, and the
full CI-eligible e2e suite nightly and on `main`. It is a backstop, not the
proof: the local `make verify-full` above is what shows a change is right, and
the e2e suite you should trust is the one you just ran.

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
- A green Chromium or WebKit run is **not** Firefox evidence. Playwright
  Firefox cannot launch in this environment (Firefox 157 exits with
  `Could not find profile folder`). Ask for a manual Firefox check and say so.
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
When your diff touches certain paths, act on the tier:
- **auto** — CI regenerates (OpenAPI client, migration digest). Do nothing manual.
- **gated** — draft an ADR in `docs/adr/`; a human merges it alongside the code.
- **spec** — stop. Touches a reserved seam in `docs/extension-seams.md`.
  Requires an ADR plus human review before you continue. Do not merge code in
  this tier without an accepted ADR.

## Task lifecycle
- One task = one branch = one file in `harness/tasks/active/`. IDs are
  `TASK-<initials><NNNN>` (e.g. `TASK-DK0001`), derived from your git
  `user.name`; set it, or `task new` refuses. Legacy `TASK-NNNN` files stay
  valid and are not renamed.
- Define before you build. `task new` writes a `## Definition` section; the
  agent fills it at creation, before Plan, and does not start work until it
  answers all five: what a top professional in this field would do here that
  the requester is not asking for; the rawest material to work from (spec
  sections, invariants, a failing repro, real data — not a digest or summary
  of them); the specific methods and tools to use; what, other than the agent
  or the requester, would show the result is right; and the request restated
  to ask for exactly that. A task file without a Definition is a request, not
  a task.
- Statuses: NOT_STARTED, IN_PROGRESS, BLOCKED, READY_FOR_REVIEW, DONE (set only
  by `task done`).
- Fill `Claims`, `Artifacts`, `Blockers`, and `Terminal Status` before setting
  READY_FOR_REVIEW.
- Capture before review. Before setting READY_FOR_REVIEW, run `harness capture`
  for every failure, lesson, and success the work produced (Memory: rules and
  captures). The inbox is personal and gitignored, so this is not for
  reviewers; it feeds the weekly digest and promotion. A task whose session
  learned nothing needs no capture — do not manufacture one.
- When the user asks you to open a PR, that is their signal the work has been
  reviewed. Run the whole flow as one unit — do not stop at `gh pr create`
  with the task left open:
  1. Gate each task in the branch to READY_FOR_REVIEW if it isn't already
     (`harness task update <id> --status READY_FOR_REVIEW`).
  2. `gh pr create ...` — note the PR URL.
  3. `harness task done <id> --pr <URL>` for each task: moves the file to
     `harness/tasks/done/`, sets `status: DONE`, records the PR link.
  4. Commit the task files and push, so the PR carries the close.

  The reviewer never touches the task file. If review sends it back,
  `task update <id> --status IN_PROGRESS` moves it back to `active/` and the
  cycle repeats.
