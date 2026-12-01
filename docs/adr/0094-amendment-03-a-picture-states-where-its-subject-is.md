# ADR-0094 amendment 03: a picture states where its subject is

- **Status:** Draft (owner approved the subject mask "GO NOW", 2026-12-01; a human merges this with
  the code)
- **Date:** 2026-12-01
- **Deciders:** the owner
- **Related:** ADR-0094 (a picture states what its pixels are), amendments 01 (optional fields need no
  schema bump) and 02 (kind, and why a picture holds no number), ADR-0088 (the curated engine's
  contracts), `docs/art-direction.md` §5 ("every picture earns its size": the subject sets the crop,
  the best picture for the box is chosen, nothing hides the subject),
  `harness-local/agent-workflow/evidence/watching-cinema/POSTER-DIRECTION.md`,
  `harness-local/agent-workflow/evidence/picture-sourcing/EXIT-BUILD-5.md`

**Merge order.** Amendments 01 and 02 are accepted on `17eabe7f`; this is the next free number over
`bc8a4a35`.

## Context

The poster states three layers in depth — the ground (art), the name (type), the figure (subject) — and
puts the numeral and the title *behind* the figure. A scrim must avoid the figure, and a crop must keep
it whole. All three need to know where the figure is. ADR-0094 left the slot: `PictureSubject` with a
`box` and a `source` closed to `subject.region.benchmark`, "no current source states one".

Two measured events forced the decision. The owner flagged a poster hero **cropping the subject off**
(Kusuriya no Hitorigoto: the figure cut at the left edge, vignette over it), and a picture fact that
cannot say where the figure is cannot keep it whole.

## Decision — the model

**One dependency: `onnxruntime`; one model file in the tree: `core/models/u2netp.onnx` (4.6 MB).**

| option | model size | CPU per picture | process deps (wheel) | licence | verdict |
|---|---|---|---|---|---|
| **U-2-Net small (`u2netp`) via onnxruntime — chosen** | **4.6 MB** | **60–148 ms** (measured here: 20 ms load, 8 covers 62–148 ms, median ~100) | onnxruntime + numpy + protobuf (≈60 MB installed) | Apache-2.0 (U-2-Net), MIT (rembg's ONNX conversion) | smallest runtime, no Torch, no OpenCV, offline |
| `rembg` (the same `u2netp` weights, plus its own pipeline) | 4.6 MB | same, + ~5 ms preprocessing | onnxruntime **+ opencv-python-headless + scipy + scikit-image + pooch** (≈200–250 MB installed) | MIT | rejected: it buys a pipeline we already have (one resize and one forward pass) for ~150 MB of image |
| U-2-Net **full** `u2net.onnx` | 176 MB | ~350–500 ms (documented; **not measured here**) | onnxruntime | Apache-2.0 | rejected for now: 4× the CPU and 38× the file for a shape a 32-column mask can carry |
| ISNet general-use | 170 MB | ~200–400 ms (documented; not measured) | onnxruntime | Apache-2.0 | rejected: same cost class as the full U-2-Net |
| **BiRefNet** (the quality leader) | 400–900 MB | 300–1500 ms on CPU (documented; not measured) | **Torch ≥ 2 GB** | MIT (code), weights vary per variant | rejected: a Torch image for a self-hosted paper is a different product. Revisit only if the poster needs it and the image budget changes |
| SAM / MobileSAM | 40–375 MB | 150–900 ms | Torch or onnxruntime | Apache-2.0 | rejected: a promptable segmenter solved without a prompt is not what we ask |

**Where it runs.** In the **ingest worker**, beside the decode that already holds the bytes: the same
process, the same `_measured` path, one more pass on the file in memory. No service, no queue, no
network, no GPU. The model loads once per process (`lru_cache`), 20 ms.

**Docker image delta.** +60 MB (onnxruntime 30 MB, numpy 18 MB, protobuf 6 MB, model 4.6 MB) on the
backend image; measured by the wheel sizes installed here, not by an image build — the build delta is
the one number in this ADR I have not measured.

**Per-run budget.** `MAX_SUBJECTS_PER_RUN = 8` a run, counted by `SubjectBudget` (a run of a source
spends at most 8 × ~100 ms = 0.8 s). A picture past the budget states no subject: the slot is nullable
and the poster falls back to its maskless layout. The pass runs only when a decode succeeded (the
bytes are in hand) and only when `subject_mask.available()` is true, so a deployment without the
runtime keeps working.

## Decision — the fact

`PictureSubject` gains `coverage` and `mask`, and `source` gains `subject.mask.u2netp`. Additive and
optional: **no `SCHEMA_VERSION` bump** (amendment 01's rule).

- `box` — the subject's rectangle, normalised `(x0, y0, x1, y1)`. A crop keeps it whole; a scrim avoids
  it; the poster lays its numeral behind it.
- `coverage` — the share of the frame the subject covers. **Data, not a refusal:** a wide landscape with
  a small figure states a small coverage, and the chooser compares it against the box it must fill
  ("the best picture for the box is chosen, not taken").
- `mask` — the mask itself at `MASK_COLUMNS` (32) columns, PNG, base64, ≤ 4 KB in the contract. A shape
  to draw behind, not a cut-out; measured 180–644 bytes on real covers.
- Below `MIN_COVERAGE` (0.003) no subject is stated: a speck is not a figure. The floor is low on
  purpose — measured on Kusuriya's **banner** (1900×400), whose figure is a real **0.4 %** and whose box
  is right; a poster reading that fact can choose the **cover** (17.4 %) for its hero instead of
  cropping the banner's figure off.

**One accessor.** `facts.picture.facts.capacity.subject{,.box,.coverage}` are FormPredicate paths, so a
crop, a scrim and a layer boundary are style rows, never branches.

## Consequences

### Positive

- The poster can put the numeral and the title behind the figure from measured facts, and a crop can
  keep the box whole: the defect the owner flagged becomes preventable in data.
- The chooser can prefer the picture whose subject fits the box it is given (Kusuriya: cover 17.4 %
  over banner 0.4 %).
- A deployment without onnxruntime still runs; it states no subject and says so by the absence.

### Negative

- **+60 MB of image and ~100 ms of CPU per measured picture**, capped at 8 a run. A run that wants more
  subjects must raise the constant (a page decision, named for the style work).
- A 32-column mask is a shape for layering, not a cut-out: a page that wants a true matte needs a
  finer mask, which is a second fact.
- Measured limits, stated: a busy group shot (Black Clover's cover, coverage 0.9 %) falls under the
  floor and states nothing; a vignette-heavy banner can hide the figure from the model even when a
  person sees it.
- The model file is in the repository (4.6 MB): a deliberate exception to "lean", taken so a decode is
  offline and a fresh deployment never waits on a download.
