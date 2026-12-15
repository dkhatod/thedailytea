# The gates, reviewed — `selftest` · `reds` · `check_sizes` · `static_delta` · `quick` · `ops`

**TL;DR.** Of six gates, **one is trustworthy** (`static_delta`), two are trustworthy only as a narrowed
thing (`selftest` judges 3 of 3 instruments correctly but its registration half is a grep over one
directory; `check_sizes` enforces a ratchet, not the 700 ceiling), and three are **not yet worth
reading** (`reds` certifies `0 open` from an empty report; `quick` has no bytes on this sha; `ops`
counts a step green while its own page says `gates NOT MEASURED`). Two of the four named defects are
**refuted** at `771f3ffac` (the phantom `who` row; the halt not firing) and two **confirmed** (the
`harness/`-only scanner; `reds` at 301 s, unmeasured by me). Every row below names the command.

Subject: `origin/land/batch2` @ **`771f3ffac`**, read in a `git coworktree add` worktree at
`/tmp/wt-revg`. Rows: `evidence/reviews.jsonl` (`grid: "gates"`, 6 rows), findings:
`evidence/reds.jsonl` (11 rows). Every command capped at 300 s.

## The grid

| gate | bound (numbers + command) | refusal | second reader | invoker | the revert test | the comment test |
|---|---|---|---|---|---|---|
`selftest` | 3 instruments in 1.2 s of a 90 s budget; `make selftest` | good: silent → `empty: exit 0 with no line`; no `timeout` → `CONFIG`; no `rg` → **traceback, exit 2** | `harness/tests/test_selftest.py` (27 pass; **25 pass without rg**) | 1 of 3 rows — `find`/`explain` are `manual:` | yes, 27 tests | **fails**: `rg -F -l` counts a comment |
`reds` | four numbers for one cost: 140 s (comment) / 1800 (`RUN_TIMEOUT`) / 200 (`ops`) / 301 (brief) | dirty → exit 2 + the fix; non-XML → exit 2; **empty report → exit 0 `Reds: 0 open`** | `reviews.py --check` reads the same ledger | `make reds` on the page, `+` 4 sites | `scripts/tests/test_reds.py` | n/a (reads JSON) |
`check_sizes` | 1863 files, 1661 budgets, **1 over budget, 31 over ceiling**, 0.36 s | `--changed` clean → `green (vacuous …)`; bad ref → exit 1 | **none** — `check-sizes-delta` says "not a second opinion" | `verify-static`, `verify-fast`, `ops` | `scripts/tests/test_check_sizes.py` | n/a (reads line counts) |
`static_delta` | 4 checks, 4.0 s cold; sizes 1 introduced = `pieces.py` 701/694 | bad ref → exit 2 named; no check can silently return `()` | **the base probe itself** (base ref vs tree, set subtraction) | `verify-static-delta`, `verify-static` | `scripts/tests/test_static_delta.py` | n/a (signatures) |
`quick` | **absent** — `git show HEAD:Makefile \| grep -c '^quick:'` → 0 | the tool is not here; `ops` refuses it with the proof command | none | `ops` only | none (`lane/quick-gate` 8f8077b1d) | n/a |
`ops` | 9 steps, 13 s of 300 s, 5 green / 4 NOT MEASURED, exit 2 | absent target → proof printed; crash → **NOT MEASURED, no halt** | `--json` is "the same facts, never a different run" — no independent reader | the whole process | `harness/tests/test_ops.py` | n/a |

## One deliberate lie per gate — refused or guessed

