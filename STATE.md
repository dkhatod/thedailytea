# STATE — lane/comment-gate

**Next command:** write `scripts/tests/test_check_comments.py` (red-first), then `make check-comments` wiring.

**Open question:** which registry rows the new gate needs (selftest.toml glob, explain_gates, census, sabotage catalogue) — discovered by running the owning tests.

**Last thing that worked:** `uv run python scripts/check_comments.py --report` → backend 10202 · scripts 3996 · harness 2390 · evidence 33 · frontend 6234 · other 471 unmarked comments; pins written to `scripts/comment_pins.json`; exit 0.
