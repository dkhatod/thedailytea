# STATE — lane/ci-green-after-land75-1

Floor: 08386e4eb (origin/land/final5).

## Next command
- Fresh-clone proof at lane tip: `npm ci` + `npx playwright install chromium` in frontend, then
  `make land-check BASE=db5085eb`, `BASE=9c079cb3b`, and `make land-suite`.
- Then checks: verify-changed scoped, sizes, static_delta, seam, rederive at FINAL, tip-audit,
  log-lint; commit worklog + STATE.

## Open questions
- Will `BASE=9c079cb3b` selected python run (642 files) hit the known 600 s / 4 GB `make tests`
  observer cap locally? Record; do not edit land_check's cap.
- Does `make land-check BASE=db5085eb` (verify-fast fallback) stay under the owner-tests 900 s step?

## Fixed
- test_land_train_derived_docs leaked `sys.modules['evidence']` namespace (6 modules) → test_lanes
  listing printed NOT MEASURED. Cleanup now removes added evidence* keys before restoring.
- lanes_claims / life_sources now `from scripts import evidence` (bare import hit the namespace);
  pyrefly suppressions table rows removed.
- backend CI job installs Chromium for verify-changed's tests-fe fallback; workflow comments audit
  all jobs.
