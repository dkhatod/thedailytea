---
governs: backend/app/core/matte.py backend/app/core/matte_image.py backend/app/core/matte_attempt.py backend/app/core/matte_process.py backend/app/core/matte_worker.py backend/app/core/supplied_alpha.py backend/app/core/subject_mask.py backend/app/core/text_detect.py backend/app/core/upscale.py backend/app/services/picture_admission.py backend/app/services/picture_budgets.py backend/app/services/cutout_store.py backend/app/api/v1/picture_cutout_route.py
verified: 2027-01-02
---

# Vision pipeline

The Daily Tea runs four local CPU ONNX vision pipelines through `onnxruntime` and Pillow to measure pictures, avoid cropping through subjects or burned-in text, upscale small cover art, and generate background-removed cut-outs for editorial layouts. No GPU server, PyTorch runtime, or cloud vision API is required, and no runtime LLM, VLM, or embedding model ships on `revamp/backend-revamp`.

This page explains how those pipelines run, how memory and failures are contained, and how results are cached and served. For composer-side `Picture` records, crop rules, and edition-bound renditions, see [picture facts](picture-facts.md). For exact weight files, licenses, SHA-256 pins, and fetch commands, see [core/models/README.md](../backend/app/core/models/README.md).

## Architecture overview

All inference runs at **ingest or worker time**, never during a `GET` request. Read routes only verify ownership and sidecar digests against already-stored artifacts.

```mermaid
flowchart LR
    SRC["Source image bytes"] --> ADMIT["Memory admission<br/>(admit_peak + MatteBudget)"]
    ADMIT -->|admitted| WORK["Isolated child process<br/>(matte_worker)"]
    ADMIT -->|refused| DEF["Deferred / uncut fallback<br/>(cutout_absent)"]
    WORK --> DEC["Alpha decontamination<br/>(matte_image.py)"]
    DEC --> STORE["CutoutStore<br/>(WebP + JSON sidecar)"]
    SUP["Supplied authorized alpha<br/>(origin='supplied')"] --> DEC
    SRC --> CORE["Core in-process ONNX<br/>u2netp / ppocr-v4-det / realesr-x4v3"]
    STORE --> GET["GET /v1/items/{id}/cutout<br/>(owner-scoped, immutable)"]
```

## Pipelines and routing

| Pass | Module | Model(s) | Execution model | Purpose & output |
|---|---|---|---|---|
| **Subject matting** (cut-outs) | `core/matte.py`, `core/matte_process.py`, `core/matte_worker.py` | `birefnet-portrait`, `isnet-general-use`, `isnet-anime` (1.4 GB out-of-tree) | **Spawned child process**, one picture at a time | Foreground/background alpha plate (lossless WebP RGBA) with edge decontamination (`F = C + ((1-a)/a)(C - B)`). Routing rules live in `backend/app/core/models/tools.json`. |
| **Supplied alpha bypass** | `core/supplied_alpha.py`, `services/supplied_cutout.py` | None | Pure Pillow / NumPy | Accepts same-frame RGBA alpha or grayscale mask with `origin="supplied"`, pinned SHA-256, license, and matching `source_digest`. Never spends a model budget row. |
| **Subject saliency** | `core/subject_mask.py`, `core/subject_inference.py` | `u2netp.onnx` (4.6 MB) | In-process CPU `onnxruntime` (serialized across threads) | Compact mask, bounding box, and coverage (`MIN_COVERAGE = 0.003`, `MAX_FIGURES = 4`, `MAX_SUBJECTS_PER_RUN = 8`). |
| **Text detection** | `core/text_detect.py` | `ppocr-v4-det.onnx` (4.7 MB) | In-process CPU `onnxruntime` | Detects `baked_text` bounding boxes at 736 px long side so crops do not slice through burned-in lettering. **Detection only** — no OCR recognition ships. |
| **4× super-resolution** | `core/upscale.py`, `services/picture_enlargement_pass.py` | `realesr-general-x4v3.onnx` (4.9 MB) | In-process CPU `onnxruntime` (256 px tiles, 16 px overlap) | Enlarges art where `300 <= max(w, h) < 1000` (`MAX_ENLARGED_PER_RUN = 2`). Stored as derived plate `enlarge-v3` with post-crop sharpness check. |

