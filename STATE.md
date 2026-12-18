# STATE — lane/pending-lanes-path-1

## Now
- Red-first test committed: `scripts/tests/test_lanes_pending.py` (8 tests failing; no pending answer yet).
- Next command: implement `pending()` in `scripts/lanes_ledger.py`, call it from `lanes_claims.claim` after `discovery`.
- Open question: none; helper lives in `lanes_ledger.py` because `scripts.toml` ceiling (196/196) forbids a new top-level script and `lanes_claims.py` has 8 lines of headroom.

## Last thing that worked
- `git coworktree add -b lane/pending-lanes-path-1 /tmp/wt-plp1 origin/land/final5` at 08386e4eb.
- Red test run: 8 failed (expected) — `PENDING_CAP` absent, no pending output.
