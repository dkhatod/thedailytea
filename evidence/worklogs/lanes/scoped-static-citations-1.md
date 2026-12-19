# lane/scoped-static-citations-1 — the lane gate runs the doc-citation sweep in both arms

**Next command:** nothing owed on the code. Land `lane/scoped-static-citations-1` on
`origin/land/final5` (4 commits, base `ab6df69e9`); the lane's own checks are green and the four
wall stamps were re-read at the tree (`tip-audit --require-tip` 70/71, the one red is the lander's
suite receipt).

## Where I started

Worktree `/tmp/wt-ssc1` (branch `lane/scoped-static-citations-1`) from `origin/land/final5` @
`ab6df69e9`. Premises checked against the tree before editing:
- `SCOPED_STATIC` (`Makefile:188`) ran ruff check, ruff format, pyrefly, `check_doc_headings.py`,
  `check_doc_freshness.py`, `vocab.py` — and not `scripts/check_doc_citations.py`. Confirmed.
- The sweep is whole-tree only (`main()` takes no argv; `FLOOR_CITATIONS` is a per-population
  whole-tree count checked by `reader_floor.blind`), so a "changed files only" form would exit 2
  NOT_MEASURED, not run faster. Measured 2.72 / 2.36 / 2.78 s warm for the whole tree.
- **Brief premise corrected:** `docs/harness/HOWTO-tooling.md` is ONE tracked file that contains the
  page twice (lines 1-127 and 128-348, the first half with stale numbers: 47 cases / 2.1 s where the
  second says 49 cases / 7.4 s). There is no second file — `HEAD.md` says a second home is a red and
  `scripts/harness_docs.py` refuses one. I edited both in-file copies and touched no second file.
- **Brief premise corrected:** one line in `SCOPED_STATIC` is not enough. `verify-static-changed`
  has a second arm for 0-python changes that spells the doc sweeps out itself, and a docs-only
  commit (the `STATE.md:31` regression of followup 0 is exactly that) takes it. Measured on the
  reverted Makefile: `make verify-static-changed BASE=HEAD` with a bad citation in a changed doc
  printed "doc sweeps green · 0 python file(s) selected" and exited 0.

## The recon that paid

- `scripts/sabotage_discovery.py::makefile_guards` parses `SCOPED_STATIC` into guard ids
  `Makefile::SCOPED_STATIC::<command>`; a new command arrives as an `UNCOVERED` guard unless a
  catalogue row names that id. That is why the change is not one Makefile line: the wall would
  have reported the new guard unproved.
- `scripts/tip_audit.py`'s four walls each derive `Makefile` into their input set (via
  `tip_inputs`), so *any* Makefile edit stales all four walls: `make walls-refresh` re-read
  sabotage 177.0 s, parameter-proofs 71.6 s, scenarios 7.6 s, parity 11.6 s = 275.3 s measured.
- The owning test idiom here is parsing the recipe (`scripts/tests/test_static_changed.py`), and
  `check_sizes` freezes a file at its recorded budget: `test_check_doc_citations.py` 203/203,
  `check_doc_citations.py` 412/412, `explain_gates.py` 935/935, `sabotage_catalogue.py` 259/259.
  So the two new tests went into `test_static_changed.py` (no recorded budget, 287→354 lines) and
  the edits to the budgeted files are in-place same-line edits.

## Dead ends, with their price

- **Moving `doc-citation-symbol`'s `guard` to the Makefile line (~15 min).** Tempting — one string
  change, no new row — and wrong twice: `tip_inputs._literals_of` derives repo paths from string
  literals in the catalogue, so the guard literal `"scripts/check_doc_citations.py"` was what kept
  the sweep script in the sabotage wall's input set. `rederive.py` showed the census drop
  (sabotage `paths` 37→36, `universe` 5→4, `scripts/check_doc_citations.py` gone from
  `path_list`). A wall that stops watching the script its gate runs could carry a green stamp
  across a change that silences it. Reverted; a second row (`verify-static-citation-sweep`, guard =
  the Makefile line, mutates the Makefile line, gate = `test_static_changed.py`) keeps both: script
  watched, Makefile guard proved. `sabotage --only verify-static-citation-sweep`: BITE, red 5.01 s /
  green 4.62 s.
- **`make walls-refresh` under the tool's 120 s limit (two kills, ~10 min).** The first kill left
  `scripts/verify_changed.py` mutated and `evidence/projection/zz_probe.py` untracked; the
  second landed mid-refresh on a dirty tree ("refusing to record on a dirty tree"). Restored, then
  ran detached (`start_new_session`) with a log file. `rederive.py` on a clean tree runs the stale
  walls itself (125.7 s for sabotage at 48/48 guards bit).
- **Adding `--root` to `check_doc_citations.py`** to test `main()` on a scratch tree: dropped, the
  file is at its 412-line budget. The test points `main()` at `tmp_path` by setting the four
  readers' `__defaults__` and `FLOOR_CITATIONS` (a monkeypatch, no production change).

## What I could not find

- No `explain_non_gates` row for doc citations (none exists); the gate's own row is the Gate in
  `scripts/explain_gates.py` (`verify-static-changed`), updated in place: `proves` now says "every
  doc citation names code that is there", `fix` says three doc sweeps.