### Why matting runs in a child process

Running `birefnet-portrait` in-process retains roughly **13.6 GB resident RSS** after a single forward pass (measured 2026-12-17), and running a second picture in the same process climbed to **18.1 GB**. `core/matte_process.py` therefore spawns `python -m app.core.matte_worker` over a framed binary stdin/stdout protocol (`>Q` header length + JSON + raw bytes) so the operating system reclaims all model memory immediately when the child exits.

A watcher thread polls child RSS every `0.05 s`. If memory exceeds `row.peak_mb + WORKER_HEADROOM_MB` (`3072 MB`) or the call times out, the entire process group is killed and reaped (`REAP_S = 5.0`). Tests swap in `MATTE_FAKE_MODEL=1` so the suite never spends local matting weights.

## Admission, budgets, and caching

- **Pre-spawn memory admission (`services/picture_admission.py`):** `admit_peak()` checks `psutil.virtual_memory().available + HEADROOM_MARGIN_MB` (`1024 MB`) against the model row's `peak_mb` before spawning. Refusal defers the picture via `OwedStateStore.record_deferred()` with `code: "memory_headroom"` rather than risking an OOM kill.
- **Per-run budgets (`services/picture_budgets.py`):** `MatteBudget` and `SubjectBudget` enforce lock-guarded per-model counts (`birefnet-portrait: 4`, `isnet-general-use: 6`, `isnet-anime: 8`) and a wall-clock ceiling (`night.max_seconds: 240`). Failed attempts still consume budget so broken inputs cannot loop indefinitely.
- **Content-addressed disk cache (`services/cutout_store.py`):** Cut-outs are stored at `DERIVED_PICTURE_DIR/cutouts/<sha256>.webp` with a matching `.json` sidecar. The key is `sha256(model + "\0" + FACTS_VERSION + "\0" + sha256_bytes(source))`. Cache hits verify provenance and skip inference.
- **Owner-scoped serving (`api/v1/picture_cutout_route.py`):** `GET /v1/items/{item_id}/cutout?url=...` checks item ownership, verifies the sidecar digest against the item's source URL, and returns `image/webp` with `Cache-Control: private, max-age=31536000, immutable` (or `404` for foreign, missing, or mismatched requests).

## Failure handling and fallbacks

Every matting failure degrades cleanly to printing the uncut source photograph and records one code from the closed `cutout_absent` vocabulary:

| Code | Meaning |
|---|---|
| `small_size` | Source image is smaller than the minimum cut-out threshold. |
| `over_budget` | Per-run model count or wall-clock budget was exhausted. |
| `model_absent` | Weight file is not installed on disk (`birefnet-portrait` falls back to `isnet-general-use` before failing). |
| `no_subject` | Inference succeeded, but coverage fell below `min_coverage` (`0.01`). |
| `not_eligible` | Picture kind or source is not eligible for matting. |
| `provenance_inconsistent` | Sidecar, license, or digest check failed. |
| `inference_failed` | Model or child process failed, timed out, or was killed (never misreported as `no_subject`). |
| `asset_missing` | A declared supplied-alpha pack asset is missing. |
| `alignment_mismatch` | Supplied alpha dimensions do not match the source frame. |

At compose time, if a cut-out exists but its measured edge (`holds_px`) is narrower than the requested slot width, the composer emits `clip.mask_too_small {holds_px, need_px, clip}` and declines clipping. In the browser, the reader preloads any stated mask and drops mask CSS on load failure so the uncut image prints cleanly with `data-mask-missing`.

## What is not at HEAD

- **No runtime LLM, VLM, ranking model, or embedding model.** Editorial scoring (`curated/critic/badness.py`) uses deterministic rule weights, not learned models.
- **No corpus-wide evaluation suite in tree.** Individual model timings and RSS peaks recorded in `core/models/README.md` and `matte_process.py` are single-machine CPU measurements; verify on your own hardware before tuning `tools.json`.
- **Supplied-alpha and matting mutation floors:** Unit tests cover `matte.py` and `picture_scope.py` contracts; local test runs isolate ambient `MATTE_*` environment variables by default.
