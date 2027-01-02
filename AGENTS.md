---
governs: Makefile harness/harness.toml scripts/check_sizes.py
verified: 2027-01-02
---

# Instructions for The Daily Tea

Read [CONTRIBUTING.md](CONTRIBUTING.md) before a PR. Build the newspaper you want to read: ambitious, extensive, dynamic, modular; raise quality, not scope. These rules cover lines you add or change; older code is not a model to copy.

## Commands

- `make setup` installs tooling and databases ([development setup](docs/development-setup.md)); `make dev-api`, `make dev-web` and `make dev-worker` run the app.
- `make verify-changed BASE=<sha>` is the scoped check; exit `2` is NOT MEASURED, never a pass. The merge gate is `make verdict`; `make prepush [BASE=<sha>]` is the local pre-PR/pre-push route (the floor with read-only pins), and `make land-check [BASE=<sha>]` is the CI/lander floor. [Tooling](docs/tooling.md) owns check commands.
- `make search TERM=<pattern>` finds where a string appears; it refuses exit 2 rather than return a false empty result.
- `make check-sizes` enforces module size budgets (700 Python, 1900 `frontend/src` Svelte); split by responsibility, never raise a ceiling or compress code to pass. A justified raise within the ceiling goes through `uv run python scripts/size_pins.py --write --why '<reason>'`, which records the reason in `scripts/size_debt_reasons.json`; see [size budgets](docs/tooling.md#size-budgets-and-justified-raises).

## Where to read

Read the directory `AGENTS.md` first; the [task map](docs/README.md#start-by-task) routes the rest.

| Area | Start here |
|---|---|
| Architecture, data, API | [ARCHITECTURE](docs/ARCHITECTURE.md), [data model](docs/data-model.md), [auth and API](docs/auth-and-api.md), [API errors](docs/api-errors.md) |
| Composition and art | [composition engine](docs/composition-engine.md) |
| Plugins, reader, terms | [plugins](docs/plugins.md), [reader](docs/reader.md), [terminology](docs/terminology.md) |
| Tools and feedback | [tooling](docs/tooling.md), [harness guide](harness/README.md) |

## Non-negotiable contracts

- Every repository query takes `user_id`; another reader's resource returns 404, not 403.
- `editions` and `item_versions` are append-only; never update either. Corrections append a version or a new edition.
- Plugins import only the SDK (`thedailytea_sdk.sdk`); no internal services or database; network via `ctx.http`.
- Browser → SvelteKit → internal FastAPI. Never log secrets or item content; no private paths in docs or code.
- Reasons are `{kind, code, params}`, never prose; every ranking, choice or refusal states its reason.
- Owner unavailable: choose the most reversible in-scope option and note the durable assumption in its owning live doc. Silence is never approval for intent, contracts, scope, dependencies, security or money.

## Composition and visual work

- Material offers, layout asks, one negotiation chooses by measured fit; if nothing fits, change layout, never force material ([the one law](docs/composition-engine.md#the-one-law)).
- Choices are data, procedures code; designer values live in style rows and every choice names its knob in a structured reason.
- A form, negotiation or style mechanism needs two proofs: change data alone changes the paper; another desk or source uses it with data alone.
- Judge in the real reader at 100% beside a world-class reference; fix and render until the page rewards attention.

## Prove and maintain

- For behavior, show it fail before and pass after on the same input. Inspect emitted output independently; check the nearest unaffected neighbor.
- Never weaken assertions, widen ignores, move baselines or delete a test to pass. A returning defect class calls for a design fix.
- Claim a path, symbol or command; update the owning doc when a guarantee or owner changes; link, never duplicate.
- Keep one problem per PR; UI changes need real before/after screenshots, performance changes before/after numbers. The PR description and summary are the contributor's, not an AI's: [CONTRIBUTING.md](CONTRIBUTING.md#pull-request-description).
