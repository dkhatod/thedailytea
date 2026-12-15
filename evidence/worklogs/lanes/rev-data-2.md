# lane rev-data-2 — do the numbers measure what they say?

**Where I started.** `HEAD.md` + `docs/harness/HEAD.md` (read whole via `ctx_execute`, because the
read tool served it as `Cut, 9899 B`), then the four instruments the brief named. The brief was a
**hypothesis and it was partly false**: `make value` and `evidence/value.jsonl` do not exist here
(`value.py` is on `lane/value-ledger` `2d00ff461`, a commit named `wip`, on no remote), and
`children_peak` has **0 code hits** on this base. Six of the brief's "known numbers" were stale in the
direction of *older and better-looking*: excluded 36 → **49**, change-failure 1/15 = 7 % → **1/40 =
2 %**, unattributed 56 → **57**. Checking them first cost ~4 minutes and is the only reason the page
is not a review of a tree that no longer exists.

## Recon that paid

- `make life` twice, one minute apart, once with `ARGS=--no-append`. That pair is the whole finding:
  the **same cut** (`sha256 6dbecdc5…`, 44799 B) printed with `1/40 · unknown 0` and then `1/47 ·
  unknown 7`. Reading `life.py:409` (`"Derive every time, append only when allowed"`) explained it in
  one line — the page measures the derivation, the cut hashes the appended file.
- Building doctored logs in `/tmp` and rendering them through `--events`. Eleven probes, each a few
  seconds, gave the refusal column of the grid with evidence instead of a reading of the code.
- `grep -c '^{'` on the two ledgers rather than trusting the brief's row counts.
- `git branch -r --contains` — the cheapest possible test of "does this subject exist on a remote".

## Recon that did not pay

- `uv run python -m harness.core.capacity_report` (no `report` argument) printed **nothing** and exited
  0. Nine seconds, and the lesson is in the page: a module invoked without its subcommand is
  indistinguishable from a healthy one. `make capacity-report` was the right spelling.
- `timeout` does not exist on this machine (`timeout: command not found`), so the first bound attempt
  failed; the tool's own timeout parameter did the bounding for the rest.
- `make reds` (314 s) was **skipped** on the brief's instruction — I have no junit for the two suites
  that report reds, so the five new rows are validated structurally (state, owner, future expiry, a
  reason) and by `make reviews --check`, which refuses a finding whose `ref` is not a row in
  `evidence/reds.jsonl`. That proves the ids resolve; it does **not** prove the suites are green.

## The one deletion I believe in

`evidence/reviews/data.md` should keep the eleven-row lie table and lose its preamble. The prose above
the table restates what the table says, and at 8,179 B against an 8 KB read cut there is no room for a
paragraph that repeats a table. A reader who wants the argument reads the table; a reader who wants the
mechanism reads the three findings at the end. Everything between them is connective tissue.

## Three lines for the next lane

1. Run **every** instrument twice — once as documented, once with its source removed — before quoting
   one number from it. Four of six here refused correctly; two printed a perfect score for no data.
2. `make value` and `children_peak` are **not on this tree**. If a brief names them again, the first
   command is `git branch -r --contains <sha>`, not a grep.
3. The cut is not a receipt until it is taken of *what was read*. `make life` is the counter-example,
   and `data2-cut-not-reproducible` is the row that keeps it visible.

**Estimates.** *evidenced*: the stale-number table, the eleven probes, the 0/92 receipts fields, the
n=3 Brier, the 4/16 control arm. *unevidenced*: that `--events` and the default run read different
inputs — I read `life.py:409` and the two outputs agree with that reading, but I did not instrument the
call graph; and that `append()`'s unlocked read-then-write is *reachable* in practice — I proved the
torn-line consequence, not the race.
