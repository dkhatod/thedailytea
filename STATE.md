# STATE — lane/visuals-10x-1

## Last thing that worked
Tip committed on `lane/visuals-10x-1`: probe (`make pictures-probe`), worker client + cheap/background
passes, store-after-passes, Owed.lead + address dedupe, batched measure_owed, matte 8 threads.
Measured (probe JSONs + study in records/studies/visuals-10x-2026-12-17.md):
- pictures stage 32.83 s -> 2.13 s (15.4x) frozen pool; 37.71 s -> 1.52 s (24.8x) cold first edition.
- cold wall 104.27 s -> 68.32 s (production-as-shipped was 64.83 s with 0 pictures decoded).
- edition_items + editorial plan equal on the frozen pool; facts parity exact 8/8 + plates + upscale.
- repeat run: pictures 0.0 ms, 0 decoded.
Owning tests green: 23 in test_picture_owed + test_picture_maintenance_worker; 89 across the
picture test files + scripts/tests/test_pictures_probe.py.

## Next command
- Final checks: `make verify-changed BASE=90565a148`, check_sizes --changed, static_delta --base,
  seam gate (`uv run harness/bin/harness.py check --fail-on-seam --base 90565a148`),
  `scripts/rederive.py` at the final commit, `make tip-audit ARGS=--require-tip`, `make log-lint`.
- Commit docs (§9 docs/picture-facts.md), worklog, STATE.

## Open question
- A page-owed cut-out pass (matte for pictures a plan clips) is deferred, not lost: facts stay
  `cutout: null` and `DecodePasses(owed_cutouts=True).owes_cutout` is true (fixed this lane).
