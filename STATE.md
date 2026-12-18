# STATE — lane/ci-green-after-land75-1

Floor: 08386e4eb. Branch lane/ci-green-after-land75-1.

## Fixed so far
- evidence namespace leak in test_land_train_derived_docs (6 sys.modules entries) + bare evidence imports in lanes_claims/life_sources; red-first tests.
- backend CI job installs Chromium before the floor; workflow audit comments; docs updated; new workflow test.
- land-75 regression in backend/app/http_compression.py: `_AcceptEncodingPreference` copied scope, hiding `scope["route"]` from outer HttpSpanMiddleware (every span recorded `/{unmatched}`; CI PR verify-fast red on test_telemetry_defaults). Mutates headers in place; test isolated to this process's own telemetry file.

## Next command
- Fresh-clone proof at tip D (workflow steps, TDTOBS_PROFILE=laptop-solo): land-check db5085eb, land-check 9c079cb3b, land-suite.
- Update worklog with exact outputs, rederive, final checks (verify-changed, sizes, static_delta, seam, log-lint, tip-audit).

## Open question
- Push base 9c079cb3b selected 644 python files; CI push run killed at the known 600 s/4000 MB observer cap
  (artifact run 20261218T070739: 4790 passed/1 failed/128 skipped, receipt exit 124, 599.5 s). Record local result; do not edit the cap.
