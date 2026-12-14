# STATE — `land/batch` (the landable queue, six merges)

**Branch:** `land/batch`, cut from **`land/final` @ `330aa53fd`** (verified `git rev-parse HEAD` in
`/tmp/wt-batch` before the first merge). Worktree `/tmp/wt-batch` (`git coworktree add`). Shared
evidence: `/Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow/evidence/landing-batch/`.
**Head at the end of the pass: `31d369b0f`.**

**Why `330aa53fd` and not `052fb1d8a`:** `land/battery` is four commits ahead (three `fix(reds)` +
one `wip(battery-reds): STATE`), it is **local-only** — `git branch -r --contains 052fb1d8a` is
empty — and it does not touch the one file both candidate bases are red on. The brief conditions the
newer head on *pushed* and *clean*; this head is neither pushed nor verified, so the verified
converged head wins. Its one relevant fix (`7c78fd488`, the stale `UNLANDED` row) is recorded below
as a **base red another lane owns**, not as this pass's work.

**Two base-owned reds, measured at `330aa53fd`, not this pass's to fix:**

| gate | at base | proof it is base-owned |
|---|---|---|
| `check_sizes --changed 1084f1eaa` | **1 over budget**: `pieces.py` 701 / budget 694 | empty diff on that file from every merge (`git diff 330aa53fd..HEAD -- …/pieces.py` prints nothing) |
| `static_delta --base 1084f1eaa` | **FAIL**, `sizes: 1 introduced` — that same row; ruff 0/0, pyrefly 0 introduced / 14 fixed | same |
| `test_lanes_claim_verbs` / `test_explain_provenance` | 1 red each | reproduced **byte-identically** at base in `/tmp/base-probe` (`git archive 330aa53fd`); the first is fixed on `land/battery` by `7c78fd488` |

## The six landings, and the one refusal

| # | branch | merge sha | gates |
|---|---|---|---|
| 1 | `lane/prove-sync` (= `lane/standard-sync`, same sha) | `ed3fcd194` | explain 0 unclassified · sizes 1 over (base-owned) · static base-owned · `test_harness_docs` 10 passed |
| 2 | `lane/blob-record` | `3343586b3` | explain 0 · sizes 1 over (base-owned) · static base-owned · `test_visibility_blobs` 6 passed |
| 3 | `lane/one-home` | `2d7f81a27` | explain 0 (33 gates / 72 targets) · sizes · static base-owned · `test_briefs_lint`+`test_lanes_claim_verbs`+`test_harness_docs` 46 passed, 1 base red · `harness_docs.py --check` exit 0 |
| — | `lane/wire-or-retire` | `305efc1f6` **reverted** `da00a1d2e` | **BLOCKED**: 3 introduced static failures in `scripts/explain_targets.py` — a 400-char `declared=` string, E501 ×2 + format |
| 4 | `lane/green-reds` | `8a897c614` | explain 0 · sizes 1 over (base-owned) · static base-owned · `test_verdict_end_to_end` 10 passed · **also deleted the 12 superseded branches** |
| 5 | `lane/instrument-review` | `096a262d2` | explain 0 · sizes · static base-owned · additive (2 new files) |
| 6 | `lane/dethrone` | `a9bdefdb4` | explain 0 · sizes · static base-owned · `harness_docs --check` exit 0 · doc guards 43 passed + 1 red explained below |

Then two bounded repairs this pass owned, both with the red shown first:
`a190d5854` `fix(docs)` — the citation guard was red on the page the batch landed
(`INCREMENTAL.md:17` named a fabricated test id; 12 passed after), and `31d369b0f` `docs(harness)`
— changelog entries 38–40 (page 4 861 → 7 545 B, under the 8 192 B cut).

## Deletions (changelog 39)

All 12 SUPERSEDED branches verified with `git cherry land/batch <branch>` → **no `+`**, plain
`git branch -d` refused **12/12** ("not fully merged"), each tip's patch-id matched to the landing
that superseded it, then `git branch -d -f`. The table with every sha is in `8a897c614`'s message.

Not deleted: `lane/standard-sync` @ `1bdb09f03` — superseded twice over (`ed3fcd194` and
`lane/one-home`'s `4f3c95e75`) but its worktree `/private/tmp/wt-sync` holds it, and deleting
another lane's live checkout is not a lander's call.

## Re-derived landable count: 21 → 8

| class | n | which |
|---|---|---|
| landed this pass | 6 | prove-sync, blob-record, one-home, green-reds, instrument-review, dethrone |
| same sha, superseded | 1 | standard-sync (held by worktree) |
| content already in the head (diff vs `land/batch` = `STATE.md` only) | 3 | tables-shape-b, beta, capacity-profiles |
| refused, changelog 30 (own growth written into `size_budgets.json`) | 2 | dead-slack-owner, lake-verdict |
| blocked on its own static gate | 1 | wire-or-retire |
| **still landable** | **8** | tier-audit, no-logos-wip, proof-of-use (clean) · cover-register, deletions, selftest-env, value-ledger, ops (conflicts) |

`git worktree list | wc -l` → **204** at the end (199 when this pass cut its worktree; this pass owns
`/tmp/wt-batch`, the other four are concurrent lanes).
