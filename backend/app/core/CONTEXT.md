# Subsystem: core — pure helpers, preference rules and the ONNX picture models

Last verified against: 9b69d8f89 (2026-12-17)
Relevant code: `backend/app/core/matte.py` · `backend/app/core/subject_mask.py` · `backend/app/core/text_detect.py` · `backend/app/core/upscale.py` · `backend/app/core/picture_frame.py` · `backend/app/core/auth/` · `backend/app/core/sources/` · `backend/app/core/models/README.md` · `backend/app/core/models/tools.json`

## Key contract/invariants
- `pyproject.toml` `[tool.importlinter]` owns what `core` may import (contract `Core does not import features`); `backend/tests/test_architecture.py` keeps the contract set honest.
- Picture passes state measured facts, not layout decisions: `subject_mask` answers where the subject is, `matte` measures a clean cut-out's `holds_px` and stores the plate by digest, `upscale` states that art was enlarged and its measured sharpness, `text_detect` says where lettering is burned in.
- The three small ONNX weights are **in git** under `backend/app/core/models/` (`u2netp.onnx`, `ppocr-v4-det.onnx`, `realesr-general-x4v3.onnx`), so a checkout already runs them; `.gitignore:274` (`/backend/app/core/models/*.onnx`) only ignores future untracked downloads. `backend/app/core/models/README.md` owns their upstream URLs, licences and sizes, and `scripts/fetch_core_models.py::MODELS` owns their digests and re-fetches with SHA-256 verification. `backend/app/core/subject_mask.py`, `backend/app/core/text_detect.py` and `backend/app/core/upscale.py` guard with their own `available()`, so a machine without the weight or `onnxruntime` states nothing at all (no subject, no box, no enlargement) and skips silently, never a guess.
- The 1.4 GB matting models are the ones not in git: `backend/app/core/models/tools.json` names them, `scripts/fetch_models.py` fetches and md5-verifies them, and only there does a missing file state `model_absent` on the cut-out offer (`backend/app/core/matte.py`, `backend/app/curated/contracts/picture_cutout.py`), printing the picture whole. `backend/app/core/models/tools.json` owns the matting rows and their tuning fields; the picture modules' tunables are module constants — `backend/app/core/text_detect.py::THRESH`, `backend/app/core/text_detect.py::MAX_BOXES`, `backend/app/core/upscale.py::MAX_ENLARGED_PER_RUN`, `backend/app/core/upscale.py::TILE`, `backend/app/core/subject_mask.py::MODEL_PX`.
- Auth primitives under `backend/app/core/auth/` are security-adjacent; `docs/auth-and-api.md` owns the public contract, `docs/extension-seams.md` governs `backend/app/core/retention.py`.

## Call/data flow
- Services call core functions with plain values (stored payloads, picture bytes, prefs); `backend/app/core/auth/` imports `backend/app/repositories/` directly, and `pyproject.toml` `[tool.importlinter]` owns what `core` may import.
- ONNX sessions are loaded lazily in the four picture modules and cached per process; `backend/app/core/models/tools.json` owns the matting rows' file, md5 and runtime budget, and `scripts/fetch_core_models.py::MODELS` owns the three picture weights' file and SHA-256.

## Tests and commands
- `uv run pytest backend/tests/test_matte.py backend/tests/test_matte_refusals.py -q`
- `uv run pytest backend/tests/test_architecture.py -q`
- `uv run lint-imports`

## Known risks or uncertainty
- Replacing a weight changes its digest in `scripts/fetch_core_models.py::MODELS`, its note in `backend/app/core/models/README.md` and the measured number in the owning ADR-0094 amendment; do all or none.
- `backend/app/core/highlights.py`, `backend/app/core/notes.py` and `backend/app/core/item_versions.py` sit near the persistence boundary: check whether a rule is truly pure before extending it.
