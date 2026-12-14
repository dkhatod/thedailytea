# STATE — `land/batch` (the landable queue, six merges)

**Branch:** `land/batch`, cut from **`land/final` @ `330aa53fd`** (verified `git rev-parse HEAD` in
`/tmp/wt-batch` before the first merge). Worktree `/tmp/wt-batch` (`git coworktree add`). Shared
evidence: `/Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow/evidence/landing-batch/`.

**Why `330aa53fd` and not `052fb1d8a`:** `land/battery` is four commits ahead (three `fix(reds)` +
one `wip(battery-reds): STATE`), it is **local-only** — `git branch -r --contains 052fb1d8a` is
empty — and its diff does not touch the one file both candidate bases are red on
(`backend/app/curated/flow/pieces.py`). The brief conditions the newer head on *pushed* and
*clean*; this head is neither pushed nor verified, so the verified converged head wins.

**Two base-owned reds, measured at `330aa53fd`, not mine to fix:**

| gate | at base | proof it is base-owned |
|---|---|---|
| `check_sizes --changed 1084f1eaa` | **1 over budget**: `pieces.py` 701 / budget 694 | empty diff on that file from every merge below |
| `static_delta --base 1084f1eaa` | **FAIL**, `sizes: 1 introduced` — `pieces.py`; ruff 0/0, pyrefly 0 introduced / 14 fixed | same |

So a per-merge pass is: `explain` 0 unclassified · `check_sizes --changed 1084f1eaa` still
**exactly one** over-budget row **and it is `pieces.py`** · `static_delta` introduces nothing
beyond that same row · the branch's own tests.

**The brief's queue has a correction (§39 applies to a queue entry).** `lane/prove-sync` and
`lane/standard-sync` are **the same commit series** — `git rev-parse` prints `1bdb09f03` for both
and `git diff` between them is empty. Landing both would be an empty second merge, so
`lane/prove-sync` lands (its worktree `/tmp/wt-prove` is the live one) and `lane/standard-sync` is
deleted in that landing as superseded. The sixth merge then comes from the 13 one-file conflicts.

| # | branch | conflict | state |
|---|---|---|---|
| 1 | `lane/prove-sync` | none | pending |
| 2 | `lane/blob-record` | none | pending |
| 3 | `lane/wire-or-retire` | none | pending |
| 4 | `lane/one-home` | none | pending |
| 5 | one-file conflict (cleanest) | TBD | pending |
| 6 | one-file conflict (cleanest left) | TBD | pending |

Resolutions, always: `STATE.md` → `--ours` (lane-private). Registry rows → **both rows kept**, in
the order the file's own comment gives, then that branch's gates re-run.
