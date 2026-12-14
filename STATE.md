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

## Next command

`git merge --no-ff lane/claims-gate` and resolve the four from the recorded map.

## Progress

- (nothing merged yet; base gates being measured)
