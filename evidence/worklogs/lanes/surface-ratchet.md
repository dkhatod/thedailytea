# surface-ratchet — work log

## LOG

```jsonl
{"t": "~17:40Z", "stamp": "derived", "why": "lane start"}
{"t": "~17:43Z", "stamp": "derived", "cmd": "make explain ARGS=--map", "exit": 0, "why": "census: 109 targets, DQ 31, unaudited 1"}
{"t": "~17:52Z", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_explain_targets.py -q", "exit": 0, "why": "owning tests green with the pins"}
{"t": "~17:57Z", "stamp": "derived", "cmd": "make check-sizes-changed BASE=7d95332c6", "exit": 0, "why": "budget: file at 229/229, prose tightened to make room"}
{"t": "~18:00Z", "stamp": "derived", "cmd": "make verify-static-delta BASE=7d95332c6", "exit": 0, "why": "static delta PASS"}
{"t": "~18:02Z", "stamp": "derived", "cmd": "make verify-changed BASE=7d95332c6", "exit": 0, "why": "scoped gate green, 1 test file selected"}
{"t": "18:04:50Z", "stamp": "observed", "why": "clock read before writing the commit"}
```

**Wall clock:** ~17:40Z → ~18:10Z (~30 min)   **Commands:** ~25   **Guarded seconds:** 11
**Tip at start:** 7d95332c6   **Tip at end:** see commit   **Files touched:** 3

## 1. Where I started, and why there

The brief pointed at the study's guard recommendation and at `scripts/tests/test_explain_targets.py`. I read
`scripts/explain_targets.py`, `scripts/explain_queue.py` and `scripts/explain_provenance.py` first: they own the
three counts (`tree_census(GATE_IDS)`, `deletion_queue(PROVENANCE)`, `row.unaudited`), so the test reads those
owners rather than re-deriving them. The tip census is 109 targets / 31 queued / 1 unaudited (`make explain
ARGS=--map`).

The brief's premise that the file can simply grow is false: it sits at exactly its recorded budget (229/229), so
`check_sizes --changed` reddened on the first draft. No new file or Makefile edit was allowed, so I kept every
test unchanged and tightened four overlong docstrings in the same file (also correcting stale 46-target prose)
to land exactly at 229 with the new guard.

## 2. The recon that paid, and the recon that did not

Paid: reading the owners (`explain_targets.py`, `explain_queue.py`, `explain_provenance.py`) — the counts are
already derived and printed, so the pin needed no new census code. Paid: `make explain ARGS=--map` — it prints
all three numbers on one page and is the command to cite. Paid: checking `check_sizes-changed` early — it
forced the budget-neutral shape before the commit. Bought nothing: re-reading the study's long target table.

## 3. Decisions, and what decided them

- Pins live as one dict in the owning test (`SURFACE_PINS`), each count read through its owner: one owner, no
  restated number in the failure message. Reversible: one dict + one function.
- Only `>` fails (the study's `≤` pins): shrinking is a pass, growth names the way out (pair with a queued
  deletion; bump the pin in the same commit).
- No tip-audit check: the probe's "no CI invoker" is imprecise (`verify.yml:111` runs `tip_audit.py
  --require-tip`), but it is not in `selftest.toml` `[[instrument]]` (only `[[registered]]`, named not run), not
  in `quick.py`, and `derived_invokers()` omits it (32 targets, no `tip-audit`). Adding a check would either
  duplicate the pins (second owner) or import a test module into a script, and the guard already runs in
  `verify-static`, `verify-static-changed` and `verify-fast` (`Makefile:225,314,323,362`, `SCRIPTS_TESTS`
  at 145). CI does not run it in the verify-fast step: `.github/workflows/verify.yml:181` runs
  `pytest backend/tests harness/tests` only; the only CI invocation of `scripts/tests` is nightly's
  `scripts-tests` job (`.github/workflows/nightly.yml:950-953`) through `scripts/known_reds.py`
  (pre-existing drift, handed to the CI/harness owner). No new target allowed either (it would raise our
  own pin 109→110).

## 4. Dead ends, with their price

- First draft added a monkeypatched falsifier test (+62 lines): `check_sizes --changed` failed 291/229 in ~1 min.
  Dropped the committed falsifier; the red-first proof is still reproducible by appending a probe target to a
  temp Makefile copy (or briefly to Makefile) and is recorded in the report.
- Trimming code/docstrings was the only budget-neutral path with no new file; the alternative (moving tests to
  another existing file) would drop them from verify-static's two-file call. Cost ~6 min.

## 5. What I could not find

No `make surface` target exists (the brief's parenthetical was checked): the way out is the explicit owners
(`scripts/explain_targets.py`, `scripts/explain_queue.py`, `scripts/explain_provenance.py`) and `make explain
ARGS=--map`. A tool could print the three counts next to their pins in one `make explain` line, so a lane would
see the headroom without running `check_sizes --changed`.

## 6. Where I waited

Nothing ≥ 30 s; all runs were seconds (pytest 0.15 s, verify-changed 11 s).

## 7. What I would delete, and what I would keep

Delete: the stale "no workflow runs it yet" cell in `PROVENANCE`'s `tip-audit` row (it is CI-invoked at
`verify.yml:111-112`). Keep: the two-parser guard in `test_explain_targets.py` — a guard that reuses the code it
guards cannot see that code break.

## 8. What I would tell the next lane, in three lines

`test_explain_targets.py` is at 229/229: any add there needs prose slack or a split agreed with the owner.
Pins are `SURFACE_PINS` read through `explain_targets.tree_census(GATE_IDS)`, `deletion_queue(PROVENANCE)` and
`row.unaudited`; the census command is `make explain ARGS=--map`.
Run `make check-sizes-changed BASE=<start>` before writing tests, not after.

## 9. Honest numbers

- Time lost to the size budget draft: ~6 min (evidenced: red run 291/229/229 before the fix).
- Guard cost in verify-static: 0.15 s for 14 tests (evidenced: pytest run) — replacement 0.00 s because the
  file already runs in verify-static/verify-static-changed/verify-fast.
- Test coverage moved: 0 tests removed or moved (evidenced: diff touches docstrings + one new test only).

## 10. Tools I did not use, and why

`make quick`/`verify-fast` (lane rule: never wide gates), `make find`/`search` (the brief named the files),
OptMem (lane instructions skip it).

**Recorded after the fact from this log's own commands.** The log records `make explain ARGS=--map`;
the other kit verbs it never mentions are marked unknown.

- `make find` — `not_needed`: the brief named the files.
- `make explain` — `not_used`: ran once for the census (`make explain ARGS=--map` → 109 targets, DQ 31, unaudited 1); no gate red needed it.
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
