# quick-honest — work log

**Wall clock:** 2026-12-15T00:22:02-05:00 → 2026-12-15T01:52-05:00   **Commands:** 31   **Guarded seconds:** 2 460
**Tip at start:** cdeefdeb0   **Tip at end:** 515159031   **Files touched:** 6
**Claim:** `scripts/quick.py`, `scripts/quick_affected.py`, `scripts/tests/test_quick.py`

## LOG

```jsonl
{"t": "2026-12-15T00:22:02-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-15T00:29:00-05:00", "cmd": "/tmp/cap.sh 200 make quick", "rc": 1, "bytes": 18274, "stamp": "observed", "why": "baseline: `affected 15.0 s of 15 s over-promise RED`, `capped (40 of 346)`, killed at 13 s"}
{"t": "2026-12-15T00:39:00-05:00", "cmd": "git commit wip(lane)", "sha": "fc379cc44", "stamp": "observed", "why": "17 min in: the baseline on the record before any edit"}
{"t": "2026-12-15T01:05:00-05:00", "cmd": ".venv/bin/python -m pytest scripts/tests/test_quick.py", "rc": 1, "bytes": 14742, "stamp": "observed", "why": "red first: 10 new tests, 10 failed, 25 passed"}
{"t": "2026-12-15T01:40:00-05:00", "cmd": ".venv/bin/python -m pytest scripts/tests/test_quick.py", "rc": 0, "bytes": 110, "stamp": "observed", "why": "green: 38 passed in 0.65 s"}
{"t": "2026-12-15T01:48:00-05:00", "cmd": "git push -u origin lane/quick-honest", "rc": 0, "bytes": 378, "stamp": "observed", "why": "3 commits pushed"}
```

## 1. Where I started, and why there

At the caller: the line a lane reads is `render()`'s stage row in `scripts/quick.py`, and it carried
*seconds*, *promise*, *over-promise* and *state* — never how much of the selection ran, never the
order. The count **was** on the page, four spaces below the row, with the verb `capped`:

```
  affected  15.0 s  of   15 s over-promise  RED
    affected: capped (40 of 346 node(s); `make test-visible` runs the rest)
    ran 40 selected test(s) —
    RED: affected — killed at its 13 s timeout with 40 selected test(s) — …
quick: exit 1 — red, 4 red(s), 23.7 s of 60 s
```

Three facts and none of them on the row: the cap, the alphabetical order, and that the stage had
proved **nothing** — its child was killed and `harness/core/proc.py:80-81` returns
`Ran(TIMEOUT, empty, empty)`, every stream discarded.

**The numbers, corrected 15 Dec from `21.7 s → 7.3 s`.** The page pasted above is the baseline
receipt and it ends `23.7 s of 60 s`, with **4 reds** and `exit 1`; the after page is **7.6 s**
(`make quick`, three runs within 7.6–7.9 s), **3 reds**, and the exit the same lane shipped was
`2` — not `1` — which is the defect `lane/quick-fixes` fixed (a red must not travel as 2: 1 reds,
2 nothing-red-and-declined). Neither number was measured by this lane's three-run method: 23.7 is the
pasted page's own line and 7.6 is `make quick` after the change. Re-measured on `lane/quick-fixes`
at `21d9bc448` on this box: 8.6–11.6 s and 3 reds on two runs, and **59.4 s, 4 reds, exit 2** on the
third — the same page shape, and the exit-code defect caught live.

## 2. The recon that paid, and the recon that did not

**Paid.** (a) `harness/core/proc.py:80` discards a killed child's streams — that single line is why
`partial 12/40 (time)` cannot be counted after the fact, and it decided the whole design. (b) The
lake's own `test_results.total_ms` + `runs.started_at`: the only measured cost and the only clock the
lake has, so both the order and the time cut are *measurements*, not estimates. (c) `stage_shape`
already answers "the budget ran out" with `stage.unmeasurable` → exit 2, so §59's "a timeout is NOT
MEASURED, never red" had a precedent in the same file.

