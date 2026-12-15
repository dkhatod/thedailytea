# caught-by — the harness's effectiveness is one field away

**Lane** `lane/caught-by` · **worktree** `/private/tmp/wt-cb` (coworktree off `origin/land/final5` @
`cdeefdeb0`) · **claimed** `scripts/reviews.py evidence/reviews.jsonl docs/harness/REVIEW.md
scripts/tests/test_reviews.py Makefile` · review-only in spirit: one script, one schema field, one
doc section. No gate was added; the point is to say whether the existing ones catch.

**The question.** We can say whether a gate *runs*. We cannot say whether it *catches*: two review
passes found defects a gate should have caught, and **no gate caught any of them — a reviewer did**.
`caught_by` on every finding, and a printed tally with its denominator, is that ratio.

## Where I started

`git show origin/land/final5:{docs/harness/HEAD.md,docs/harness/REVIEW.md,scripts/reviews.py}` and
the three review pages the brief names (`evidence/reviews/{GATES,rev-code,process}.md` — not at the
path the brief gives, `harness-local/agent-workflow/evidence/reviews/`, which holds only
`INSTRUMENTS.md` and `RESULT.md`; found them by `git log --all --diff-filter=A`).

## Recon that paid

- **`git log --all --diff-filter=A -- '**/GATES.md'`** turned three "missing" targets into three
  shas in one call (`79dfb3de6`, `65422193e`, `4afeff8e9`). The brief's paths were wrong; the
  commits were not.
- **Reading the checker before designing the value.** `reviews.check()` already walks
  `_findings(row)` index by index; `caught_by` is validated in that same loop, not in a new pass.
  The Ledger dataclass gained a `__post_init__` tally so every exit (`list`, `--check`, `--due`)
  prints the ratio without a caller remembering to.
- **The 39 findings were read one by one** (`/tmp/cb/backfill.py` aborts on an unargued ref). One
  finding names a gate as the thing that red'd (`make facts --check` is red on the head); 35 name a
  review; 3 are on the author's own critique row and name neither — those are `null`.

## What decided the design

**`null`, not a fourth value.** The brief asks for a closed set of three *and* for `nm` printing.
Both are satisfiable only if "not proven" is JSON `null` — the record refusing to guess — rather
than a stored `"nm"`, which would be the "fourth value for unclear" the brief forbids. An absent
key is a red (`NO CAUGHT_BY`); `sometimes` is a red (`CAUGHT_BY`); `null` prints as `nm`, is
excluded from the denominator, and its count is printed beside it.

**The class is the row's own `subject`.** A finding's class must not be invented, so it is the
subject the row already names, cut at its first aside (`" ("`, `" — "`, `" @ "`). Today's largest
`review` class is `make selftest` (4).

**Quarantined rows count in the recall.** `counted()` excludes `backfilled`/author rows from
*coverage*; the question here is who *found* the finding, so the three backfilled rows are in the
sample (9 findings) and the author row is `nm`. Both facts are stated in `REVIEW.md`.

## The fixture — "6 findings" cannot be right

The brief's fixture is `2 gate, 3 review, 1 owner, 1 nm` over "6 findings". 2+3+1 = 6, so the `nm`
finding is a seventh; the line `gate 2/6 (33%) · review 3/6 · owner 1/6 · nm 1` only adds up if
there are **7 findings and 6 in the sample**. Built that way:
`test_the_recall_line_counts_who_caught_each_finding`.

## Dead ends and their price

- **A first `recall_line` built from `CAUGHT[:2]`** and patched in place — 4 minutes to write
  something a flat list of four f-strings says in one. Replaced before commit.
- **A self-inflicted JSON round-trip scare**: rewriting the ledger re-serialised every row, so
  `git diff` showed 16 enormous lines and it *looked* like a reformat. A 10-line comparator proved
  the only semantic change is the added field (0 real diffs). ~5 minutes; the check is now in this
  log so the next lane skips the scare.
- **A one-line Makefile comment cost three doc pages.** `check_doc_freshness.py` asks git for the
  last commit touching each governed path, and `AGENTS.md`, `docs/README.md` and
  `docs/testing-and-deployment.md` govern `Makefile` with `verified: 2026-12-14`. Any commit to the
  Makefile today makes all three print `STALE … Makefile moved 2026-12-15` (exit 0 — a pointer, not
  a red). The comment was duplication anyway: `REVIEW.md` owns the field and `scripts/reviews.py`
  owns the wording. Dropped, and the first commit rewritten (nothing was pushed). Cost ~8 min.
  **A comment-only edit to a governed path is not free.**

## Found, not fixed (out of scope, or a ruling)

1. **`test_the_committed_ledger_carries_the_three_backfilled_rows` is red at `origin/land/final5`.**
   Proven in `/tmp/cb-clean` (`git worktree add --detach origin/land/final5`): it asserts every
   non-crit row quotes a finding, but `gates-static-delta`, `gates-quick` and `code2-quick` are
   reviews that legitimately found nothing. The assertion, not the ledger, is wrong. Not fixed
   here: it is a pre-existing red, and narrowing an assertion in the same commit as a green claim
   is exactly the move this repo forbids. **Suggested fix:** scope the loop to the three
   `backfilled` rows the test is named after.
2. **`rev2-law`'s claim on `evidence/reviews.jsonl` was live** (00:57) when I claimed it. The
   ledger is a single shared file and every lane that adds a row conflicts on it. No collision
   today; the next one will not be so lucky.
