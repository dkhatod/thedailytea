# STATE — lane/visuals-10x-1

## Last thing that worked
Tip committed on `lane/visuals-10x-1` (base `90565a148`): probe (`make pictures-probe`), worker
client + cheap/background passes, store-after-passes, Owed.lead + address dedupe, batched
measure_owed, matte 8 threads; the budget decomposition (`picture_budgets`, `picture_decode`,
`picture_slice` + moved tests) is finished, typed and green.
Measured (probe JSONs + study in shared `records/studies/visuals-10x-2026-12-17.md`):
- pictures stage 32.83 s -> 2.13 s (15.4x) frozen pool; 37.71 s -> 1.52 s (24.8x) cold first edition.
- cold wall 104.27 s -> 68.32 s (production-as-shipped was 64.83 s with 0 pictures decoded).
- edition_items + editorial equal on the frozen pool; plan_picture_digests equal; only
  `.critic.phone` differs (badness 151477.4 -> 151105.4, room 4 -> 3); facts parity exact 8/8 +
  matte plates + upscale; repeat run pictures 0.0 ms, 0 decoded.
Owning tests: 310 passed / 18 skipped (picture files + matte_refusals + performance_telemetry +
pictures_probe + explain_provenance/targets).

## Next command
- Final checks at the committed tip: `make verify-changed BASE=90565a148`, `check_sizes --changed
  90565a148`, `static_delta --base 90565a148`, seam check, `scripts/rederive.py` (clean tree),
  `make tip-audit ARGS=--require-tip`, `make log-lint`.
- No merge, no push; handoff to the lander.

## Open question
- A page-owed cut-out pass (matte for pictures a plan clips) is deferred, not lost: facts stay
  `cutout: null` and `DecodePasses(owed_cutouts=True).owes_cutout` is true (fixed this lane).
- Census: `scripts/probes/pictures_probe.py` is classed `different`; `CLASSES` now lives in
  `evidence/projection/census_classes.py` (census.py was at its 929-line budget).
