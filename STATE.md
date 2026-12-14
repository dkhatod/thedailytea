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
