# STATE — lane `lanes-split` — COMPLETE

Base `1084f1eaa`; branch off main `27c2b20dc`. Worktree `/tmp/wt-lsplit`.
Tooling: macOS has no `timeout`; `/tmp/bin/timeout` (a perl `alarm` shim) supplies one.

## Final measured state (the numbers in the commits above drifted by 4 lines)

Library, 773 → 910 across five modules, all under the 700 ceiling:
  scripts/lanes.py          116   the command line
  scripts/lanes_claims.py   345   claim/check/listing/release + what may be claimed + the claim kit
  scripts/lanes_ledger.py   259   resolution, identity, reading a row, how old, does it still hold
  scripts/lanes_stale.py     89   when it lapses, in words + prune
  scripts/lanes_content.py  101   the bytes behind the names

Tests, 876 → 1009 across six modules + one fixture:
  scripts/tests/lanes_harness.py       103   the scratch clone and four helpers
  scripts/tests/test_lanes.py          301   seams 1·2·7
  scripts/tests/test_lanes_content.py  220   seam 8
  scripts/tests/test_lanes_check.py    124   seam 3
  scripts/tests/test_lanes_refuse.py    89   seam 5
  scripts/tests/test_lanes_release.py   88   seam 6
  scripts/tests/test_lanes_prune.py     84   seam 4

The +4 lines over the commits' bodies are the `# pyrefly: ignore[missing-import]` comments on
sibling imports, which every other script in this repo carries.

## Verified at this revision

- `pytest scripts/tests/test_lanes*.py -q` → **44 passed** (identical to unsplit); plus
  `test_verdict_base` + `test_claim_kit` → **79 passed** together.
- `ruff check` + `ruff format --check` clean on 15 touched files; `pyrefly` → 0 errors on 13.
- `check_sizes --changed 1084f1eaa` → **0 over budget, 0 over ceiling** (11 of mine, 21 on branch).
- `make explain` → **0 unclassified**.
- Parity `bash …/lanes-split/parity.sh after` vs `before`: 8/8 sections identical after masking the
  clock/age/pid/sha and the surveyed-corpus counts (698→703 test files, 2479→2502 concepts — the
  claim kit measures the tree it surveys, and the tree gained five modules).
- `check_doc_citations` / `check_doc_headings` / `check_doc_freshness`: green.

## Next command

Nothing owed. If this lands: `git merge --ff-only lane/lanes-split` from main.
