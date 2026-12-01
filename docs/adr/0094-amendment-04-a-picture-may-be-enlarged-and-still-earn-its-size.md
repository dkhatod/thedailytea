# ADR-0094 amendment 04: a picture may be enlarged, and must still earn its size

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: Draft (owner chose a local upscaler over a new picture source, 1 December 2026; a
  human merges this with the code)
- **Date:** 2026-12-01
- **Deciders:** the owner
- **Related:** ADR-0094 and amendments 01 (optional fields), 02 (kind) and 03 (subject);
  `docs/art-direction.md` §5 ("every picture earns its size"); `docs/curated-edition-design.md` §13
  "Poster-grade art" (the owner's choice, 1 December 2026); `evidence/picture-sourcing/EXIT-BUILD-6.md`

**Merge order.** Amendments 01-03 are accepted; this is the next free number over `69b36a95`.

## Context

The poster's material is short, not its layout: **every AniList cover tops out at 460×652** (measured:
`cover/medium` 230×326, `cover/large` 460×652, and `cover/extraLarge` / `x-large` / `xlarge` /
`original` are all 404), while a full-bleed A4 plate needs about **1600 px on its long edge**. The
owner weighed a key-art source (TMDB), an upscaler, and a design-around, and chose the **upscaler**.
A cheaper source would be a second ingestion surface; an upscaler is one model and one fact.

## Decision — the model

**`realesr-general-x4v3` (Real-ESRGAN's v3 family, the one `realesr-animevideov3` belongs to), ONNX,
through the `onnxruntime` the subject mask already ships.** 4.9 MB in the tree, BSD-3-Clause.

| option | size | CPU for 460×652 → 1840×2608 | licence | sharpness of the poster's print crop | verdict |
|---|---|---|---|---|---|
| **realesr-general-x4v3 (chosen)** | **4.9 MB** | **632 ms** (one call: ~1.3 s with the PNG round trip) | BSD-3-Clause (Xintao Wang) | **0.766** | keeps the painted edge, invents no ink |
| `RealESRGAN_x4plus_anime_6B` | 18.4 MB | 4 562 ms | BSD-3-Clause | 0.673 | sharper *measure*, but it **draws hard black contours** the art does not have (seen at 100 % on the eye and the hair): style drift, not enlargement |
| bicubic ×4 (no model) | — | ~30 ms | — | 0.608 | the baseline both models beat; visibly mushy |
| torch-based BiRefNet/SwinIR class | 400 MB-2 GB | not measured | mixed | — | rejected with the subject mask: no Torch in the image |

The measured order on real detail crops (eye, hair/collar, braid edge) is anime_6B > v3 > original
(NEAREST) > bicubic for Laplacian variance, while **looking** at them the AD call is the opposite on
fidelity: anime_6B adds ink. Sharpness is a floor, never the judge, which is why this ADR states the
model *and* the plates.

## Decision — the fact

- **`px_source` gains `enlarged`**, and `PictureCapacity` gains **`enlarged_from`** (the size the
  enlargement started from). Both optional: **no `SCHEMA_VERSION` bump** (amendment 01's rule).
- **Sharpness is measured after the enlargement, on the crop the poster prints** (the subject's union
  box from amendment 03, else the whole frame), never on the whole file and never on the original. The
  Kusuriya cover measures **0.629** on its print crop before and **0.767** after: it clears the
  **key-art floor of 0.45** and its 1840×1304 earns the full-bleed rung, while a photograph's floor of
  0.80 would still refuse it. An enlargement never turns a soft frame into a sharp one, and the rungs
  still decide what the pixels earn.
- **A candidate is a page decision:** a picture smaller than the plate it would fill (long edge under
  1600) and at least the smallest rung (300 px). A picture already at the size is not enlarged again;
  a 200 px speck is not enlarged at all.
- **Where it runs:** the ingest worker, on the decoded bytes, in-process. **Budget: two a run**
  (`MAX_ENLARGED_PER_RUN = 2`), counted by `SubjectBudget` beside the subject's eight. Four a run was
  **killed at 1.5 GB under memguard** on a whole-day tool run (measured 1 December 2026), because one
  4× cover is a 14 MB bitmap; the product path is one item at a time and a tool that measures a whole
  day passes `--no-enlarge`.
- **Image delta:** +4.9 MB of model and +0 MB of runtime (onnxruntime already ships for the mask). The
  enlarged *bytes* are not stored this round: the fact states the size, the from-size and the crop's
  sharpness; storing the upscaled file is the next step and needs a byte store, named in the exit.

## Consequences

### Positive

- The poster's art can reach the page's plate size from the material it has, with the from-size stated
  so nobody mistakes a 460 px cover for a 1840 px one.
- The same model costs one second and two pictures a run: inside the ingest's existing budget class.
- The measurement is about the crop that prints, so a soft figure in a sharp frame is not hidden.

### Negative

- An enlargement is a generated plate: it can invent detail (anime_6B demonstrably does). The fact
  says `enlarged`, the page may say so, and the critic can weigh it.
- Two a run is a small slice of a day's candidates; a poster-rich day needs several runs, or a budget
  raised with the memory cost understood.
- The upscaled file itself is not retained yet, so a renderer cannot *print* the enlargement from the
  payload; it prints the original at the original's size until a byte store lands.
