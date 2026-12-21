# The repo tree as a context layer

The path is the first context a reader has. The convention is **`path = <layer>/<role>`**: walk
the path from the repository root and each segment says which layer the code is in and which role
it plays there (an engine stage, a gate, a probe, a registry row). A directory that carries a
`CONTEXT.md` beside it states what that path means in the sections of
`docs/agent-context/TEMPLATE.md`.

A `CONTEXT.md` **points at** the doc that governs its directory — where that doc's frontmatter carries
`governs:` and `verified:` the pointer relies on it, and where it does not, `scripts/check_doc_freshness.py`
reports the doc unverified (several rows below name a governing doc with no such frontmatter
today) — and at the enforceable config — `pyproject.toml` import-linter contracts, `harness/harness.toml`
seams and doc triggers, `scripts/check_sizes.py` scopes — and never restates a rule those files own. One
owner per fact: the config is the rule, the doc is the contract, `CONTEXT.md` is the route between a path
and them. What a `CONTEXT.md` may state is the rule in
the context rule: a claim a mechanical
gate pins (paths, headings, the deny list, targets) or a pointer to the owner of the fact (a module
constant, `pyproject.toml` `[tool.importlinter]`, `harness/harness.toml`,
`scripts/fetch_core_models.py::MODELS`, the test file) — no prose claim about a boundary, tunable, hash
or test unless the gate pins it. Name paths repo-relative in backticks (a file like `backend/app/curated/contracts/common.py::Reason`
or a target like `Makefile::verify-docs`); a bare filename is read as a sibling of the context file (or at
the repository root when it is there), and a token containing a slash is always a repository path from
the root, so a shorthanded directory fails until it is spelled out. `scripts/tests/test_agent_context_layers.py`
holds the headings, the paths, the deny list of root-owned rules over every `CONTEXT.md` and this index,
and the table below.

## Layers

| Layer | Context file | Governing doc | What it owns |
|---|---|---|---|
| `backend/app/curated/` | `backend/app/curated/CONTEXT.md` | `docs/composition-engine-decisions.md`, `docs/art-direction.md`, `docs/composition-engine.md` | the editorial engine's stages, style data, one `Refusal` type |
| `backend/app/curated/contracts/` | `backend/app/curated/contracts/CONTEXT.md` | `docs/composition-engine.md` | the shared shapes every curated stage reads; contract changes update the contract doc |
| `backend/app/curated/facts/` | `backend/app/curated/facts/CONTEXT.md` | `docs/composition-engine.md` | reading one stored item into the contracts (`backend/app/curated/facts/build.py::build_facts`) |
| `backend/app/curated/flow/` | `backend/app/curated/flow/CONTEXT.md` | `docs/composition-engine.md` | pouring pages from the editorial plan (`backend/app/curated/flow/book.py::compose`) |
| `backend/app/core/` | `backend/app/core/CONTEXT.md` | `docs/ARCHITECTURE.md`, `docs/extension-seams.md`, `backend/app/core/models/README.md` | pure helpers, preference rules, the ONNX picture models |
| `backend/app/services/` | `backend/app/services/CONTEXT.md` | `docs/ARCHITECTURE.md`, `docs/user-flows.md` | orchestration, job stages, the persistence boundary |
| `backend/app/repositories/` | `backend/app/repositories/CONTEXT.md` | `docs/data-model.md`, `docs/schema.md` | the only SQL in the app; the scoping and immutability rules are `AGENTS.md`'s |
| `scripts/` | `scripts/CONTEXT.md` | `harness/scripts.toml`, `docs/README.md` | gates, views and probes; the three-state exit |
| `harness/` | `harness/CONTEXT.md` | `harness/README.md`, `harness/scripts.toml` | imported primitives and the fact registries |
| `docs/` | `docs/CONTEXT.md` | `docs/README.md` | product intent and contracts |

## Composition cards

Six boundaries in the composition engine and its landing path, each a short card with the same fields: question it answers, entry point, consumes / produces, never owns, targeted verification, verified ref. Read the card, then the owner path it points at.

- [Facts and contracts](composition-facts-contracts.md)
- [Claim assignment and routing](composition-assignment.md)
- [Final coverage and More](composition-coverage.md)
- [Pages, folios and pacing](composition-pages-pacing.md)
- [Style rows and negotiation](composition-style-negotiation.md)
- [Landing and derived pins](composition-landing.md)

## How a new directory gets a context file

1. Copy the shape of `docs/agent-context/TEMPLATE.md` to `CONTEXT.md` in the directory; keep its
   headings and the two lines under the title.
2. Fill each section with durable facts verified against today's code: the path's layer and role,
   the one contract, the flow in about five lines, the command that proves it, the risk to recheck.
3. Point at the governing doc — and, when its frontmatter has no `governs:`/`verified:`, say the page
   is unverified — and at the enforceable config; do not copy a rule from `AGENTS.md`,
   `backend/AGENTS.md`, `pyproject.toml` or `harness/harness.toml`, and state a boundary, tunable,
   hash or test claim only as a pointer to its owner (the context rule).
4. Write every repository path you name repo-relative in backticks, or as a bare filename that is a
   sibling of the context file.
5. Add a row to `## Layers` above, then run `uv run pytest scripts/tests/test_agent_context_layers.py -q`
   and `make verify-docs BASE=<integration-ref>`.

## Deferred until later lanes

- split `backend/app/services/` by domain (the curated split landed in repo-scaffolding-2).
