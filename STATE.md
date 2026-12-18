# STATE — lane/pr-base-fallback-fit-1

## Done
- Worktree created at floor 8b4a44baa (`git coworktree add -b lane/pr-base-fallback-fit-1 /tmp/wt-pbff1 origin/land/final5`).
- Read HEAD/HOWTOs, brief, reviews, land_check.py, verify_changed.py, verify_stages.py, Makefile, CI verify.yml.
- Prep: fresh clone for CI-like measurement of `verify_changed.py --base db5085eb` and `make land-check BASE=db5085eb`.

## Next command
Fresh clone at 8b4a44baa + uv sync --locked + npm ci + disposable migrated test DB; run verify-changed --base db5085eb and land-check bounded, recording per-stage seconds and KIT_GUARD peak vs 6144 MB.

## Last thing that worked
Worktree and shared harness-local paths verified; postgres accepting connections; host load captured. No measurement yet.

## Open question
Does the PR-base whole-suite fallback fit land_check's 900 s owner-tests cap and 6144 MB KIT_GUARD? Host load at start: high (~24/62/78 on 18 cores); CI is 4 vCPU.
