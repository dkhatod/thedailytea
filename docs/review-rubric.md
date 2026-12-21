---
governs: backend/app/curated/ pyproject.toml harness/harness.toml scripts/check_sizes.py
verified: 2026-12-20
---

# Review rubric — performance, extensibility, reach, scaffolding

**TL;DR:** the four questions a review asks beyond *did it break?* — performance, extensibility, reach and scaffolding — each pointing at its mechanical gate while the semantic call stays human.

A lane's checks answer *did it break?*; this rubric answers *will the next change be cheaper?*
Run it in the lane's own check and in review. The mechanical gates are pointers, never copies:
`pyproject.toml` `[tool.importlinter]` (dependency contracts), `harness/harness.toml` (seam checks
and doc triggers), `scripts/check_sizes.py` (size ceilings, named debt), `scripts/concepts.py`
(the concept ledger and `--families` / `--families-py` UNHOMED reports),
`backend/tests/test_curated_naming.py` (placement ratchets) and `scripts/static_delta.py` (lint and
type delta). The human keeps the semantic call: an automated green is not a quality judgement.

## The four axes

Each axis has one question, the tool that answers it, and a red and a green example. Ask the
question of the diff, not of the whole repo; a red answer is a review comment with an owner, not a
score.

| axis | question | tool or owner | red | green |
|---|---|---|---|---|
| **Performance** | Does a representative interaction stay inside its pinned budget, and is the change to a hot path measured, not guessed? | `make engine-ab`, the edition pin in `backend/tests/test_curated_variety.py`, `scripts/check_sizes.py` for size, `harness/harness.toml` capacity rungs | a new loop over every page in `backend/app/curated/flow/` with no measurement, or a warm edition p50 that regresses with no named reason | a speed change carries before/after seconds on the same input and the test that reds on a fall |
| **Extensibility** | Can a second desk, source or style be added with data alone, without a new Python file or a changed contract shape? | scenario below; `uv run pytest backend/tests/test_curated_naming.py`, `uv run lint-imports`, `docs/composition-engine.md` | a new desk needs edits in `backend/app/curated/editor/desks.py`, `backend/app/curated/flow/desk_format.py` and `backend/app/curated/contracts/` before a single style row composes | a row in `backend/app/curated/styles/magazine/desks.json` composes a desk page; the two proofs in `AGENTS.md` are named |
| **Reach** | Does the change reach its consumer through the declared seam only, and does a second consumer exist or is the thing inline? | `uv run lint-imports`, `make concepts ARGS=--families-py`, `make search TERM=<term>`, `docs/agent-context/README.md` | `backend/app/curated/flow/` imports `app.services` or a new private name from `app.core`; a sixth memo module appears instead of one home | one stage owns the fact, import contracts stay green, and the concept ledger shows the second consumer that justifies promotion |
| **Scaffolding** | Does the change leave the next lane reading less prose before its first command, with the new rule owned by a gate or a config row? | `docs/agent-context/README.md`, `make concepts`, `uv run harness/bin/harness.py check --fail-on-seam --base <sha>`, `make verify-changed BASE=<sha>` | a new `CONTEXT.md` paragraph restating an `AGENTS.md` rule or a count that rots; a new directory with no `CONTEXT.md` row and no seam check | a pointer to the owner (import contract, seam row, test), a stage row in `docs/agent-context/README.md`, and the gate that reds when the rule breaks |

## Quality-attribute scenarios (ATAM unit of analysis)

Write a review scenario as **stimulus -> response -> measure**, so "reach" and "extensibility"
are numbers a lane can check, not adjectives. The measures are commands or file counts, not frozen
tree totals.

- **Extensibility — new desk.** Stimulus: add a row in
  `backend/app/curated/styles/magazine/desks.json`. Response: a paper with items for that desk
  composes a desk page. Measure: `git diff --name-only` lists data only — 0 new Python files and 0
  changed contract shapes in `backend/app/curated/contracts/`. If a probe is needed, it belongs
  beside `backend/tests/test_curated_naming.py` and names the files it deliberately does not touch.
- **Reach — new source shape.** Stimulus: add a source adapter. Response: facts build from the new
  payload and the editor chooses from them. Measure: one module under `backend/app/curated/facts/`
  plus its fixtures, and 0 changes under `backend/app/curated/flow/`. `uv run lint-imports` proves
  the arrow cannot point back.
- **Scaffolding — add a block family.** Stimulus: the brief "add a block family". Response: the
  lane starts from the checklist below. Measure: the brief names at most the files the checklist
  names for that row, and the lane's first command arrives before the prose read grows; the proof
  is the checklist row plus `make verify-changed BASE=<sha>`, not a byte count.
