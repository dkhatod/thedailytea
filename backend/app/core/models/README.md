# Models kept in the tree

`u2netp.onnx` — 4.6 MB, the small U-2-Net saliency model, used by `core/subject_mask.py` to state a
picture's subject (a mask, a box and a coverage).

- **Upstream:** https://github.com/xuebinqin/U-2-Net (the `u2netp` weights), distributed by
  `danielgatis/rembg` as a release asset and mirrored at
  `https://huggingface.co/tomjackson2023/rembg/resolve/main/u2netp.onnx` (the URL this file was read
  from on 2026-12-01, 4 574 861 bytes).
- **Licence:** U-2-Net is Apache-2.0; the ONNX conversion is the one `rembg` ships under MIT.
- **Why in the tree and not fetched:** a 4.6 MB file with a fixed SHA keeps the Docker image
  self-contained and a decode offline. A model that is fetched on first use makes the first ingest of
  a fresh deployment depend on a third party's availability, and a paper never waits for a download.
- **Update rule:** replacing the file means replacing this note, the SHA in the module's test and the
  measured CPU number in ADR-0094 amendment 03.
