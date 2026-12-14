# STATE — lane `lanes-split`

Base `1084f1eaa`; this branch is off main `27c2b20dc`. Worktree `/tmp/wt-lsplit`.

## Next command

`cd /tmp/wt-lsplit && PATH=/tmp/bin:$PATH timeout 300 uv run pytest scripts/tests/test_lanes.py -q`

## Open question

Where the seam between *claims* (claim/release/TTL/`--check`) and *resolution* (paths → holder) really
is: `mine()` and `owner()` are used by both. Splitting by who calls them, not by keyword.

## Last thing that worked

The salvaged claim-blobs work is in place unmodified: `scripts/lanes.py` **773** lines,
`scripts/tests/test_lanes.py` **866** lines (both over the 700 ceiling), with `Makefile` help text and
`docs/lanes.md` hunks applied cleanly on this base. Nothing split yet.
