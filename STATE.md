# STATE — lane/ci-green-after-land75-1

Floor: 08386e4eb (origin/land/final5). Goal: PR #129 CI green.

## Next command
- Reproduce the 2 test_lanes reds in a fresh clone at 08386e4eb (`git clone --shared` + `uv sync --locked`, no harness-local).
- Then inspect verify_changed frontend fallback + Makefile tests-fe and fix CI env/fallback.

## Open questions
- Why does test_lanes pass locally and fail in a fresh clone? Suspect shared_checkout pointer (.git/tea-shared-checkout) or HOME/tmp env; reproduce first.
- Which exact frontend fallback caused owner-tests exit 2 on push BASE=9c079cb3b? Check diff 9c079cb3b..08386e4eb.

## Last thing that worked
- Worktree created via coworktree; refs read; CI run views captured.
