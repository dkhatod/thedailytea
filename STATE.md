# Lane surface-ratchet — state

Adds the surface ratchet inside `scripts/tests/test_explain_targets.py` (same file, no new verb, no Makefile
edit): `SURFACE_PINS` targets ≤ 109, deletion_queue ≤ 31, unaudited ≤ 1, read through
`explain_targets.tree_census(GATE_IDS)`, `explain_targets.deletion_queue(PROVENANCE)` and `row.unaudited`; growth
fails with the way out in the message.
Base: `7d95332c6` (origin/land/final5). The file is at exactly its budget (229/229), so four stale/verbose
docstrings were tightened to make room; no test was removed or moved.
Next command: `make tip-audit ARGS=--require-tip`, then re-derive at the final commit.
