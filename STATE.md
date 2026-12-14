# STATE — lane dead-recovery

**Where:** `/tmp/wt-dead` on `lane/dead-recovery`, base `1084f1eaa` (never `origin/main`).
**Prize:** 533 uncommitted lines from four lanes the ~16:20 crash killed, carried
from `harness-local/agent-workflow/evidence/recovery/dirty/*.patch`.

## Next command

```sh
# claim-blobs is committed. Next lane, in this order:
git apply --3way <repo>/harness-local/agent-workflow/evidence/recovery/dirty/testable-seams.patch
uv run pytest scripts/tests/test_verdict_base.py scripts/tests/test_verdict_sources.py scripts/tests/test_static_delta.py -x -q
```

## Per-lane state

| lane | apply | own test | make verdict | commit |
|---|---|---|---|---|
| claim-blobs (365) | clean --3way | 44 passed 4.68s | running | yes |
| testable-seams (168) | pending | pending | pending | pending |
| slack-owner (62) | pending | pending | pending | pending |
| green-reds (11) | pending | pending | pending | pending |

## The last thing that worked

`git apply --3way claim-blobs.patch` → 4 files clean, then
`uv run pytest scripts/tests/test_lanes.py -x -q` → **44 passed in 4.68s** on the
patched tree. The salvage is byte-identical to the dead worktree: the patch-id of
`dirty/claim-blobs.patch` equals the patch-id of `git -C /private/tmp/wt-blobs diff HEAD`
(`e08f15ce51d469c5cbb2b90bb532484d60f7ca05`).

## Open question

`Makefile` is claimed by two other live lanes (`harness-docs` since 13:25,
`worktree-truth` since 13:26) while `dead-recovery` holds it. claim-blobs' Makefile
hunk is the `make lanes` help text (5 lines), so the collision is cosmetic, but the
landing should be told.

## Bounded commands only

`timeout`/`gtimeout` are **not** on this PATH (`command -v timeout` → empty), so every
command is capped by `subprocess.run(..., timeout=…)` from a Python driver instead.
