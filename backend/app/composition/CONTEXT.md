# Subsystem: composition — the legacy composer pipeline, still live for legacy editions

Last verified against: 9b69d8f89 (2026-12-17)
Relevant code: `backend/app/composition/` · `backend/app/composition/walk.py` · `backend/app/composition/page_contract.py`

## Key contract/invariants
- `docs/composition-engine.md` notes this is the older pipeline; it still has live callers for legacy editions. `docs/composition.md` is superseded for the page model (ADR-0073), but its ranker interface still ships.
- Composition is deterministic: no I/O, no database, no clock of its own.
- The reasons contract is `AGENTS.md`'s ("Non-negotiable contracts"); the vocabulary emitted is `docs/composition.md` §5.
- `harness/harness.toml` owns this layer's seam check and gated doc trigger.

## Call/data flow
- `pipeline.py` selects per section in layout order (feed -> window -> seen filter -> duplicate check -> cap); the ranker (`backend/app/rankers/`) is separate.
- `arrange.py` scores candidates; `walk.py` dispatches strategies; `layout.py`/`measure.py`/`typography.py` measure and place; `plan.py` solves into a checked `LayoutPlan`.

## Tests and commands
- `uv run pytest backend/tests/test_composition_pipeline.py -q --durations=10`
- `uv run pytest backend/tests/test_composition_layout.py backend/tests/test_composition_typography.py -q`

## Known risks or uncertainty
- `docs/composition.md` §§4-6 describe the retired page model.
- `walk.py`, `layout.py`, `plan.py` names partly lie; renames wait for the land queue.
