# Picture models

The Daily Tea runs local CPU ONNX vision models through `onnxruntime` and Pillow. No GPU server, PyTorch runtime, or cloud vision API is required.

For how picture measurements, crop safety, cut-out fallbacks, and edition-bound renditions work in the composer and reader, see [picture facts](../../../../docs/picture-facts.md).

## Models at a glance

| Model file | Group | Size | License | Role | Measured CPU / peak |
|---|---|---|---|---|---|
| `u2netp.onnx` | Core (build-fetched) | 4.6 MB | Apache-2.0 / MIT conversion | Subject saliency mask (`core/subject_mask.py`) | ~20 ms load, ~100 ms / picture |
| `realesr-general-x4v3.onnx` | Core (build-fetched) | 4.9 MB | BSD-3-Clause | 4× super-resolution (`core/upscale.py`) | 2 ms load, 632 ms on 460×652 → 1840×2608 |
| `ppocr-v4-det.onnx` | Core (build-fetched) | 4.7 MB | Apache-2.0 | Burned-in text box detection only (`core/text_detect.py`) | 66 ms load, 16 ms / picture at 736 px, 326 MB peak RSS |
| `birefnet-portrait.onnx` | Matting (out-of-tree) | 973 MB | MIT (BiRefNet) | Photo portrait cut-out (`1024²`) | 5.7–7.7 s / picture; **13.6 GB RSS** (`peak_mb: 12000` budget) |
| `isnet-general-use.onnx` | Matting (out-of-tree) | 179 MB | Apache-2.0 (DIS) | Photo fallback / object cut-out (`1024²`) | 1.2 s / picture; ~2.2 GB peak |
| `isnet-anime.onnx` | Matting (out-of-tree) | 176 MB | Apache-2.0 (DIS) | Illustration / anime cut-out (`1024²`) | 1.5 s / picture; ~2.0 GB peak |

**Weight files are gitignored** (`/backend/app/core/models/*.onnx` in `.gitignore`). Docker images fetch and SHA-256 verify the three small core weights at build time; native developers run:

```sh
python3 scripts/fetch_core_models.py        # core weights (14 MB total)
uv run python scripts/fetch_models.py --all # optional matting weights (1.4 GB total)
```

Built images work offline; a fresh build needs access to the pinned download hosts.

## Core weights

### `u2netp.onnx` (4.6 MB)

Small U-2-Net saliency model used by `core/subject_mask.py` to state a picture's subject (mask, box, and coverage).

- **Upstream:** <https://github.com/xuebinqin/U-2-Net> (`rembg` ONNX release asset, mirrored on Hugging Face at `tomjackson2023/rembg`, 4,574,861 bytes).
- **License:** Apache-2.0 (U-2-Net weights); MIT (`rembg` ONNX conversion).
- **Update rule:** Update this note and the pinned SHA-256 in `scripts/fetch_core_models.py` together.

### `realesr-general-x4v3.onnx` (4.9 MB)

Real-ESRGAN 4× general upscaler used by `core/upscale.py` to enlarge low-resolution poster art.

- **Upstream:** <https://github.com/xinntao/Real-ESRGAN> (`Samo629/real-esrgan-onnx`, 4,866,421 bytes).
- **Why this variant:** Faster and sharper on line art than the 18.4 MB `anime_6B` variant (632 ms vs 4,562 ms on a 460×652 AniList cover).
- **Update rule:** Update this note and the pinned SHA-256 in `scripts/fetch_core_models.py` together.

### `ppocr-v4-det.onnx` (4.7 MB)

PP-OCR `ch_PP-OCRv4_det` DB **text detector** used by `core/text_detect.py` to record `baked_text` boxes so crops clear burned-in lettering. Detection only — no OCR text recognition ships.

- **Upstream:** <https://github.com/PaddlePaddle/PaddleOCR> (`SWHL/RapidOCR`, 4,745,517 bytes, SHA-256 `d2a7720d45a54257208b1e13e36a8479894cb74155a5efe29462512d42f49da9`).
- **License:** Apache-2.0.
- **Update rule:** Update this note, `scripts/fetch_core_models.py`, and [picture facts](../../../../docs/picture-facts.md) together.

## The matting models

`tools.json` beside this file owns the routing rows: which model cuts which material, print edge tolerance (`hold_tolerance_px`), plate ceiling, and per-run budgets.

- **Subprocess isolation:** `core/matte_process.py` runs each matting call inside `python -m app.core.matte_worker` so the OS reclaims `birefnet-portrait`'s **13.6 GB resident RSS** on exit (two in-process calls peaked at **18.1 GB**). A child exceeding `row.peak_mb + 3072 MB` headroom or timing out is killed by process group and reaped.
- **Fallback behavior:** If a weight file is missing, the cut-out records `cutout_absent: model_absent` and the uncut picture prints cleanly. If `birefnet-portrait` is absent or over budget, routing falls back to `isnet-general-use`.
- **Preprocessing parity:** Checked against `rembg -m birefnet-portrait` on a 2040 px reference photograph (exact parity):
  - **BiRefNet:** RGB resized to `1024²` (LANCZOS), divided by its own max, normalized with mean `(0.485, 0.456, 0.406)` and std `(0.229, 0.224, 0.225)`, sigmoid, then min–max to `[0, 1]`.
  - **IS-Net / DIS:** Same resize and divide, mean `(0.485, 0.456, 0.406)`, std `(1, 1, 1)`, no sigmoid, then min–max to `[0, 1]`.
  - Alpha is resampled to plate size with LANCZOS; `core/matte_image.decontaminate` unmixes the old background from the edge band before writing lossless WebP.
- **Models' own licenses apply** (not `rembg`'s). All three come from `rembg` release assets and run through the same `onnxruntime` dependency as the core models.
