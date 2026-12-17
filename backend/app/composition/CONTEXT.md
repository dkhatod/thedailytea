# Subsystem: composition — the legacy composer pipeline, still live for legacy editions

Last verified against: 90565a148 (2026-12-17)
Relevant code: `backend/app/composition/pipeline.py` · `backend/app/composition/arrange.py` · `backend/app/composition/layout.py` · `backend/app/composition/walk.py` · `backend/app/composition/plan.py` · `backend/app/composition/measure.py` · `backend/app/composition/typography.py` · `backend/app/composition/page_contract.py` · `backend/app/composition/page_check.py`

## Key contract/invariants
- `docs/composition-engine.md` notes this is the older pipeline; it still has live callers for legacy editions and is not dead. `docs/composition.md` is superseded for the page model (ADR-0073) but its pipeline and ranker interface still ship.
- Composition is a deterministic function: no I/O, no database, no clock of its own (the clock is injected); the same inputs always produce the same edition. It writes a frozen edition; opening one reads the frozen publication.
- Every exclusion carries a structured reason and an unreasoned ranking is rejected — the reasons contract is `AGENTS.md`'s ("Non-negotiable contracts"); the vocabulary this legacy pipeline emits is `docs/composition.md` §5.
- `harness/harness.toml` owns this layer's seam check (`backend/app/composition/` -> `backend/tests/test_composition_pipeline.py`) and its gated doc trigger (new reason code or ranker -> contract test, reason-code appendix, ADR). Do not restate them here.

## Call/data flow
- `pipeline.py` selects per section in layout order: feed match -> window -> seen filter -> duplicate check -> cap -> returns survivors; the pluggable ranker (`backend/app/rankers/`) is a separate step.
- `arrange.py` scores a fixed candidate set; `walk.py` dispatches strategies (`walk_state.py`, `walk_tiles.py`, `walk_entries.py`, `walk_story.py`); `layout.py`/`measure.py`/`typography.py` measure and place; `plan.py` turns the solved walk into a checked `LayoutPlan` (`page_contract.py`, `page_check.py`).

## Tests and commands
- `uv run pytest backend/tests/test_composition_pipeline.py -q --durations=10` — the seam check's command.
- `uv run pytest backend/tests/test_composition_layout.py backend/tests/test_composition_typography.py -q`

## Known risks or uncertainty
- `docs/composition.md` §§4-6 describe the retired page model; do not read them as today's contract.
- `walk.py`, `layout.py` and `plan.py` names partly lie about their role (the walk lives in `walk_state.py` and `plan.py` owns scoring); renames are deferred until the land queue drains.