3. **`make selftest` cannot run on this machine.** `rg` is not installed
   (`command -v rg` → nothing; not in `/opt/homebrew/bin`, `/usr/local/bin` or `~/.cargo/bin`), so
   the gate dies in `discover_entry_points` with `FileNotFoundError: [Errno 2] No such file or
   directory: 'rg'` — rc 1 from Python, `make: *** [selftest] Error 1` — instead of refusing. It is
   **the same at the base** (proved in `/tmp/cb-clean`) and it *is* the finding
   `selftest-absent-rg-crash`, which is one of the four that make `make selftest` the class the
   next gate should own. Not fixed here: the file is not this lane's.
4. **`make law-check` is NOT MEASURED on this tree**: `harness-local/agent-workflow/LAW-QUEUE.md`
   is gitignored and absent, so the gate prints `exit 2 - NOT MEASURED … is not in this checkout`.
   With the page from `origin/lane/law-track` copied into the gitignored home it measured
   `53 rule(s) · 15 LANDED · 2 UNMERGED · 23 PROSE · 9 dated · 4 withdrawn/merged · 0 red(s)`, exit
   0 (the page was removed afterwards — a gitignored page left behind is a second home).

## Three lines for the next lane

1. `make reviews` now ends its header in the ratio; **do not add findings without `caught_by`** —
   `--check` reds, and that is deliberate.
2. The next instrument has a target: **`make selftest` (4 review-caught findings)** — widen its
   scan roots, catch `FileNotFoundError`, and stop counting a comment as an invoker.
3. When a `review` class stops growing for three passes, the review has become a second gate —
   `REVIEW.md`'s own rule.

## 10. Tools I did not use, and why

- `make find` — `not_used`: the subject was four named files and the brief named the reader; the
  one concept search that paid was `make lanes`' own `discover` block.
- `make explain` — `not_used` as recon; run once as the *proof* that the target still classifies
  (`make explain` → `0 unclassified`).
- `make cost` — `not_needed`: the heaviest command was one 320-line pytest file in 2.0 s and every
  shell call carried `alarm shift`.
- `make verdict` — `not_used`: the one red I had to attribute was attributed by **content at the
  base sha** (`git worktree add --detach origin/land/final5` + the same test), not by a run record.
- `make lanes` — `not_used` to decide anything; used as a *receipt*: the claim on five paths, and
  it reported `rev2-law`'s live claim on `evidence/reviews.jsonl` (finding 2 above).

## LOG

```jsonl
{"t": "2026-12-15T01:06:12-05:00", "stamp": "observed", "why": "lane start"}
{"t":"~00:40","stamp":"derived","cmd":"git show origin/land/final5:docs/harness/{HEAD,REVIEW}.md; git show origin/land/final5:scripts/reviews.py","exit":0,"why":"recon: the standard, the ledger schema, the checker"}
{"t":"~00:47","stamp":"derived","cmd":"git log --all --diff-filter=A -1 -- '**/GATES.md'","exit":0,"why":"the brief's three pages are not under harness-local/; the commits are"}
{"t":"~00:57","stamp":"observed","cmd":"git coworktree add /private/tmp/wt-cb -b lane/caught-by origin/land/final5","exit":0,"why":"worktree off the lane's base"}
{"t":"~00:58","stamp":"observed","cmd":"make lanes CLAIM=\"scripts/reviews.py evidence/reviews.jsonl docs/harness/REVIEW.md scripts/tests/test_reviews.py\" LANE=caught-by","exit":0,"why":"claim before the first edit"}
{"t":"~01:14","stamp":"observed","cmd":"pytest scripts/tests/test_reviews.py -x -k 'recall or caught_by or next_gate or marks_who'","exit":1,"why":"red first: the fixture line does not print"}
{"t":"~01:30","stamp":"observed","cmd":"python3 /tmp/cb/backfill.py evidence/reviews.jsonl","exit":0,"why":"39 findings classified from their own text; aborts on an unargued ref"}
{"t":"~01:38","stamp":"observed","cmd":"make reviews ARGS=--check","exit":0,"why":"every row honoured after the backfill"}
{"t":"~01:40","stamp":"observed","cmd":"git worktree add /tmp/cb-clean origin/land/final5 --detach; pytest -k carries_the_three","exit":1,"why":"the one red in this file is pre-existing at the base"}
{"t":"~01:52","stamp":"observed","cmd":"check_sizes.py --changed; ruff check .; ruff format --check .; static_delta --base origin/land/final5 --only format --only ruff","exit":0,"why":"sizes 674/700 with 26 left; 0 introduced by delta"}
{"t":"~01:55","stamp":"observed","cmd":"make selftest","exit":1,"why":"FileNotFoundError: 'rg' — the machine has no ripgrep; identical at the base, so NOT MEASURED, not a regression"}
{"t":"~01:58","stamp":"observed","cmd":"make law-check","exit":2,"why":"NOT MEASURED: harness-local/agent-workflow/LAW-QUEUE.md is gitignored and absent"}
{"t":"~02:00","stamp":"observed","cmd":"git show origin/lane/law-track:docs/harness/LAW-QUEUE.md > harness-local/agent-workflow/LAW-QUEUE.md; make law-check","exit":0,"why":"53 rules · 0 red(s) against that page; the copy was removed afterwards"}
{"t":"~02:03","stamp":"observed","cmd":"make explain","exit":0,"why":"35 gates catalogued · 78 make targets · 0 unclassified"}
```
