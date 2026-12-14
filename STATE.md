# STATE — land/queue6 (landing pass 6)

**Branch:** `land/queue6` from `origin/land/queue5` @ `6de507b4a` (verified `git rev-parse`).
**Worktree:** `/tmp/wt-land6` (`git coworktree add`). Shared evidence:
`/Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow/evidence/landing-6/`.

**Base census (verified before the first merge):** `67 make targets · 24 with an entry · 1 alias ·
42 declared non-gate · 0 unclassified`, `DELETION QUEUE (26)`, `NOT YET AUDITED (0)`.

## Family decision (made first, with proof)

`lane/tables-split` (21) ⊂ `lane/tables-shape-b` (27) ⊂ `lane/tables-verify` (29) by tree.
`git diff --name-status lane/tables-shape-b lane/tables-verify` → **`M STATE.md` only**.
`git cherry -v lane/tables-verify lane/tables-split` → **empty** (21/21 patch-equivalent).
`git cherry -v lane/tables-verify lane/tables-shape-b` → 2 `+`, both touching **`STATE.md` only**
(lane-private, changelog 20). **Land `lane/tables-verify`; DROP the other two as subsumed.**

## Order, stopping after three

1. `lane/tables-verify` — 29 commits, backend + render.
2. `lane/claims-gate` — 4 commits.
3. `lane/cap-derive` — 2 commits.

## Per-merge gates

`make explain` (0 unclassified) · `check_sizes --changed 1084f1eaa` (0 over budget) ·
`static_delta --base 1084f1eaa` (PASS) · the branch's own test files. Never `verify-fast`.

## Environment facts (measured here)

- **no `rg`** on this machine → `grep -r` (a zero from a missing tool is not a zero).
- **no `timeout`/`gtimeout`** → `/tmp/tmo N <cmd>` (`perl -e 'alarm N; exec @ARGV'`).
- `.venv` is absent in a coworktree; `uv run` creates it in ~2 s.

## Next command

`git merge --no-ff lane/tables-verify` (pre-flight said one predicted conflict set: `STATE.md` add/add).

## Progress

- **merge 1 `f8951810b`** — `lane/tables-verify`, 21 files, +2055/−118. Conflicts: `STATE.md` add/add
  only (resolved `--ours`, `git add`). Gates re-run on this tree:
  `make explain` → 67·24·1·42·**0 unclassified**, DELETION QUEUE (26), NOT YET AUDITED (0), exit 0;
  `check_sizes --changed 1084f1eaa` → **138 changed, 0 over budget**, 11 over ceiling, exit 0;
  `static_delta --base 1084f1eaa` → **PASS**, exit 0; 35 table tests passed (1.05 s), 8 width tests
  passed (0.11 s); render re-measured 68 blocks/0 table → 1 block `table`, 883 px at a646 & phone330,
  17 ruled `{1,2}`, 16 rows; base red `test_curated_style_fixture.py` = `1 failed, 33 passed` on BOTH.
- **pending:** consumer suite j355 (11 files) before merge 2 — it reads this worktree, so merging
  under it would make its green a green over a half-merged tree.

## Next command

`git merge --no-ff lane/claims-gate` → 4 predicted conflicts, all four already read:
`STATE.md` (add/add, `--ours`) · `docs/concepts.md` (two regenerated count lines → ours, then
`uv run python scripts/concepts.py --write` AFTER the commit) · `scripts/explain_targets.py` (pure
insertion of the `NonGate(target="claims")` block → additive) · `harness/bin/claims.py` (two fixes
for one pyrefly complaint: base's `isinstance(ident, str)` guard vs branch's `str(row.get("id",""))`
→ take ours, prove with `pyrefly` + `harness/tests/test_claims.py`).
