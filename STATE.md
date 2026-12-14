# STATE — lane/green-base

**Next command:** `cd /tmp/wt-green3 && make reds ARGS="--from /tmp/after-full.xml"` (needs a **clean** tree:
`make reds` exits 2 on a dirty one, by design). The full discovery run is in flight as this was written:
`uv run pytest scripts/tests harness/tests -q --timeout=180 --continue-on-collection-errors --junitxml=/tmp/after-full.xml`
(`--continue-on-collection-errors` is required: `harness/tests/test_capacity.py` cannot import
`harness.core.capacity`, and without that flag pytest writes no report at all).

**Last thing that worked:** the eight reds are fixed and each is a commit —
`356b7418d` (rows 1–6), `168bf4bfd` (row 7), `d22dc9995` (row 8, the page), `e3c25a897`/`fb34cb904`
(the census split and the size budgets). `make reds` exits 1 with `UNTRACKED (new)` on a base-tree report and 2 on a
dirty tree; both exits were run, not reasoned about.

**Open question:** `harness/tests` at this base **cannot collect** — `56e751e71` landed `test_capacity.py` without
`harness/core/capacity.py` (that module is at `3d4791e55`, another branch). It is ledger row
`capacity-module-missing` (`accepted`, owner capacity lane, expiry 2026-12-16). Landing their module here would be a
scope change; deleting the 18 rules their commit adds is worse. If the next lane sees that row expired, land the module.

**Also found, not in the brief:** `harness/tests/test_capacity.py` carries 5 ruff findings + a format drift (row
`capacity-static-debt`, same owner, expiry 2026-12-21); `briefs/HEAD.md` is 6 583 B, over the read-first cap, and
`green-base.md` has no MEASUREMENT marker (`make briefs-lint`: 56 briefs, 24 need work — pre-existing).

**Dead ends:** `/tmp/wt-green` and `/tmp/wt-green2` belong to other lanes and `lane/green-base` already existed at the
base sha with 0 commits (a prior attempt died before `git add`) — this lane works in `/tmp/wt-green3`. A "before" junit
cannot be built by restoring base test files only (row 1's red is in the *sources*); it needs a base tree
(`/tmp/wt-base`, already detached at 1084f1eaa).
