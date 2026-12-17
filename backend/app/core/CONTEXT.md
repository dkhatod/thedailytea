# Subsystem: core — pure helpers, preference rules and the ONNX picture models

Last verified against: 90565a148 (2026-12-17)
Relevant code: `backend/app/core/matte.py` · `backend/app/core/subject_mask.py` · `backend/app/core/text_detect.py` · `backend/app/core/upscale.py` · `backend/app/core/picture_frame.py` · `backend/app/core/auth/` · `backend/app/core/sources/` · `backend/app/core/models/README.md` · `backend/app/core/models/tools.json`

## Key contract/invariants
- `core` never imports `app.features` (import-linter contract in `pyproject.toml`; `backend/tests/test_architecture.py` keeps the contract set honest). Persistence stays in `backend/app/repositories/`, orchestration in `backend/app/services/`.
- Picture passes state measured facts, not layout decisions: `subject_mask` answers where the subject is, `matte` measures a clean cut-out's `holds_px` and stores the plate by digest, `upscale` states that art was enlarged and its measured sharpness, `text_detect` says where lettering is burned in.
- The three small ONNX weights under `backend/app/core/models/` are not in git; `backend/app/core/models/README.md` owns upstream URLs, licences and hashes, `scripts/fetch_core_models.py` fetches the core three, and a machine missing a model states `model_absent`, never a guess. Tunables are rows in `backend/app/core/models/tools.json`.
- Auth primitives under `backend/app/core/auth/` are security-adjacent; `docs/auth-and-api.md` owns the public contract, `docs/extension-seams.md` governs `backend/app/core/retention.py`.

## Call/data flow
- Services call core functions with plain values (stored payloads, picture bytes, prefs); core imports no repository, database or network client.
- ONNX sessions are loaded lazily in the four picture modules and cached per process; the model row in `tools.json` names the file, checksum and runtime budget.

## Tests and commands
- `uv run pytest backend/tests/test_matte.py backend/tests/test_matte_refusals.py -q`
- `uv run pytest backend/tests/test_architecture.py -q`
- `uv run lint-imports`

## Known risks or uncertainty
- Replacing a weight changes the hash in its test, `backend/app/core/models/README.md` and the measured number in the owning ADR-0094 amendment; do all three or none.
- `backend/app/core/highlights.py`, `backend/app/core/notes.py` and `backend/app/core/item_versions.py` sit near the persistence boundary: check whether a rule is truly pure before extending it.
