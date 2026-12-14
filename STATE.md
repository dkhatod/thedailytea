# STATE — lane `session-adapters` (worktree `/tmp/wt-adapters`)

**Last thing that worked** (`harness/session/schema.py`, `telemetry.py`, `receipts_rows.py` import and run):
`python3 -c "from harness.session import receipts_rows; r=receipts_rows.load(.../receipts.jsonl)"
→ 85 rows, 0 bad, pin {bytes 24157, sha256 441c95273108f40e}`, `problems(row) == []`.

**Scope, after the owner's change:** no harness emitters in this repo. The schema is a contract a
reader **accepts**; the reader prints `NOT MEASURED` when no source is installed; the `receipts`
adapter is ours; the utilization study is the main event. `evidence/session/mine.py` keeps the pi
parse as the reference implementation a plugin is checked against.

**Next command:** `uv run python -m harness.session.report` (after `report.py` lands) —

**Open question for the owner:** the guard writes no `lane` on 84 of 85 rows, so the lane join key
resolves for 1. Fixing it is one `--lane` in `scripts/memguard.sh`; out of this lane's scope.

**Known gap:** receipts live in `<checkout>/.cache/…/runs/receipts.jsonl`, so `/tmp/wt-adapters`
has none — the report in this worktree must be pointed at the shared checkout's lake
(`--receipts`), and it says NOT MEASURED when it is not.
