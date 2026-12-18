# STATE — lane/ci-red-after-land77-1

## Done
- E501 fix in scripts/tests/test_skip_guard.py:105 (comment moved above `parts.append`; lines <=100).
- static_delta --base 3b048f13b: PASS, new 0, pre-existing 10 (was ruff: 1 introduced E501 at 8b4a44baa).

## In flight
- CI-like fresh-clone pytest run at /tmp/cr77-fresh/repo (CI=true, 4 workers, no .env/harness-local/
  node_modules, TEST_DATABASE_URL set to closed port, ripgrep on PATH) → /tmp/cr77-fresh/ci-like-run.log
  (land_check --suite; ~12 min; observer logs under .cache/tdt-visibility/runs/<id>/logs/).

## Next command
- Read /tmp/cr77-fresh/ci-like-run.log + observer stderr.log; capture the failing nodeids/assertions.

## Open question
- Which 2 tests fail under CI env? Suspicion: env (CI=true/TEST_DATABASE_URL/MAKEFLAGS/COMPARE_BASE)
  or 4-worker load flake.
