# STATE — `land/queue7` (landing pass 7)

**Branch:** `land/queue7`, cut from **`f8951810b`** (= pass six merge 1, `lane/tables-verify`) — verified
`git rev-parse`.
**Worktree:** `/tmp/wt-land7` (changelog 31: a second worktree because a background job was reading
`/tmp/wt-land6`). Shared evidence:
`/Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow/evidence/landing-7/`.

## Premise corrections, measured before the first merge (they change the plan)

1. **`evidence/worklogs/lanes/landing-6.md` does not exist anywhere on this machine.** The worklog the
   brief points at for the family decision and the four classified conflicts is absent; the
   classification *is* on disk, one commit deep, inside **`/tmp/wt-land6/STATE.md`** (commit
   `ba79f9372`, "merge 1's four gates and the resolution map for merge 2"). Proved:
   `ls /Users/dkat/Documents/cs/tea-pgstack/evidence/worklogs/lanes/` → 5 files, no `landing-6.md`;
   `grep -rl landing-6 --include=*.md /Users/dkat/Documents/cs` → 0 hits. Ruling 1 says to reuse the
   classification, so the classification is reused **from its only home** — the lander's own STATE.
2. **`docs/harness/HEAD.md` is the right path** (tracked, 9340 B) and `briefs/HEAD.md` is the
   `harness-local/` copy; both exist on disk, the tracked one is the standard. Read from the tracked page.
3. **Pass six did not stop at merge 1.** `git log --oneline land/queue6` →
   `1d3d8af9d docs(concepts): regenerate after the claims merge` on top of
   `88a9ef985 land(lane/claims-gate) …`. So merge 2 of my order **already exists on a sibling branch**
   whose ancestry contains my base. Two consequences: the four conflicts are already classified (good),
   and my merge will be **diffed against `88a9ef985`'s tree** as an independent check that the
   resolution reproduces — a landed commit with no recorded gate run is not a verification.
4. **`lane/cap-derive` is not "`STATE.md` only"**: `git diff --stat` → `STATE.md`, `conftest.py`,
   `pyproject.toml`, `backend/tests/test_curated_opener.py`, `backend/tests/test_curated_spine.py`.
   That is the 300 s SIGALRM finding it owns; the merge *conflict* is what should be `STATE.md` only.

## Environment facts (measured here)

- `rg` → `/Users/dkat/.pi/agent/bin/rg` (present in bash; changelog 28 says check where the search runs).
- `timeout`/`gtimeout` → **absent**; `/tmp/tmo N <cmd>` = `perl -e 'alarm shift; exec @ARGV'` (exit 142).
- `uv` `/opt/homebrew/bin/uv`, `python3` `/opt/homebrew/bin/python3`, `.venv` absent until first `uv run`.

## ORDER (stop after two)

1. `lane/claims-gate` — 4 commits. Pre-flight `merge-tree --write-tree f8951810b lane/claims-gate` →
   **exactly 4 conflicts**: `STATE.md`, `docs/concepts.md`, `harness/bin/claims.py`,
   `scripts/explain_targets.py`. Matches landing-6's classification, so it is reused, not re-derived.
2. `lane/cap-derive` — 2 commits, owns the 300 s SIGALRM flake finding.

## Ruling 1 — the `pieces.py` budget entry (`scripts/size_budgets.json`)

`backend/app/curated/flow/pieces.py` 694 at base → **701** after merge 1, and `f8951810b` wrote **701**
into the budget in the same range, so `check_sizes` says "named debt, not growth" for growth.
**Revert the entry to 694** in its own commit that says why, and let the gate report the truth.
Not splitting `pieces.py` here (own lane).

## Progress

- **merge 2 `8384ebb9d`** — `lane/claims-gate`, 4 commits, 8 files, +445/−21. The four conflicts
  resolved from the recorded classification and each re-checked:
  `STATE.md` `--ours` · `claims.py` `--ours` (base's `isinstance(ident, str)` guard) ·
  `explain_targets.py` `--ours` **because the row already exists** — `NON_GATES` moved to
  `scripts/explain_non_gates.py` in the census-split, so the branch's insertion is a duplicate here
  and only its `--lane` sentence is new, folded into that row · `docs/concepts.md` `--ours`, then
  `scripts/concepts.py --write` (`852607ff7`: 1146→1147 shared, 1351→1359 single-consumer,
  2497→2506 indexed).
  **Rerere had replayed a resolution that dropped the census row** ("Staged 'scripts/explain_targets.py'
  using previous resolution" — and `grep -c 'target="claims"'` on it was 0). A replayed resolution is
  a claim, not evidence; the row is there because it was measured, not because git said so.
  Gates on this tree: `make explain` → 67 targets · 24 with an entry · 1 alias · 42 declared
  non-gate · **0 unclassified**, DELETION QUEUE (26), NOT YET AUDITED (0), exit 0;
  `check_sizes --changed 1084f1eaa` → 139 changed, **0 over budget**, 11 over ceiling, exit 0;
  `static_delta --base 1084f1eaa` → **PASS**, 0 introduced / 0 pre-existing / 0 fixed, exit 0;
  `pytest harness/tests/test_claims.py scripts/tests/test_briefs_lint.py` → 27 passed, 1 skipped
  (the briefs gate skips outside a versioned `harness-local/`); `scripts/tests/test_explain_targets.py`
  + `harness/tests/test_cli_split.py` → 35 passed (12.2 s); `make claims ARGS='--score --lane
  claims-gate'` → 2 rows, 100 %, exit 0 (the capability the merge claims, exercised).
  Cross-check: `git diff 88a9ef985 -- <the four files>` **empty** — this reproduces the tree pass six
  landed as `88a9ef985`, whose gates were never recorded.
- **ruling 1 applied, `b56efd8c6`** — `scripts/size_budgets.json` pieces.py 701 → **694**. Same input,
  two verdicts: before, `0 over budget` and pieces.py in "named debt, not growth"; after,
  `pieces.py: 701 lines, budget 694` · `1 over budget` · exit 1. The 7 lines are kept (import 1 +
  `POURED` edit 0 net + placement branch 6 = +8/−1); the ceiling is not. Owner: the `pieces.py`
  split lane.
- **`TDT_VISIBILITY_HOME`** (retired name): checked where the tests run — the four files this merge
  runs name it 0 times, and neither `VISIBILITY_HOME` nor `TDT_VISIBILITY_HOME` is set in this
  shell, so none of these greens came from the shared lake.

## Next command

`git merge --no-ff lane/cap-derive` — pre-flight `merge-tree` says one conflict, `STATE.md` only.
