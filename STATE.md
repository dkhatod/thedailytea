# STATE — lane/green-base

**Next command:** `cd /tmp/wt-green3 && uv run pytest harness/tests/test_visibility_federation.py harness/tests/test_visibility_honesty.py -q --timeout=60 -p no:randomly` (rows 2/3, the `receipts=` pins).

**Last thing that worked:** full baseline measured — `uv run pytest scripts/tests -q --timeout=60` → `4 failed, 793 passed in 136.05s`:
`test_report.py::test_the_committed_page_is_current` (row 8) and `test_verdict_end_to_end.py` ×3 (rows 4–6).
`harness/tests/test_primitive_duplication.py::test_no_file_under_scripts_gained_a_raw_runner` is red (row 1, 4 files).
Rows 2/3 are red in `harness/tests/test_visibility_{federation,honesty}.py`, NOT in `scripts/tests` — the brief's
inventory puts them in the wrong suite. `test_verify_shard` passes (row 7 is a flake, not a standing red).

**Open question:** none blocking yet.

**Dead ends:** `git coworktree add /tmp/wt-green -b lane/green-base` fails — `/tmp/wt-green` and `/tmp/wt-green2` are
other lanes (green-tip, green-reds) and `lane/green-base` already existed at the base sha with 0 commits (a prior
attempt of this lane died before `git add`). Working in `/tmp/wt-green3` on the existing branch.
