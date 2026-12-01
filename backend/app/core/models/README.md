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

`realesr-general-x4v3.onnx` — 4.9 MB, Real-ESRGAN's 4x general upscaler (the "v3" family, the one
`realesr-animevideov3` belongs to), used by `core/upscale.py` to enlarge a poster's art past the size
its source states.

- **Upstream:** https://github.com/xinntao/Real-ESRGAN (`realesr-general-x4v3`, BSD-3-Clause,
  Copyright (c) 2021 Xintao Wang); the ONNX conversion read on 2026-12-01 from
  `https://huggingface.co/Samo629/real-esrgan-onnx/resolve/main/realesr-general-x4v3.onnx`
  (4 866 421 bytes).
- **Measured here** on a 460x652 AniList cover: 2 ms load, 632 ms for 1840x2608; the anime_6B variant
  (`liangmu261004/real-esrgan-onnx`, 18.4 MB) took 4 562 ms for a softer result on this line art.
  See ADR-0094 amendment 04.
