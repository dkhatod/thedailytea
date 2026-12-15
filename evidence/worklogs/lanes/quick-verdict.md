# quick-verdict — work log

**Wall clock:** 2026-12-15T01:20-05:00 → 2026-12-15T02:55-05:00   **Commands:** ~45
**Tip at start:** 3c04229cf (`lane/quick-fixes`)   **Tip at end:** see `git log lane/quick-verdict`
**Claim:** `scripts/ops_types.py scripts/ops.py scripts/ops_page.py scripts/quick.py
scripts/quick_page.py harness/tests/test_ops.py scripts/tests/test_quick.py
evidence/worklogs/lanes/quick-fixes.md docs/concepts.md STATE.md`

**What this lane closes:** a blind review of `lane/quick-fixes` found that
`ops_types.status_of` classified `make quick` by a 300-character cut of `tail(4)` against a
263-character footer, and that a crash inside `quick` was swallowed as NOT MEASURED. LAW-QUEUE 57
already said the fix: **classify by the page's verdict line, not the process exit code.**

## LOG

The opening row is `derived`: the lane wrote its rows but never stamped a start, and the
first commit is a real anchor. Nothing else is altered.

```jsonl
{"t": "2026-12-15T02:42:22-05:00", "stamp": "derived", "why": "lane start"}
{"t": "2026-12-15T01:35:00-05:00", "cmd": "make quick BASE=cdeefdeb0 (memguard 3000 150)", "rc": 2, "bytes": 2694, "stamp": "observed", "why": "the real page: 24 lines, footer 263 bytes, verdict 'quick: exit 1 — red, 2 red(s), 22.3 s of 60 s'; ops read red with 8 characters of margin, NOT MEASURED once the footer grows 9"}
{"t": "2026-12-15T01:50:00-05:00", "cmd": "pytest harness/tests/test_ops.py -q -k 'real_quick or footer_that_grew or crash or broken_instrument'", "rc": 1, "bytes": 2000, "stamp": "observed", "why": "red first: footer+40 → NOT MEASURED; crash line → AttributeError; loop halt → code 2 not 1. The real-page test passed before the fix, which is a finding, not a mistake"}
{"t": "2026-12-15T02:25:00-05:00", "cmd": "pytest harness/tests/test_ops.py scripts/tests/test_quick{,_row}.py scripts/tests/test_concepts.py -q", "rc": 0, "bytes": 300, "stamp": "observed", "why": "green: 108 passed"}
{"t": "2026-12-15T02:30:00-05:00", "cmd": "make quick BASE=cdeefdeb0 (after), then old-vs-new status_of on the same capture", "rc": 2, "bytes": 2700, "stamp": "observed", "why": "footer+0 old red / new red; footer+40 old NOT MEASURED / new red; crash old NOT MEASURED / new broken"}
{"t": "2026-12-15T02:36:00-05:00", "cmd": "python scripts/quick.py --base 1084f1eaa @ 21d9bc448 and @ 6ff3c61ed (/tmp/qv-base)", "rc": 1, "bytes": 3000, "stamp": "observed", "why": "F4 re-measured: 3 red(s) at BOTH shas, not 3 then 2; the worklog's pair is box-dependent and is now dated"}
{"t": "2026-12-15T02:52:00-05:00", "cmd": "check_sizes --changed --base 3c04229cf; static_delta --base 3c04229cf; harness check --fail-on-seam --base 3c04229cf", "rc": 0, "bytes": 900, "stamp": "observed", "why": "0 over budget, static PASS, no seam touches"}
```

## 1. Where I started, and why there

At `ops_types.status_of`, because that is the caller that turns a child into a verdict, and at the
captured real page rather than the one-line string the existing test fed it — the review's number
(the cut is 300 bytes and the footer 263) is only visible on a real page.

## 2. The recon that paid, and the recon that did not