| gate | the lie | what happened |
|---|---|---|
`selftest` | **empty result**: an empty manifest over a tree with no `harness/` | `0 instruments · 0 answer · 0 refuse · exit 0 — all green` — **guessed**: green from nothing |
`selftest` | **absent binary**: `rg` off PATH | `FileNotFoundError` traceback, exit **2** (the code kept for "dirty tree") — **not refused** |
`selftest` | **null**: a row with no `timeout` | `selftest: CONFIG — instrument 'nofield'.timeout must be a number of seconds`, exit 1 — **refused** |
`reds` | **empty result**: `--from` a JUnit with 0 testcases | exit **0**, `Reds: 0 open` — **guessed**, against its own docstring |
`reds` | **malformed**: `--from` a text file | `exit 2 — … is not a JUnit report: syntax error: line 1, column 0` — **refused** |
`check_sizes` | **empty result**: `--changed` on a clean tree | `size: green (vacuous: nothing changed, so nothing was checked)` — **refused** (the vacuity is named) |
`check_sizes` | **malformed**: `--changed nosuchref-xyz` | named git failure, exit 1 — **refused** |
`static_delta` | **malformed**: a base ref git has never held | exit 2, the documented environment code — **refused** |
`static_delta` | **empty result**: a check whose tool prints nothing | carries the tool's own exit code beside the count (`pyrefly exit 0, base pyrefly exit 1`) so a silent parser is visible — **refused** |
`ops` | **absent binary**: `rg` off PATH | ran all nine steps, `NOT MEASURED`, exit 2, **the hard stop did not fire** — **guessed** |
`ops` | **absent target**: `make quick` | `NOT MEASURED — no quick: recipe in Makefile at HEAD — proved: git show HEAD:Makefile \| grep -c '^quick:' → 0` — **refused** |

## The four named defects

| claimed | verdict | evidence |
|---|---|---|
`selftest`'s phantom `[[instrument]] who` row | **refuted** | no row in `harness/selftest.toml` (only prose at line 48), no `who:` target; removed by `95ceda198 fix(ops): the ruler stops lying` |
`selftest`'s `harness/`-only scanner | **confirmed, and wider** | `discover_entry_points` globs `harness/*/*.py` + `harness/*/*/*.py`: blind to `harness/x.py` **and** to `scripts/`, where 5 of these 6 gates live. A probe at `harness/probe_gate.py` with `if __name__ == "__main__":` left the gate `exit 0 — all green` |
`reds` at 301 s | **unmeasured, consistent** | skipped: 301 s > the 300 s cap and it runs a full `harness/tests`. `RUN_TIMEOUT = 1800.0`, `ops` caps it at 200 s, the Makefile says "about 140 s" |
`static_delta --only pyrefly` disagreeing between two worktrees | **refuted at `--base 1084f1eaa`** | two worktrees of one clone at `771f3ffac`, one with 55 228 gitignored `harness-local` files and one with none: both `pyrefly: 0 introduced, 0 pre-existing, 14 fixed`; the full 4-check run is byte-identical too |
`ops`'s halt not firing because `selftest` exits 2 on a dirty tree | **refuted for a counted red, live for a crash** | `ops` passes `ARGS=--allow-dirty` and reads the printed `N red(s)`: with a probe entry point at `harness/probe/gate.py` the page read `verdict **red** · 1 s · queue not reached`, exit 1. With `rg` off PATH: `selftest` exits 2 with no count → `status_of` → UNMEASURED → **no halt**, nine steps, 11 s, exit 2 |

## What none of them can see

- **A number that is right for the wrong reason.** `selftest` checks that an answer *carries a value*,
  never that it is correct (its own manifest says so); `reds` counts rows, not whether a suite can fail.
- **Its own tree.** `ops` writes pages and evidence before it reaches `reds`/`scorecard`, so those two
  refuse the tree it made: `reds` NOT MEASURED 0.1 s ("uncommitted work"), `scorecard` 1.8 s
  ("uncommitted tree"). 3 of 9 steps are structurally unmeasurable on any real run.
- **Provenance.** `reds --from` accepts a report from any suite on any tree; a 1-testcase report from an
  unrelated run produced the same authoritative ledger verdict.
- **The difference between a name and a caller.** `selftest`'s `invoked:` column is one `rg`, so a
  comment passes; its own guarding test passes on `REPORT = harness/probe/main.py ARGS=--md`, a make
  variable, not a recipe.

## Owner + reversal cost (one line each)

`harness (selftest)` — widen the scan roots and catch `FileNotFoundError` (2 lines, reversible) ·
`reds` — refuse a report with zero testcases and record the run's wall time (3 lines) ·
`sizes` — correct one sentence in `AGENTS.md` to "budget ratchet" (a doc edit) ·
`ops` — halt on `selftest` exit 2 with no count, and colour the `land` step by whether it measured ·
`quick` — land `lane/quick-gate` with its `[[instrument]]` row.
