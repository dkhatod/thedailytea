# Subsystem: core — pure helpers and ONNX picture models

Last verified against: 1d0bc215d (2026-12-23)
Relevant code: `backend/app/core/` · `backend/app/core/models/README.md` · `scripts/fetch_core_models.py`

## Key contract/invariants
- `pyproject.toml` `[tool.importlinter]` owns what `core` may import; `backend/tests/test_architecture.py` keeps the contract set honest.
- Picture passes return measured facts, not layout decisions (`backend/app/core/matte.py`, `backend/app/core/subject_mask.py`, `backend/app/core/upscale.py`, `backend/app/core/text_detect.py`).
- Three ONNX weights are tracked under `backend/app/core/models/`; `backend/app/core/models/README.md` owns URLs and licences, `scripts/fetch_core_models.py::MODELS` digests. A missing weight yields no measurement.
- `scripts/fetch_models.py` fetches the 1.4 GB matting models; `backend/app/core/models/tools.json` owns their rows. `backend/app/core/auth/` is security-adjacent — `docs/auth-and-api.md` owns its contract.

## Call/data flow
- Services call core with plain values; ONNX sessions load lazily and cache per process.

## Tests and commands
- `uv run pytest backend/tests/test_matte.py backend/tests/test_matte_refusals.py -q`
- `uv run lint-imports`

## Known risks or uncertainty
- A weight change moves `scripts/fetch_core_models.py::MODELS` and `backend/app/core/models/README.md` together; licence status is owned by `docs/third-party-assets.md`. `backend/app/core/highlights.py`, `backend/app/core/notes.py`, `backend/app/core/item_versions.py` sit near persistence.
