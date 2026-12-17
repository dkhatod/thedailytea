# Lane land-train-pass2 — state

Pass-2 on `lane/land-train` @ `4084304d0` (worktree `/tmp/wt-lt2`, branch `lane/land-train-pass2`).
No merge, no push.

Done: `test_a_moved_remote_stops_without_force` asserts the exact stop line
(`STOP: the remote origin/land/final5 moved: expected the floor <sha>`), not `"moved"` which the
pytest tmp path satisfied. New `scripts/tests/test_land_train_refusals.py` covers per-branch proof
exit 1, floor-check exit 1, tip-audit exit 1, push argv without `--force`/`-f`, and the moved
remote issuing no push argv at all (recorded through the injected runner).

Next: final checks at this commit (`make verify-changed BASE=4084304d0`, `check_sizes --changed
4084304d0`, `static_delta --base 4084304d0`, `make tip-audit ARGS=--require-tip`), worklog,
report. No merge, no push.

Last thing that worked: mutation proofs red (guard removed -> 2 failed, 21 passed; `--force` added
-> test_the_push_argv_is_a_plain_fast_forward_push failed), `make verify-changed BASE=4084304d0`
green (23 passed, static 7.7 s + tests 14.8 s).

Worklog: `evidence/worklogs/lanes/land-train-pass2.md` (lint-clean for this lane; repo `make
log-lint` stays red on 25 pre-existing tracked logs). Checks at 281694196: verify-changed green
(23 passed, 26.2 s), check_sizes 0 over, static_delta PASS, tip-audit 65/66 (suite receipt stale,
the lander's).
