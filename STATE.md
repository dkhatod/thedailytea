# STATE — lane `claims`

Worktree `/tmp/wt-claims2`, branch `lane/claims`, base `27c2b20dc`.

## Last thing that worked
`make claims` (list / --expired / --judge / --score / --check) + `claims.jsonl` (5 predictions,
1 outcome), 18 tests green, ruff clean, check_sizes 0 over budget. All five proofs captured in
`evidence/claims/proof-*.txt`.

## Next command
`make claims ARGS=--score` → the report. Nothing is half-built.

## Open question
Rows 1, 3, 4, 5 expire 2026-12-21 judged by nothing but their own expiry. Row 4 needs the
pytest-receipts lane to land a `pytest11` hook; the row fails by default if it does not.

## Deleted / not done
- `_git_root()` was added after the guard silently read `/tmp` as the repository (a silent pass).
- A by-line-number `sed` rewrite of my own file mangled 6 regions; see the worklog, it cost ~10 min.
- No `verify-fast` / `verify-full` run: the standard forbids it in a lane, and the change owns 2 files.
