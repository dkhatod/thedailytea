# ADR-0089 amendment 22 — the OKLCH picture palette, quiet map and value weight

Status: accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: draft from the PICTURE FACTS build, steps 1–3. Gated: a human merges it with the
code. Supersedes amendment 19/21's four-key palette at the merge point.

## Decision

1. `PicturePalette` keeps `night`, `accent`, `ink` and `chroma` byte-identical. A new
   `PictureFacts` states up to eight OKLCH clusters, one `key_hue`, one `darkest_saturated`
   cluster and an optional dominant `colour`, all from the same quantised 64 px copy.
   `key_hue` needs `C ≥ 0.02` and a share of `≥ 0.10`; `darkest_saturated` needs `C ≥ 0.035`.
2. `PictureCapacity` states a 6×6 map of `(edge density, mean OKLCH L)`, the largest quiet
   rectangle as `(share, box)`, and `value_weight` (the share of pixels with `L < 0.35`).
   A frame with no legible quiet area states `None`, never an empty box. A typed, nullable
   `subject` slot keeps `source: Literal["subject.region.benchmark"]` for a later detector;
   no current record claims a subject.
3. OKLCH is arithmetic in the picture desk; no colour dependency is added and the contracts
   import no core module. The thresholds state what a hue or a quiet cell is, not how a page
   looks, so they stay out of style data. Type under a form still comes from style rules and
   the judge reads the actual region's lightness.
4. `ink` remains the grey near-extreme share the `whole` rule calibrated. It is not a dark
   mass share; `value_weight` is the flatplan's loudness fact.

## Consequences

- One bounded re-decode per changed item adds no network reads: the existing 24-decode and
  3 MB ceilings stand, and unchanged versions are not touched.
- A study's sampled HLS hue must be converted to OKLCH before comparison; the two wheels
  differ by about 40° in blue (209° HLS ≈ 249° OKLCH).
- The 22 captured days carry no stored palette, so the cluster thresholds cannot be
  verified on them from bytes. The evidence names that limit and measures all 30 real art
  files available locally.
