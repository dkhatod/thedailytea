# STATE — lane `claims`

Worktree `/tmp/wt-claims2`, branch `lane/claims`, base `27c2b20dc`.

## Last thing that worked
`harness/bin/claims.py` (list/--expired/--judge/--score/--check) + `make claims`, 17 tests green,
4 mutation proofs (confidence / retro-fit / appended outcome / expiry-scores-failed each caught by
its own named test). Claim `capacity-kill9-flock` judged **held**: median 0.179 s, max 0.207 s over
5 reps, in `<evidence>/claims/kill9-flock-result.json`.

## Next command
`make claims ARGS=--score` then write `docs/claims.md`.

## Open question
Whether `scorecard` / `impact-gate` land before 2026-12-21 so rows 1 and 3 can be judged at all.
Row 4 (pytest receipts) measured **0 receipts** on this base: no `pytest11` plugin, so the receipt
comes from `run_core.py`, not from a bare pytest. It stays open — absence of the instrument is not a
failed mechanism — and its expiry is the backstop.

## Findings that change the brief
- `PIONEER.md` does not exist; the design page is `harness-local/agent-workflow/PIONEER-STANDARD.md`.
- `make scorecard` and `scripts/impact_gate.py` NOT PRESENT on this base → rows 1 & 3 unjudgeable tonight.
- `timeout` missing on this machine → `perl -e 'alarm N; exec @ARGV'`.
- `/tmp/wt-claims` was taken by lane/claim-prune → this lane is at `/tmp/wt-claims2`.
- `lane/claim-*` branches are *path* claims (`scripts/claim_kit.py`), a different sense of "claim".
- `reserve()` leaves its `waiting-*.json` marker behind after the waiter acquires (seen in all 5 reps).
