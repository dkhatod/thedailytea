# Documentation

| | |
|---|---|
| **Status** | Index. Start here if you do not know which file to read. |
| **Audience** | New contributors, reviewers, AI agents. |

Do not read these cover to cover. Each file states its own "Source of truth
for:" line at the top. When two files disagree, the one that owns the topic
wins, and the other is drift — fix it.

## Read in this order

The first four explain the system. The rest are reference.

| # | File | Source of truth for |
|---|---|---|
| 1 | [`ARCHITECTURE.md`](ARCHITECTURE.md) | Purpose, principles, glossary, the shape of the system |
| 2 | [`data-model.md`](data-model.md) | Invariants, relationships in prose, retention rules |
| 3 | [`schema.md`](schema.md) | The DDL and the ER diagram |
| 4 | [`plugins.md`](plugins.md) | Plugin manifest, SDK, fetch layer, trust model |
| 5 | [`composition.md`](composition.md) | Composer pipeline, ranker interface, reason codes |

## Reference

| File | Source of truth for |
|---|---|
| [`auth-and-api.md`](auth-and-api.md) | Auth flow, roles, API conventions, endpoints, instance config |
| [`layout-and-rendering.md`](layout-and-rendering.md) | Layout JSON schema, renderer registry, print, sharing |
| [`paper-page-design.md`](paper-page-design.md) | Page shape: columns, hierarchy, media panels |
| [`page-contract.md`](page-contract.md) | The page contract the composer must hold: invariants, reason codes |
| [`composer-design.md`](composer-design.md) | Composer engine internals: stages, pagination, pointer resolution |
| [`reader-rebuild-design.md`](reader-rebuild-design.md) | Reader rebuild: model, camera, gestures, state machine |
| [`uncropped-paper-design.md`](uncropped-paper-design.md) | Measured, uncropped paper placements (ADR-0016) |
| [`user-flows.md`](user-flows.md) | End-to-end interaction sequences |
| [`onboarding.md`](onboarding.md) | Guided onboarding, catalog, first-edition flow |
| [`connect-spotify.md`](connect-spotify.md) | Setting up Connect Spotify (planned, ADR-0111): the Spotify app, its settings, local development on `127.0.0.1` |
| [`extension-seams.md`](extension-seams.md) | Every reserved seam, the retention registry, the core/features split |
| [`testing-and-deployment.md`](testing-and-deployment.md) | CI gates, test strategy, deployment, observability |
| [`decisions.md`](decisions.md) | Why each choice was made. Short entries. Read when something seems odd. |
| [`KNOWN-ISSUES.md`](KNOWN-ISSUES.md) | Diagnosed problems and their resolutions |

## The paper overhaul (current)

| File | Source of truth for |
|---|---|
| [`paper-north-star.md`](paper-north-star.md) | The feel: the promise, six beats, seven principles, creative acceptance |
| [`paper-task-plan.md`](paper-task-plan.md) | The task ladder and every handoff, evidence first |
| [`handoffs/`](handoffs/) | One self-contained file per agent task, plus the manager and visual-review process |
| [`paper-pages.md`](paper-pages.md) | Page vocabulary, settings as constraints, the break-up catalogue |
| [`paper-stance-build.md`](paper-stance-build.md) | The six passes, the banker catalogue, the traps |
| [`paper-engine.md`](paper-engine.md) | The critic and the board: how design became measurable |
| [`composer-replacement-plan.md`](composer-replacement-plan.md) | Four hypotheses, the evidence that chooses one, the boundary |
| [`baseline-provenance.md`](baseline-provenance.md) | What a comparison may claim: A, B, A′ and the record every one carries |
| [`workbench-reuse.md`](workbench-reuse.md) | What to reuse from the workbench, and what not to copy |
| [`studies/index.html`](studies/index.html) | The labelled visual reference set, owner-aligned first |

## Architecture decision records

Long-form records for **gated** and **spec** doc triggers live in
[`adr/`](adr/). `adr/TEMPLATE.md` is the starting point. The short table in
`decisions.md` records *what* was decided; an ADR records the debate.

`decisions.md` numbers and ADR numbers are independent. An ADR does not need to
match a row in the decisions table.

## Conventions

- **One topic, one owner.** Each file names the topics it owns in its header.
  Do not restate another file's topic; link to it.
- **Docs are data.** The `harness` tooling, `scripts/check_scaffold.py` and CI
  read some of these files. Changing a table's shape can break a check.
- **Never commit secrets.** Credentials belong in `.env`, which is gitignored.
  Example values in docs must be obviously fake.