- **Performance — warm edition.** Stimulus: a change to a hot path in
  `backend/app/curated/flow/`. Response: the pinned evaluation run. Measure: the pinned value in
  `backend/tests/test_curated_variety.py` or `make engine-ab` does not fall without a reason; the
  review names the command it ran.
- **Reuse — a second memo or cache.** Stimulus: a lane needs memoisation. Response: it looks for
  an existing home first. Measure: `make concepts ARGS=--families-py` shows the family;
  `backend/tests/test_curated_naming.py` reds on a new duplicate stem. A new `*_memo` module is a
  decision, not an accident.

## Naming rules (short, testable)

1. **Path = `<layer>/<role>/<family>`.** A directory segment names a role or a family, never a
   shape word (`utils`, `helpers`, `misc`, `common` — `backend/app/curated/contracts/common.py`
   holds the shared `Reason` type and is the one exception).
2. **Name the thing it owns or the role it plays**, not the shape of the data
   (`values.py` -> `json_values.py`, `coverage.py` -> `glyph_coverage.py`).
3. **One stem, one stage, unless qualified.** If the same stem exists in two stages, both get a
   qualifier; contract-vs-implementation pairs (`backend/app/curated/contracts/blocks.py` with
   `backend/app/curated/flow/block_parts.py`) are allowed and live in the ratchet in
   `backend/tests/test_curated_naming.py`. A new duplicate stem reds until renamed.
4. **Legacy is a path, not a footnote.** A frozen pipeline carries `legacy_` on its folder or
   module.
5. **Cross-cutting concerns have one home** (`memo`, `cache`, `fan-out` do not live inside a
   stage that owns a shape).
6. **Data is named by its row kind** (`backend/app/curated/styles/magazine/desks.json`), never by
   its role in code.

## Extend checklist — files a new thing touches

Start from the row, follow the owners; counts live in the commands, not here.

| new thing | owners to look at first | proof to run |
|---|---|---|
| **new desk** | `backend/app/curated/editor/desks.py`, `backend/app/curated/flow/desk_format.py`, `backend/app/curated/contracts/` (only if a row kind is new), `backend/app/curated/styles/magazine/desks.json`, `backend/app/services/` if user-selectable | the Extensibility scenario above; `make verify-changed BASE=<sha>` |
| **new family (shape)** | `backend/app/curated/contracts/`, `backend/app/curated/facts/`, `backend/app/curated/editor/`, `backend/app/curated/flow/`, `backend/app/curated/critic/` (rule if a law), `backend/app/curated/styles/magazine/` (designer rows), `docs/composition-engine.md` (stage contract) | the two proofs in `AGENTS.md`; `uv run lint-imports`; the Naming rules above |
| **new stage** | `backend/app/curated/<role>/__init__.py`, a new `CONTEXT.md` beside it copying `docs/agent-context/TEMPLATE.md`, a row in `docs/agent-context/README.md`, a forbidden-list contract in `pyproject.toml`, a seam row in `harness/harness.toml`, tests named `backend/tests/test_curated_<role>.py` | `uv run pytest backend/tests/test_curated_naming.py backend/tests/test_architecture.py -q`; `uv run lint-imports`; `uv run python harness/bin/harness.py check --fail-on-seam --base <sha>`; `uv run python scripts/check_sizes.py --changed <sha>` |
| **new block** | `backend/app/curated/contracts/blocks.py`, `backend/app/curated/flow/block_parts.py`, `backend/app/curated/styles/magazine/blocks.json`, a critic rule in `backend/app/curated/critic/` only if it adds a law | the two proofs in `AGENTS.md`; `make verify-changed BASE=<sha>` |
| **new style row** | rows in `backend/app/curated/styles/` only; a contract change only if a row *kind* is new; loader `backend/app/curated/styles/__init__.py` | `uv run lint-imports`; `make verify-changed BASE=<sha>` |
| **new plugin** | `plugins/` (SDK only), `backend/app/services/` wiring, `docs/plugins.md` | `harness/harness.toml` seam check for `backend/app/plugins/`; `make verify-changed BASE=<sha>` |

## What this rubric cannot see

Whether two things named differently *are* the same concept; whether a green gate measured the
right scenario; whether a speed change is an improvement for a reader rather than a benchmark.
Those are the human review. Every automated rule above is a baseline or ratchet: a new violation
reds, an accepted one is named, and the fix is a rename, a row, or an ADR — never a wider ignore.