- No second tracked copy of `HOWTO-tooling.md` (see above).

## Where I waited

- `make walls-refresh`: sabotage 177.0 s, parameter-proofs 71.6 s, scenarios 7.6 s, parity 11.6 s.
- A second sabotage read by `rederive.py` at `5991a1278`: 125.7 s (48/48 guards bit). ~20 min of
  wall time in total, none of it spent on the edit itself.

## What I would delete, and what I would keep

Delete the stale first copy of `docs/harness/HOWTO-tooling.md` (lines 1-127): one page, two homes
inside one file, with old numbers that disagree with the second copy. Not done here — out of scope,
and it is the docs owner's call. Keep: the two-arm test in `test_static_changed.py` (it reds if
either Makefile line is reverted, measured) and the `verify-static-citation-sweep` row that proves
the wiring line itself.

## What I would tell the next lane, in three lines

1. `verify-static-changed` has two arms — a 0-python change (a docs commit) never enters
   `SCOPED_STATIC`, so any whole-tree doc sweep you add must be added in **both** places.
2. A command added to `SCOPED_STATIC` is a discovered sabotage guard id; give it a catalogue row
   whose `guard` is `Makefile::SCOPED_STATIC::<cmd>`, and check `rederive.py`'s census before
   moving an existing row's guard off a script path (it is a wall input).
3. Every Makefile edit stales all four walls, not one: budget ~5 min for `make walls-refresh` and
   run it detached (the harness kills a 120 s tool call and leaves the tree mutated).

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief named the files; their contents were read directly.
- `make explain` — `not_used`: `scripts/explain_gates.py` was read as a file, not via the verb.
- `make cost` — `not_used`: wall times were measured with `python3 -c time.time()` and the
  gate's own seconds lines.
- `make verdict` — `not_used`: not a merge gate for a lane; `verify-changed` was the gate.
- `make lanes` — `not_used`: no shared-file claim was needed (Makefile is the lander's cluster).

## LOG

The opening row is the observed clock from `make lane-start`, run after the edits (the lane
actually began ~17:07, so it is not the first move); the rows below carry `derived` clocks read
from the session and `none` where no clock was kept.

```jsonl
{"t": "2026-12-17T17:43:27-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~17:10", "stamp": "derived", "cmd": "uv run python scripts/check_doc_citations.py", "exit": 0, "why": "warm whole-tree sweep is 2.36-2.78 s; it takes no file list and has a whole-tree floor"}
{"t": "~17:14", "stamp": "derived", "cmd": "make verify-static-changed BASE=origin/land/final5", "exit": 0, "why": "clean python arm before the fix: 13.36 s green (would have been green over a bad citation too)"}
{"t": "~17:16", "stamp": "derived", "cmd": "make verify-static-changed BASE=origin/land/final5 (bad citation, Makefile fix reverted)", "exit": 0, "why": "the hole, measured: SCOPED_STATIC without the sweep stays green with a bad citation in a changed doc"}
{"t": "~17:16", "stamp": "derived", "cmd": "make verify-static-changed BASE=origin/land/final5 (bad citation, fix present)", "exit": 2, "why": "make exit 2 (recipe exit 1): docs/development-setup.md:236 explain_provenance.py:99999 — range past the file"}
{"t": "~17:17", "stamp": "derived", "cmd": "make verify-static-changed BASE=HEAD (doc only, bad citation, fix present/reverted)", "exit": "2/0", "why": "the 0-python arm: red with the sweep, green when the Makefile line is reverted"}
{"t": "~17:18", "stamp": "derived", "cmd": "make verify-static-changed x3 with/without the sweep", "exit": 0, "why": "python arm 9.69/9.48/9.27 s -> 11.84/11.95/12.49 s (+2.47 s median); doc arm 8.21/8.76/9.02 -> 10.69/11.21/12.33 (+2.4 s)"}
{"t": "~17:19", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_static_changed.py -q (Makefile reverted)", "exit": 1, "why": "red-first: the new wiring test fails when the sweep is removed from SCOPED_STATIC"}
{"t": "~17:21", "stamp": "derived", "cmd": "make walls-refresh (killed at the tool timeout)", "exit": 143, "why": "left scripts/verify_changed.py mutated and evidence/projection/zz_probe.py untracked; restored by hand"}
{"t": "~17:28", "stamp": "derived", "cmd": "make walls-refresh (detached)", "exit": 0, "why": "sabotage 177.0 s 47/47, parameter-proofs 71.6 s 17/17, scenarios 7.6 s 49 cases, parity 11.6 s 76 passed"}
{"t": "~17:36", "stamp": "derived", "cmd": "uv run python scripts/sabotage.py --only verify-static-citation-sweep", "exit": 0, "why": "BITE 5.01 s red / 4.62 s green — the Makefile-line guard is proved"}
{"t": "~17:40", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census moved (95 in universe: check_doc_citations.py is named by a verify-static-changed recipe); re-read the sabotage wall 125.7 s (48/48)"}
{"t": "~17:43", "stamp": "derived", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "70/71, 0/4 walls STALE; the one red is the lander's suite receipt at b0e73c4a51e7"}
```
