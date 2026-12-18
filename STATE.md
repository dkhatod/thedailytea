# STATE — lane/ci-green-after-land75-1

Floor: 08386e4eb (origin/land/final5). Branch: lane/ci-green-after-land75-1.

## Next command
- Fresh-clone proof at lane tip (workflow steps + TDTOBS_PROFILE=laptop-solo to mirror a 4-vCPU runner):
  `make land-check BASE=db5085eb`, `make land-check BASE=9c079cb3b`, `make land-suite`.
- Then update worklog with the proof outputs, rederive, and run final checks.

## Open questions
- `BASE=9c079cb3b` selects 642 python test files; under the 600 s / 4 000 MB `make tests` observer
  cap (known record, do not edit land_check's cap) the local 4-worker run may hit the timeout. Record
  the exact exit, never mask it.
- `BASE=db5085eb` python fallback is `make verify-fast`, owner-tests step timeout 900 s; record.

## Fixed
- census test no longer leaks `sys.modules['evidence']` namespace (6 modules); lanes_claims and
  life_sources import `from scripts import evidence`; tests in test_lanes/harness test_life.
- backend CI job installs Chromium before the floor; workflow comments audit all jobs; doc updated;
  new check `harness/tests/test_verify_jobs_browser.py`.
