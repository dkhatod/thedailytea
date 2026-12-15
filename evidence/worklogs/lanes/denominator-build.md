# lane/denominator-build — ADR 0195 built: one home for the string, seven rows, one page converted

**Where I started.** `lane/denominator` @ 4451c1f8a (the ADR, no code). Worktree `/tmp/wt-den2`,
branch `lane/denominator-build`.

**What landed** (3 commits, `25c1ca01d` → `4e76af11f`):

- `harness/core/denominator.py` — `denominator(measured, eligible, floor=0.80, reason=None)`: the four
  answers plus `? / ?` for a population nothing can count. 11 tests.
- `scripts/denominator.py` + `make denominator` — 7 rows, each a callable reading its real store.
  10 tests. Exit 1 on an UNREGISTERED row or a CONTRADICTION; exit 2 on `--only <unknown name>`.
- `harness/bin/claims.py` — the register prints `claims: resolved 3/8 — UNKNOWN (below 0.80)`; an
  empty register and a missing register both say UNKNOWN with a reason (exit 2). 4 tests in
  `harness/tests/test_claims.py`.
- `harness/selftest.toml` — a row for the new entry point, so `make selftest` cannot call it
  UNREGISTERED. `docs/README.md` — one row in the topic map.

**The recon that paid.** Reading the ADR's table as a hypothesis rather than data: five of its seven
numbers had moved since it was written (claims 7→8 rows and 0→3 resolved; reviews 5→20 rows; trial
12→16 lanes; quick has no `recordable` population on this tree at all; LAW-QUEUE.md is UNMERGED).
The registry's whole value is that it reads the store instead of the page, and that showed up inside
the hour: between 07:06 and 07:20 another lane's ingest moved the shared lake from 7 ok/7 runs to
6 ok/8 and `quick` from 403/1241 to 4/1241. `make denominator` is a measurement of the moment.

**The recon that did not pay.** Reading `docs/harness/LAW-QUEUE.md` (30 min of the budget's first
third): it is not on this tree. One `test -f` would have said so. Lesson: verify a named path with
`ls` before planning a parse around it.

**Dead ends, priced.** (1) `scripts/claims.py` does not exist and `--due` is not a flag (`make claims`
with no args is the register's page) — ~4 min. (2) A positional `root` argv on
`scripts/denominator.py` silently ate `--only` — the test caught it; argparse replaced it, ~6 min.
(3) `make selftest ARGS='--only X'` is a trap: command-line `ARGS` is exported into the inner
`make X` recipe, so the row's own command got `--only denominator` and reported a false red. The
correct invocation is `uv run python -m harness.core.selftest --only denominator`. ~5 min.

**What I could not find.** Anything that names the population of reviews this tree needs (the ledger
has 20 rows, 16 counted, `evidence/reviews/*.md` holds four prose pages of findings, and no file
enumerates the subjects). So the reviews row is `? / ?` with that reason — undecidable, not unknown
for want of a grep.

**The one deletion I believe in.** The registry's own `EXPECTED_ROWS` counter: I did not write it.
The ratchet is structural — a name with no callable is `UNREGISTERED` and exit 1 — and a constant
next to seven callables would be a second place to update, which is the defect ADR 0195 names.

**Three lines for the next lane.**
1. `denominator(m, n)` before any `%` you print; `reason=` when your eligible set is a lower bound.
2. To add an instrument: one `Instrument(name, axis, read)` tuple + one test that its absent store
   prints `? / ?` with a reason. Nothing else.
3. The lake-backed rows are live shared state; assert their *shape*, never their number.

**Estimates.** `evidenced`: the helper (3 min red→green), the claims line (8 min). `unevidenced`:
the registry would have taken 20 min if I had checked the law path first (it took 45).
