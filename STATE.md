# STATE — lane `lanes-split`

Base `1084f1eaa`; branch off main `27c2b20dc`. Worktree `/tmp/wt-lsplit`.
Tooling: macOS has no `timeout`; `/tmp/bin/timeout` (a perl `alarm` shim) supplies one.

## Next command

`make evidence REL=worklogs/lanes/lanes-split.md` after writing the worklog, then the report.

## Open question

None blocking. The one judgement call to state in the report: `check_sizes` counts *files*, so a
split trades one 700-line file for five smaller ones — the ceiling passes because responsibility
moved, and `docs/lanes.md`'s "Where the code lives" now names the five owners.

## Last thing that worked

`scripts/tests/test_lanes.py` (876) is split into six modules over one fixture:
`lanes_harness.py` 108 · `test_lanes.py` 308 · `test_lanes_content.py` 226 · `test_lanes_check.py`
135 · `test_lanes_refuse.py` 103 · `test_lanes_release.py` 102 · `test_lanes_prune.py` 97.
`pytest scripts/tests/test_lanes*.py` → **44 passed** (same as unsplit), `ruff check`/`format`
clean, `pyrefly` 0 errors on all thirteen touched files, `check_sizes --changed 1084f1eaa` →
**21 changed files, 0 over budget, 0 over ceiling**, `make explain` → **0 unclassified**,
`check_doc_citations`/`headings`/`freshness` green. Parity: all six `make lanes` answers identical
before/after except the claim kit's surveyed-corpus counts (698→703 test files, 2479→2502 concepts).
