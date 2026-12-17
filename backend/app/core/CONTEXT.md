# Subsystem: core — pure helpers, preference rules and the ONNX picture models

Last verified against: 90565a148 (2026-12-17)
Relevant code: `backend/app/core/matte.py` · `backend/app/core/subject_mask.py` · `backend/app/core/text_detect.py` · `backend/app/core/upscale.py` · `backend/app/core/picture_frame.py` · `backend/app/core/auth/` · `backend/app/core/sources/` · `backend/app/core/models/README.md` · `backend/app/core/models/tools.json`

## Key contract/invariants
- `pyproject.toml` `[tool.importlinter]` owns what `core` may import; `backend/tests/test_architecture.py` keeps the contract set honest. Persistence stays in `backend/app/repositories/`, orchestration in `backend/app/services/`.
- Picture passes state measured facts, not layout decisions: `subject_mask` answers where the subject is, `matte` measures a clean cut-out's `holds_px` and stores the plate by digest, `upscale` states that art was enlarged and its measured sharpness, `text_detect` says where lettering is burned in.
- The three small ONNX weights are **in git** under `backend/app/core/models/` — `u2netp.onnx` 4.6 MB, `ppocr-v4-det.onnx` 4.7 MB, `realesr-general-x4v3.onnx` 4.9 MB — so a checkout already runs them; `.gitignore:274` (`/backend/app/core/models/*.onnx`) only ignores future untracked downloads. `backend/app/core/models/README.md` owns upstream URLs, licences and hashes; `scripts/fetch_core_models.py` re-fetches and SHA-256-verifies them. `backend/app/core/subject_mask.py`, `backend/app/core/text_detect.py` and `backend/app/core/upscale.py` guard with their own `available()`, so a machine without the weight or `onnxruntime` states nothing at all (no subject, no box, no enlargement) and skips silently, never a guess.
- The 1.4 GB matting models are the ones not in git: `backend/app/core/models/tools.json` names them, `scripts/fetch_models.py` fetches and md5-verifies them, and only there does a missing file state `model_absent` on the cut-out offer (`backend/app/core/matte.py`, `backend/app/curated/contracts/picture_cutout.py`), printing the picture whole. Every tunable is a row in `backend/app/core/models/tools.json`.
- Auth primitives under `backend/app/core/auth/` are security-adjacent; `docs/auth-and-api.md` owns the public contract, `docs/extension-seams.md` governs `backend/app/core/retention.py`.

## Call/data flow
- Services call core functions with plain values (stored payloads, picture bytes, prefs); core imports no repository, database or network client.
- ONNX sessions are loaded lazily in the four picture modules and cached per process; the model row in `backend/app/core/models/tools.json` names the file, checksum and runtime budget.

## Tests and commands
- `uv run pytest backend/tests/test_matte.py backend/tests/test_matte_refusals.py -q`
- `uv run pytest backend/tests/test_architecture.py -q`
- `uv run lint-imports`

## Known risks or uncertainty
- Replacing a weight changes the hash in its test, `backend/app/core/models/README.md` and the measured number in the owning ADR-0094 amendment; do all three or none.
- `backend/app/core/highlights.py`, `backend/app/core/notes.py` and `backend/app/core/item_versions.py` sit near the persistence boundary: check whether a rule is truly pure before extending it.
