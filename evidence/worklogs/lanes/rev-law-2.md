# rev-law-2 — work log

**Lane** `lane/rev-law-2` · **worktree** `/tmp/wt-revl2` (coworktree off `origin/land/reviews` @ `6d503521b`)
**Subject** the *content* of the law: `LAW-QUEUE.md` §38–65 against the tree at that head. Review-only —
no product file changed, no rule edited, no fix landed.
**Deliverables** `evidence/reviews/law.md` (8 177 B ≤ 8 KB) + 2 rows in `evidence/reviews.jsonl` (`grid: "law-2"`).
**Commits** `a0804f5dd` (page + rows, pushed) → `e43060757` (amend: §64 measured, two byte-trims, one count fixed).

## Where I started

`git coworktree add /tmp/wt-revl2 -b lane/rev-law-2 origin/land/reviews` → `6d503521b`, verified with
`git log --oneline -1` before reading a line. `command -v rg` → `/Users/dkat/.pi/agent/bin/rg` (a shim, which
is itself §47's trap). Every command under 300 s; no suite run; the ledger checked with
`python3 scripts/reviews.py --check` (rc 0).

**A commit at ~9 min, deliberately, before the second half of the sweep.** The previous lane (`rev-law`) left
zero commits and this subject was briefed twice; a smaller true page pushed early beats a complete page
unpushed. `e43060757` then amended the same two files with the §64 measurements.

## What the method bought

- **Absence proven against the sha, never the worktree** (§38, used as the rule instructs):
  `git ls-tree -r --name-only origin/land/reviews | grep -E 'quick\.py|capacity_profile\.py|reap\.py|harness/core/search\.py'`
  → **0 hits**, and `git show origin/land/reviews:Makefile | grep -E '^(quick|search|reap):'` → **0 hits**.
- **Two of the brief's four suspicions were refuted at the head**, and saying so is the review's value:
  `docs/harness/HOWTO-report.md:7` says **"Six properties"** and lists six (10–19); `scripts/ops.py:299`
  **does** call `git merge-tree --write-tree`, enforced by `harness/tests/test_ops.py:152`. The law had been
  fixed where the brief assumed it had rotted — the brief's memory was the stale artefact.
- **`§35` is stale a third time**: `explain_targets.py` is **326** lines (brief said 211; the law said 2).
  A number that moves 2 → 211 → 326 in the retelling is not a measurement.
- **Reading the consumer refuted §52 and §57 the way it refuted `facts --check` for `rev-code`**:
  `facts.py` dispatches `--check` → `check()` and **returns before** `write(rows)`; `ops.py:461` records the
  exit-2 halt defect *and* its fix. Documented defects that are already fixed are the commonest staleness here.
- **The queue violates the rule it wrote last**: `grep -c 'LANDED @\|UNMERGED @' LAW-QUEUE.md` → 0 in §38–65.
  §63 exists to stop §42/§49/§53/§60/§62 reading as landed fact, and the queue it is written in never applies it.

## The one finding that is mine, not the law's

My own `law.md` **claimed "12 holds" and listed thirteen rule numbers**, with §58 counted twice — the exact
class this review exists to catch ("Five properties", six bullets). Caught only because I printed the row to
find 46 bytes to trim. *A count written by hand beside a list will disagree with the list; derive it or don't
print it.* Both numbers now match their lists and sum to 28.

## Dead ends, with their price

- **A 3-line reader of `evidence/reviews.jsonl` (5 s).** It died on the ledger's `#` comment header —
  `JSONDecodeError` on `#`, i.e. §48's shape-vs-syntax class, self-inflicted, in the lane reviewing §48.
  `scripts/reviews.py` reads the same file fine (32 rows): the reader was wrong, not the ledger.
- **A first `verdict` written as prose ("12 of 28 hold…") (2 min).** `reviews.py --check` refused it:
  the vocabulary is closed (`trustworthy` / `trustworthy with the stated gap` / `not yet worth reading`).
  **The gate worked and I had not read it.** That is the one rule in this set that enforces itself, and it
  caught the reviewer on first use.
- **8 444 → 8 177 bytes in four passes.** The ≤ 8 KB deliverable bound cost four trims; the correct move was
  to write the table once and cut prose, not to add findings and shave cells.
- **Skipped, and labelled rather than guessed:** §50's 10×3 mutation run, §51's paired compose, §56's 8-red
  census, §40's 95-branch census, §55's claimed/unclaimed pair. Five UNVERIFIABLE rows are honest; a suite
  run inside a 300 s cap would have been neither.

## Left behind

- `evidence/reviews/law.md` — the table, the counts, the five rules to delete or merge.
- Two ledger rows, `not yet worth reading` for the queue — a verdict about the *document*, not about the tree.
- **The recommendation someone should land:** a `reviews --check`-class gate over `LAW-QUEUE.md` that reds on
  a rule naming a path or target absent from `git ls-tree <head>`. Six of the ten stale rules would have been
  un-writable under it, and §63 would stop being the only rule nobody can enforce.
