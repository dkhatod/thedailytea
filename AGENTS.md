---
governs: Makefile harness/harness.toml scripts/check_sizes.py
verified: 2026-12-20
---

# The Daily Tea — personal newspapers from reader-chosen sources

Own the outcome. Raise quality, not scope. Keep a rule only if it improves a decision
or prevents a failure.

## Load only what the change needs
- Start at the caller. Read the [task map](docs/README.md#start-by-task), then the
  governing contract, then today's behavior at its consumer.
- Before editing `backend/` or `frontend/`, read that directory's `AGENTS.md`.
- Search: `make search TERM=<pattern>` (refuses exit 2 instead of a false empty result).
- Contract changes: `harness/harness.toml` tiers — `auto` regenerates, `gated` needs
  review and an ADR, **stop** on `spec` ([extension seams](docs/extension-seams.md)).
- Standard: [docs/harness/README.md](docs/harness/README.md). Lane logs:
  `evidence/worklogs/lanes/<lane>.md` ([WORKLOG](docs/harness/WORKLOG.md)); never commit
  other notes. Tools/feedback: [harness guide](harness/README.md).

## Decide and build
- Own diagnosis, bounded fixes, independent checks and current docs; small reversible
  fixes beat rework.
- Ask early when intent, docs and behavior disagree (facts first; a concrete fork).
  Wait for approval before changing intent, public contracts, scope, dependencies,
  security policy, money or anything irreversible; silence is never approval.
- Owner unavailable: choose the most reversible in-scope option and mark durable
  assumptions **Provisional** in [decisions](docs/decisions.md).
- One owner per fact; search before adding; typed narrow interfaces, existing seams,
  no speculative framework or mutable globals.
- Split before growing a module; `make check-sizes` enforces budgets; never raise a
  ceiling or compress code to pass.
- A setting changes a perceptible outcome, has a good default and takes one sentence.
  Hot paths: compare before/after; preserve keyboard, focus, contrast, reduced motion
  and failure recovery.

## Non-negotiable contracts
- Every repository query takes `user_id`. Foreign resource → 404, not 403.
- `editions` and `item_versions` are append-only. Never update either.
- Plugins import only the SDK. No internal services or DB. Network via `ctx.http`.
- Browser → SvelteKit → internal FastAPI. Never log secrets or item content.
- Reasons are `{kind, code, params}`, never prose. Reject unreasoned rankings.

## Composition and visual work
- [ADR 0121](docs/adr/0121-the-page-negotiates-with-its-material.md): material offers,
  layout asks, one negotiation chooses by measured fit; if nothing fits, change
  layout, never force material ([the one law](docs/composition-engine.md#the-one-law)).
- Choices are data, procedures code; designer values live in style rows and every
  choice names its knob in a structured reason.
- A form, negotiation or style mechanism needs two proofs: change data alone changes
  the paper; another desk or source uses it with data alone.
- A defect seen twice signals a missing foundation: record an ADR before a third fix.
- Judge in the real reader at 100% beside a world-class reference; fix and render
  until the page rewards attention.

## Prove and maintain
- Mechanical edit: check the result. Behavior: show it fail before and pass after on
  the same input; inspect emitted output independently.
- Check the nearest unaffected neighbor; require independent evidence to discard a
  misleading match.
- Update the authoritative doc when a guarantee, interface or owner changes; link,
  never duplicate; expired material never overrides contracts.
- Checks: `make verify-changed BASE=<sha>` ([the standard](docs/harness/HEAD.md));
  merge question `make verdict`; never weaken assertions, widen ignores or move
  baselines. Query the [test-visibility lake](docs/testing-visibility.md) before
  rerunning suites.
- Claim shared-checkout files with `make lanes CLAIM="a.py" LANE=<name>`
  ([lanes](docs/lanes.md)); report friction with
  `make friction OBS='obstacle → cost → fix'` — agents file only, never read the inbox.