**Paid.** (a) Running `make quick` once and classifying the *files* — `out`/`err` written to `/tmp`
and read back in a second process — which showed the flip at footer +9 and not +10, and that a
*longer* stderr (my memguard line) accidentally rescues the old reader by pushing the footer out of
`tail(4)` altogether. (b) The base module imported beside the new one (`git show
3c04229cf:scripts/ops_types.py`) so before/after is one process on one captured page. (c) Splitting
the classifier's pattern into "matches the line" and "starts with a verdict", which the Makefile
legend would otherwise break.

**Did not pay.** Reading `docs/harness/LAW-QUEUE.md`: it is not on this tree (§57 lives in
`harness-local/agent-workflow/LAW-QUEUE.md`, gitignored, and `/private/tmp/wt-lawtr/docs/harness/`).
Reading `scripts/quick.py` for `render`/`FOOTER`: both moved to `scripts/quick_page.py` at
673/700 on this branch. Both costs are two lines in a brief.

## 3. Decisions, and what decided them

1. **The page line is the verdict; the count corroborates.** `page_verdict()` reads the first line
   matching `^(?:quick: )?base .* · exit \d+ — (.+)$` or `^quick: exit \d+ — (.+)$` and takes the
   state from the *first* word after the dash, so the Makefile legend (`0 = green; …`) can never be
   read as one. `N red(s)` still reds an `unmeasurable` line (LAW-QUEUE 41).
2. **`broken` is a fourth state, and `ops` halts on it** regardless of `step.hard` and regardless of
   `keep_going`: a refusal is record-and-continue, a crash is not.
3. **The crash keeps exit code 2.** The brief says not to invent a code (`make` erases it anyway);
   2 already means "could not measure", which stays true. The word is the contract.
4. **`run_main`, not a change to `main`**, so `main` keeps returning a code and the wrapper is the
   one place that turns an exception into a page line; the traceback stays on stderr.
5. **The worklog's 3→2 pair is dated, not dropped** — it is the evidence F4's rule was written
   from, and re-measuring shows 3 at both shas on this box, so the pair is a fact about a tree and
   a moment, never about the commit.

## 4. Dead ends, with their price

- **A `page_verdict` that accepted the verdict word anywhere in the line.** The legend contains
  "red" and "could not be measured", so a green run read NOT MEASURED. Caught by writing the legend
  test before trusting the reader; cost ~4 minutes.
- **A fresh `git worktree` for a one-file question** (was concepts.md stale at base?). Answered
  properly by `/tmp/qv-base` at 3c04229cf: it was green at base, so the stale ledger was mine.
  Cost ~40 s; the cheaper evidence was that my own docstrings changed the concept counts.
- **`import quick` at the top of `harness/tests/test_ops.py`.** pyrefly cannot resolve it there
  (`[missing-import]`), so the import sits in the helper with the same ignore `ops.py` uses.

## 5. What I could not find

The reviewer's exact padding number: they said the flip is at +10, this box flips at +9 (300 −
(263 + 3 + 16 + 5 + 5) = 8 characters of slack). The `+0 → red` half of their claim does reproduce.

## 6. Where I waited

Nowhere over 60 s except me deliberately capping the three `make quick` runs at 150 s each; the
slowest was 22.3 s. `ruff`, `pytest` and `check_sizes` were all under 7 s.

## 7. What I would delete, and what I would keep

**Delete:** the `base … · exit N — …` pattern — no step on this tree prints it (the comment now says
so); it is one line and named as unused rather than silently speculative. **Keep:** the real-page
test. It passed before the fix and that is exactly why it belongs: the defect was an 8-character
margin, and a test that only reds at +40 would still be green when the footer grows by 9.

## 8. What I would tell the next lane, in three lines

1. A verdict line is `(state, text)` from `ops_types.page_verdict`; do not add a second reader in a
   step, and do not let a count be the only source.
2. `broken` halts `ops` — if you add a step that can crash, print the word, not a traceback.
3. `scripts/quick.py` is 692/700: the next growth splits `stage_shape` into `scripts/quick_shape.py`,
   the seam `quick_affected.py` already proves.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
