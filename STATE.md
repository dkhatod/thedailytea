# STATE — lane `lanes-split`

Base `1084f1eaa`; branch off main `27c2b20dc`. Worktree `/tmp/wt-lsplit`. Tooling: `PATH=/tmp/bin:$PATH`
supplies a `timeout` (macOS has none).

## Next command

Split `scripts/tests/test_lanes.py` (876 lines, over the 700 ceiling) by the eight seams it already
numbers, with the fixture in `scripts/tests/lanes_harness.py`, then `check_sizes --changed 1084f1eaa`
must read 0 over budget, 0 over ceiling.

## Open question

Whether the claim-blobs `content` tests (seam 8) want their own module — they are one behaviour, so
they get one module unless that leaves `test_lanes.py` as a grab bag.

## Last thing that worked

Library split committed (`ea167fbb0`): `lanes.py` 115 · `lanes_claims.py` 342 · `lanes_ledger.py` 259 ·
`lanes_content.py` 101 · `lanes_stale.py` 89. `ruff check` + `format --check` clean on all five;
`pytest scripts/tests/test_lanes.py` **44 passed**; `check_sizes --changed 1084f1eaa` → the library
is green and only `tests/test_lanes.py` breaches. Consumers repaired: `verdict_base` (143 lines =
its budget exactly), `test_verdict_base`, `test_claim_kit`. Real defect caught by ruff F823 on the
way: `verdict_base.claimed()` has a local named `stale`, which the module import shadowed — the
local is now `drifted`.