**Did not pay.** Reading `docs/harness/HOWTO-*` for the row format: no page quotes it, so the
docstring of `quick.py` is the authoritative page and it got the new contract. And hunting for a live
`full N/N` case on this tree — the lake here has **5** `test_coverage` rows, so every sample is the
manifest's whole test files, and no single-file change produces a cheap one.

## 3. Decisions, and what decided them

1. **Two denominators, because there are two cuts.** `partial 40/346` (the cap took 40 of the
   selection) and `partial 12/40 (time)` (the clock stopped 12 into those 40). Owner ruling, §81.
2. **The sample is decided before the run, from measured cost.** `time_prefix` walks the *head* of
   the order accumulating `total_ms` until the remaining stage budget (net of a measured 1.5 s
   `uv run pytest` start-up) is spent. The head and never a cheaper tail: the order *is* the
   likelihood. `[]` is a measurement too.
3. **A sample the clock cannot finish is NOT MEASURED, not red, and is not run.** §59's rule for a
   timeout, applied where it bites. The page then names the head's measured cost and the seconds
   left, so the reader sees a clock and not a defect.
4. **Three stable sorts, weakest first.** Alphabetical, then the owning file's last red, then the
   node's own — each key consulted only where the stronger one ties, and `reverse=True` puts the
   absent key (never failed) last instead of inventing a zero for it.
5. **The rule's name is honest.** `recent-red` only when a red key applied; `alphabetical` when the
   lake holds no failure for the sample. Never the stronger word for the weaker sort.
6. **The row may not say `green` on exit 2.** Found on the way: `render`'s state ladder read
   `green` for an `unmeasurable` stage, so a run that exited 2 printed a green row. Fixed.

## 4. Dead ends, with their price

- **A post-hoc count of what ran.** Impossible: the kill discards the streams. Cost 20 minutes of
  design before `proc.py:80` settled it; the answer was to decide the count *before* the run.
- **Keeping one node when the head does not fit.** A 106 s head against a 12 s budget spends the
  whole budget to prove a blank — the defect, not the fix. Dropped for `[]` + NOT MEASURED.
- **A `PREFIX_SHARE` fraction of the budget.** A guess layered on a measurement; replaced by the
  measured start-up constant, which is a number with a receipt.
- **A seeded lake beside the default one.** `lake_path()` sits in the *parent* of
  `VISIBILITY_HOME`, so two scratch lakes collided in `/var/folders/.../T/visibility.duckdb`. Cost
  one hash collision and a check that the real lake (121 runs) was untouched — it was.

## 5. What I could not find

`evidence/reviews/quick.md` — the brief names it as the reviewer's findings and ruling request, and
it is not in this tree (`ls evidence/reviews/` → `GATES.md INSTRUMENTS.md process.md rev-code.md`).
The findings were taken from §81 itself and from `rev2-quick`'s measurements quoted there.

## 6. Where I waited

Nowhere over 5 minutes. The longest single command was `make quick` at 22 s; the test file runs in
0.65 s. Every command carried `perl -e 'alarm shift; exec @ARGV' <n>` and echoed the child's rc.

## 7. What I would delete, and what I would keep

**Delete:** the `affected: capped (40 of 346)` detail line's numbers — the row owns the count now,
and one fact with two homes drifts. **Keep:** `affected_cause` — a kill still has to say what it was,
and that test (`test_a_killed_affected_run_is_a_measurement_and_never_a_blank_red`) is the reason the
blank red has not come back.

## 8. What I would tell the next lane, in three lines

1. `index into the row, not the page four lines below it` — a fact below the row is a fact no lane
   reads, and §81 is that sentence.
2. `harness/core/proc.py` discards a killed child's streams; if you need a number from a timeout,
   the number has to exist before the run.
3. This tree's lake has 5 coverage rows, so every `make quick` here is the manifest fallback and
   every sample is whole test files: feed the lake before you judge the selector.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
