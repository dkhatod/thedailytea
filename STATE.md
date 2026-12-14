# STATE — lane `lanes-split`

Base `1084f1eaa`; branch off main `27c2b20dc`. Worktree `/tmp/wt-lsplit`.

## Next command

`bash harness-local/agent-workflow/evidence/worklogs/lanes/lanes-split/parity.sh after` then
`diff` against `parity-before.txt`; then split `scripts/tests/test_lanes.py` (866 lines) by the
eight seams it already numbers, with the fixture moved to `scripts/tests/lanes_harness.py`.

## Open question

Whether the six content tests belong with the claim seam or in their own module: they are the
claim-blobs behaviour, so they are their own module (`test_lanes_content.py`) unless it makes
`test_lanes.py` the odd one out.

## Last thing that worked

`scripts/lanes.py` is split into five modules, each owing one behaviour:
`lanes.py` 110 (CLI) · `lanes_claims.py` 351 (claim/check/listing/release + what may be claimed)
· `lanes_ledger.py` 214 (resolution, identity, exit contract) · `lanes_stale.py` 152 (ages,
staleness, prune) · `lanes_content.py` 106 (the bytes behind the names). `ruff check` clean,
`pytest scripts/tests/test_lanes.py` **44 passed** — the same count as unsplit.
