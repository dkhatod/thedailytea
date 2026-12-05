# Third-party assets

This inventory records the sources and open questions for assets distributed
with, downloaded by, or shown in The Daily Tea. It is not a legal opinion.
A project or converter's code license does not by itself prove that every model
weight or training dataset is licensed on the same terms.

## Picture models

The Docker build downloads the three core weights at the revisions and SHA-256
hashes in [`scripts/fetch_core_models.py`](../scripts/fetch_core_models.py).
Optional matting models are listed in
[`backend/app/core/models/tools.json`](../backend/app/core/models/tools.json).

| Model | Source evidence | Status |
|---|---|---|
| U-2-Net small (`u2netp`) | [U-2-Net code license](https://github.com/xuebinqin/U-2-Net/blob/master/LICENSE); [ONNX mirror](https://huggingface.co/tomjackson2023/rembg) | Upstream code is Apache-2.0. The ONNX mirror does not declare a license in its model metadata. Confirm terms for the exact weights and conversion. |
| Real-ESRGAN general | [Upstream BSD-3-Clause license](https://github.com/xinntao/Real-ESRGAN/blob/master/LICENSE); [ONNX mirror](https://huggingface.co/Samo629/real-esrgan-onnx) | The upstream code is BSD-3-Clause. The ONNX mirror does not declare a license in its model metadata. Confirm rights for the exact weights and conversion. |
| PP-OCRv4 detector | [PaddleOCR license](https://github.com/PaddlePaddle/PaddleOCR/blob/main/LICENSE); [RapidOCR model repository](https://huggingface.co/SWHL/RapidOCR) | PaddleOCR uses Apache-2.0; the RapidOCR model repository declares Apache-2.0. Confirm the terms cover the exact detector and include required notices in distributions. |
| BiRefNet portrait | [BiRefNet license](https://github.com/ZhengPeng7/BiRefNet/blob/main/LICENSE); [rembg releases](https://github.com/danielgatis/rembg/releases) | The upstream code and model repository declare MIT. Confirm the license and provenance of the exact rembg portrait conversion. |
| IS-Net general | [DIS project](https://github.com/xuebinqin/DIS); [rembg releases](https://github.com/danielgatis/rembg/releases) | The DIS project states that its code and evaluation metric use Apache-2.0 and separately names dataset terms. Confirm terms for the exact weights and conversion. |
| IS-Net anime | [DIS project](https://github.com/xuebinqin/DIS); [rembg releases](https://github.com/danielgatis/rembg/releases) | Confirm the specific anime model's origin, training data terms, weight license and conversion license. Do not assume the general model's terms apply. |

## Fonts

`frontend/static/fonts/licenses/` contains upstream SIL Open Font License notices
for Caveat, Inter, Playfair Display, Source Serif 4, UnifrakturMaguntia,
Fraunces and Newsreader. Archivo Narrow and Shippori Mincho have notices beside
their font files. Shippori Mincho's source font also has a notice in
`backend/app/curated/typeset/sources/`.

These files include subsets or conversions. Confirm the source, license and
font-name requirements for each exact file. In particular, the notices for
Playfair Display and UnifrakturMaguntia state reserved font names; check the
names embedded in the modified files against the SIL OFL before publication.

## Screenshots and illustrative images

The repository includes rendered screenshots in `docs/mockups/`,
`docs/studies/shots/` and `docs/images/`. Some render real anime artwork,
publisher content and video thumbnails. Ownership of a layout does not grant
redistribution rights for its source material. Review each screenshot and its
contents; replace or remove material without an appropriate permission or other
basis for publication.

`scripts/editorial_experiment/assets/street.jpg` is credited in
`scripts/editorial_experiment/complete/plan.mjs` to Fons Heijnsbroek as CC0 via
Wikimedia Commons. Locate the exact original and verify its license and credit
before treating the file as cleared.

## Publication checklist

- Verify the exact model files and conversion provenance, not only the projects.
- Include the applicable copyright notices, license texts and any required
  attribution in source and container distributions.
- Check modified font names and the rights in every published screenshot.
- Review third-party fixtures, bundled dependencies and agent skills separately;
  this inventory does not certify them.
