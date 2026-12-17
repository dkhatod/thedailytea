# STATE — lane/comment-gate

**Next command:** `uv run python scripts/rederive.py` at this commit (census, EXPECTED, reachable counts, report, stamps), then commit the pins, then `make tip-audit ARGS=--require-tip`.

**Open question:** whether `make walls-refresh` signs all four walls green here (the land-suite receipt is the lander's).

**Last thing that worked:** `uv run python scripts/sabotage.py --only comments-changed-unmarked` → BITE (red: `scripts/verify_tally.py:29: unmarked comment added`); `uv run pytest scripts/tests/test_check_comments.py` 19 passed; `make explain ARGS=check-comments` renders.
