# STATE — lane claim-kit-verbs

**Done, committed at `8cb82c817`.** Waiting for nothing; the lane is complete pending the lander's pass.

**Next command if you pick this up:** `uv run python scripts/claim_kit.py --dry-run docs/lanes.md` (prints one line today;
a second the day `make fact` lands).

**Base:** `land/queue5` @ `eec61e9a9` — queue5 exists locally and CONTAINS `origin/land/queue4` @ `d86d33e31` + 3 commits.
**Files:** claim_kit.py, lanes_claims.py, lanes.py, tests/test_lanes_claim_verbs.py (18 tests), docs/lanes.md.
**Contention:** lane `lifecycle-wire` also claimed `scripts/lanes_claims.py`; my edit there is +22/−7 lines in `discovery()`.

**Open question for the lander:** `static_delta --base 1084f1eaa` reports 3 findings in `scripts/explain_targets.py` and
`scripts/tests/test_explain_provenance.py` — byte-identical to `eec61e9a9`, so they belong to queue5's census-split
commits, not to this lane.
