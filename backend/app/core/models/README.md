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

`ppocr-v4-det.onnx` — 4.7 MB, PP-OCR's DB **text detector** (the mobile `ch_PP-OCRv4` detection
weights), used by `core/text_detect.py` to state where lettering is burned into a picture
(`baked_text`). Detection only: no recognition model ships, because a box is a place a crop must
clear and never a claim about the words.

- **Upstream:** https://github.com/PaddlePaddle/PaddleOCR (`ch_PP-OCRv4_det`, Apache-2.0,
  Copyright (c) 2020 PaddlePaddle). The ONNX conversion read on 2026-12-01 from
  `https://huggingface.co/SWHL/RapidOCR/resolve/main/PP-OCRv4/ch_PP-OCRv4_det_infer.onnx`
  (4 745 517 bytes, SHA-256 `d2a7720d45a54257208b1e13e36a8479894cb74155a5efe29462512d42f49da9`).
  The conversion repository states the Apache-2.0 licence for the model set it hosts.
- **Measured here** on 28 labelled pictures: 66 ms to load (+32 MB RSS), 16 ms a picture at 736 px
  long side, 326 MB peak RSS in a fresh process. The v3 detector (2 432 880 B) was tried beside it:
  same recall at the same read size, and 4 more false boxes on the labelled set (precision 0.75
  against 0.84 at the time of the sweep), so the v4 weights ship. Sweep: `evidence/picture-sourcing/
  text_sweep.py`, `build-10/sweep.json`.
- **Why in the tree and not fetched:** the same reason as `u2netp.onnx` — a decode stays offline and
  a fresh deployment never waits for a third party.
- **Update rule:** replacing the file means replacing this note, the numbers in
  `docs/picture-facts.md` §7 and the measurement in `evidence/picture-sourcing/EXIT-BUILD-10.md`.
