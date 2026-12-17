# STATE — lane/ci-owner-tests-red

**Next command:** implement the two changes (census land-ref fix; tests_reds legibility), then
`make tests FILES="scripts/tests/test_tests_cmd.py scripts/tests/test_land_check.py ..."` and
the Linux container re-run (`docker run … ubuntu:24.04`).

**Open question:** none blocking.

**Checks to run at the tip:** `make tip-audit ARGS=--require-tip`, `make log-lint`, `rederive.py`.

**Last thing that worked:** reproduced the CI red on Linux (ubuntu:24.04 container via OrbStack):

- 20-file set at `4be8047f5` (base `3ba49ad90`): 245 passed, 2 failed. One is the container's
  missing `tzdata` (`test_script_cli_imports`: zoneinfo Europe/London); the other is the real red.
- 34-file set at `3ba49ad90` (base `9b69d8f89`) with `tzdata`: **1 failed, 548 passed, 1 skipped**:
  `scripts/tests/test_projection_census.py::test_the_header_names_the_sha_the_numbers_were_measured_at`
  — `git merge-base HEAD land/final5 failed: fatal: Not a valid object name land/final5`.

Cause: the test hardcodes the local branch `land/final5`. GitHub's checkout (and any detached
checkout) only has `origin/land/final5`.
