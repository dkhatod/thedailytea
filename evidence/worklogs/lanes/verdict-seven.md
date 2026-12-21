# lane/verdict-seven — every step's verdict is its own line; a crash with none is broken

**Next command:** nothing owed on the code. `make ops` on `lane/verdict-seven` once the two red
steps (`quick` reds, `claims`) are explained; the item this lane could not land is `--cap`
(finding in LAW-QUEUE §81, owner `scripts/quick.py`, held).

## Where I started

Worktree `/tmp/wt-v7` from `land/final5` @ `49db40b0c`, opening marker `13653d0ad`. Brief claimed
four defects; I verified each before touching code. Three were real, one was stated one step too
strong (below).

## Recon that paid

- `Makefile` recipes: five targets print `NAME: exit $rc — <legend>` on stderr *with the child's own
  rc*, which is the only carrier of a code that `make` then erases to 2 (`selftest:` and `life:`
  have no such echo — they print their own line or nothing). This one read produced the whole
  parser table: 14 real lines, 12 of them `NOT MEASURED` on the old code.
- Capturing the real page instead of reasoning about it: `make selftest ARGS=--allow-dirty` is 4 s
  on this tree (7 instruments), not the 150 s its timeout implies. Two captures (2 453 B green,
  2 705 B red) gave a fixture with the verdict on line 26 of 26, 343 chars into a 300-char slice.
- Reading the producers' `exit_code()`: `selftest` is 2 only for a *dirty tree*, which renders
  `DIRTY TREE … nothing measured` — so the brief's "a selftest exit 2 holding reds" cannot occur
  under `--allow-dirty`. The real damage is `make`'s 2 on a page that says `exit 1`.

## Dead ends and their price

- `grep 'args.cap'` → the flag is printed at `scripts/quick.py:677` and read nowhere else; the fix
  lives in a file the brief forbids. ~6 min to establish, then stopped (§ below).
- Capturing every step's real page: `make reds` runs the suite (301 s, §58) — killed at 60 s and it
  left three processes behind (§60, cleaned by pid). `make claims`, `make scorecard`, `make report`
  either take a target argument I mis-quoted or write tracked pages. Read the producers instead.

## What I could not find

- A producer that prints `N red(s)` **without** also printing its own exit line, or one that prints
  `unmeasurable` while holding reds. Both are impossible (`quick.py` ranks a red above a decline),
  so the corroboration branch went with its fixture.

## The one deletion I believe in

`test_a_quick_run_that_holds_reds_is_never_not_measured` — it asserted a page
(`quick: exit 2 — unmeasurable, 3 red(s)`) that `quick.py` cannot print, and the branch it covered
had no other user. Its real-page sibling at the same file still covers the intent.

## Three lines for the next lane

- `ops_types.step_line` is keyed by `step.key` == the name the producer prints; a new step must print
  `NAME: exit N — …` or add a shape to `EXIT_LINE`/`REFUSAL_LINE` and a row to the table test.
- A crash is recognised by a traceback on **stderr** (or a shell's 126/127), never by empty stdout:
  `make selftest` echoes the recipe line to stdout, so a crashed selftest still prints one line.
- `broken` already halted before this lane; what was missing was a producer of the word.

## Estimates

- `evidenced`: 14 real step lines read at `code=2` on the old code — commands in the report.
- `unevidenced`: that no other tree's `EXCLUDED` rows lengthen the selftest tail past 300 chars in a
  way the fixture does not cover; the shape is guarded, the length is not.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-15T03:29:30-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "grep 'args.cap'", "exit": 0, "why": "the flag is printed at scripts/quick.py:677 and read nowhere else"}
```
