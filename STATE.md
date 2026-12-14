# STATE — lane `claims`

Worktree `/tmp/wt-claims2`, branch `lane/claims`, base `27c2b20dc` / `1084f1eaa`.

## Last thing that worked
`claims.jsonl` written with the five seed rows (3 forward, 2 `backfilled:true` with the reason).
`make lanes --claim` accepted all five paths.

## Next command
Write `harness/bin/claims.py` (list/--expired/--judge/--score/--check) + `harness/tests/test_claims.py` red first.

## Open question
`--check`'s retro-fit guard compares `written` to the first commit touching any `implements` path.
A row whose target is absent (forward-looking) is *guard-inactive* and says so — visible, not silently green.

## Findings that change the brief
- `PIONEER.md` does not exist; the design page is `harness-local/agent-workflow/PIONEER-STANDARD.md`.
- `make scorecard` and `scripts/impact_gate.py` are NOT PRESENT on this base (unlanded) → rows 1 & 3 cannot be judged tonight.
- `timeout` is missing on this machine → `perl -e 'alarm N; exec @ARGV'`.
- `/tmp/wt-claims` was already taken by lane/claim-prune → this lane is at `/tmp/wt-claims2`.
- `lane/claim-*` branches are *path* claims (`scripts/claim_kit.py`), a different sense of "claim". No overlap.
