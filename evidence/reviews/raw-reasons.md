# Review — `lane/raw-reasons` @ `68f4325ec` (blind; reviewer wrote none of it)

**Verdict: trustworthy with the stated gap.**

All five reds the review it answers had opened are addressed and all five are measurably closed: the
six false reasons are corrected, the alias walk catches every spelling the lane claims, the outside
pins re-derive exactly (130 sites in 60 files under 2 directories, none at the root), and the
duplicate-name walker's new sentence is now literally true. The gaps a reader must be told, in the
order they matter: (1) the outside fence is a **net count per directory with no file pin**, so a
brand-new `harness/bin/` CLI plus any one conversion in `harness/` nets out green — proved below at
61 files / 116 sites; (2) `_PLAIN` still covers two `check=True` sites that the table's own
`_CHECKED` says need an exception-contract swap, including the one file (nightly_export.py) that
actually has two kinds and would have justified the compound reason the lane built; (3) three alias
spellings are still missed and **not disclosed**; (4) **no test reads any reason string**, so the
compound reason can become the next blanket (proved); (5) the five `reds-raw-debt-*` rows live only
on `lane/rev-rawdebt`, so this branch cannot close its own rows and the ledger will go stale on
merge unless the landing lane merges the review branch first.

Reviewed in `/tmp/wt-rr3` (`git coworktree add -b lane/rev-rr3 /tmp/wt-rrr3 lane/raw-reasons`, the
existing worktree at `68f4325ec`). Every command under `sh scripts/memguard.sh 2000 180 …`, no
`.venv`, pytest via
`uv run --no-project --with pytest --with pytest-asyncio --with pytest-xdist --with pytest-timeout
--with pytest-socket pytest harness/tests/test_primitive_duplication.py -q` → **6 passed** on the
branch. The site dump is my own `ast` walk (48 sites, 49 lines with the guard footer), not the
subject's counter.

## 1. The reason table, site by site

My walk finds **48 sites in the 28 pinned files**, per-file equal to `GRANDFATHERED` (`mismatched:
{}`, pin sum 48). Every reason against every site in its file:

| file (sites) | reason | the sites' keywords | true of every site? |
|---|---|---|---|
| reel.py (4) | `_MIXED_STREAM` | `:52`/`:346` `capture_output,text,cwd`; `:277`/`:427` `check=True`, **no** capture | **yes per site, arithmetic loose** — the text says "two captured … plus **a** stream" = 3; the file has 2 + **2** |
| setup.py (3) | `_MIXED_STREAM` | `:315` `check=check,text,env` (no capture); `:327`/`:997` `capture_output,text,check=False` | **yes, exact** — 2 + 1 = 3, and `:315` streams (`run()`'s docstring: "streaming output so long installs are visible") |
| test_page_shots.py (2) | `_TEST` | `run(sys.executable, …/page_png.py, capture_output,text,check=False,timeout)` | **yes** — this is the old `_TREE` lie, correctly corrected |
| run_drills.py (3) | `_MIXED` | `Popen(…,start_new_session=True,pipes)` + 2 `run(capture_output,text)` | yes, 2+1=3 |
| build.py (2) | `_CHECKED` | `check=True` ×2; `sips` at `:137`; `except (OSError, CalledProcessError)` at `:401` | yes |
| ops.py, verify_shard.py, verify_tally.py | `_TREE` | `Popen(start_new_session=True)` + `os.killpg` (`ops:135`, `shard:132`, `tally:102`) | yes |
| sabotage.py | `_SHELL` | `Popen(shell=True, start_new_session=True, …)` | yes |
| tests_cmd.py | `_LIVE` | `Popen(stdout=PIPE, stderr=STDOUT, bufsize=1)` + a line loop | yes |
| 6 remaining `_TEST` files | `_TEST` | `git`, `NODE` + our `.mjs`, `page_png.py`, our script | yes — **except** `test_reap.py:178` |
| grab_watching.py (1) | `_PLAIN` | `run(["git","rev-parse","HEAD"], capture_output,text, **check=True**)` | **no** — see below |
| nightly_export.py (2) | `_PLAIN` | `:328` `git rev-parse` **check=True**; `:705` captured, no check, `except OSError` | **no** — one reason over two kinds |
| 6 more `_PLAIN` files, `_LANE` ×2, `_UNMERGED` ×2, mutation_check | — | `check=False`/no check; `_UNMERGED` verified on `lane/raw-runner` (`claim_kit.py:426`, `evidence.py:138` are comments only, the calls are `proc_run`) | yes / night-claim |

Three contradictions, none of which the lane introduced and two of which its new docstring makes
harder to defend:

* **`_PLAIN` on two `check=True` sites.** `grab_watching.py:418` and `nightly_export.py:328` raise
  on failure. The table's own `_CHECKED` says exactly why that is not "a plain call proc.run already
  covers": "repointing swaps an exception contract for a sentinel". Under the table's own vocabulary
  these two are `_CHECKED`, or their own reason. And the comment changed in this lane now says "one
  reason per file, **naming every kind of site that file has**" — nightly_export.py has two kinds
  under one reason.
* **`_TEST` on `test_reap.py:178`.** The reason says "it launches this repo's own CLI or git for a
  fixture". The site is `Popen([sys.executable, "-c", "import time; time.sleep(120)"],
  start_new_session=True)`: a throwaway sleeper. It is test plumbing, so the thrust survives, but the
  sentence a converter reads is false and points at the wrong difficulty — this one needs a live
  child to reap, which is a `Popen` contract, not a `_TEST` one.
* **`_MIXED_STREAM`'s singular.** For reel.py the reason describes three of four sites ("two
  captured runs … plus a stream"). Truthful per site, incomplete as a count, and no test can see it
  (§8).

`_STREAM` no longer stands on any entry — it survives only as a substring of `_MIXED_STREAM`, so a
reader who greps the reason table for it finds no row.

## 2. The alias walk, forged

`raw_spawns` on one-line sources written to a temp dir (`ast.parse` of real files, hand-built text):

```
as_alias                         -> 1     from subprocess import Popen as P      -> 1
fn_alias (run as r)              -> 1     def f(): import subprocess as sp …     -> 1
def f(): from subprocess import run        -> 1
if TYPE_CHECKING: import subprocess as sp  -> 1
doctest prose / f-string text    -> 0     local def run, no import               -> 0
getattr_spelling                 -> 0     dunder_import                          -> 0
reexport: from my_helpers import run       -> 0
star_import: from subprocess import *      -> 0
alias-of-alias: other = sp; other.run(…)   -> 0
import subprocess.run (parseable, invalid) -> 1 (counted, because `subprocess` itself is default)
```

The four shapes the lane claims (`sp.Popen`, `r([...])`, bare `from subprocess import run`, and a
function-local import — which the lane's prose claims but never tests) are **all counted**, as is a
`TYPE_CHECKING`-guarded import, because `ast.walk` does not stop at a scope. The docstring discloses
`getattr`, `__import__` and fixture text, and those are indeed missed. **Three misses are not
disclosed**: a local helper that re-exports `run`, `from subprocess import *` then `run(...)`, and
`other = sp`. None exists in the repo (`git grep -E 'import subprocess as|from subprocess import'`
finds only the test's own prose), and the widening changes **no number today** — I counted the whole
tree under the old rule and the new one: `files where the alias walk changes the count: 0`. So the
hole is closed, not pinned, exactly as claimed; the residual is one sentence in the docstring (and
the star-import case is one line of code: if `*` is imported from `subprocess`, count bare-name
calls it can resolve).

## 3. The outside pins, re-derived — and the hole the net count opens

Independent: `130 sites in 60 files` outside `scripts/`, `harness: 116`, `backend: 14`, `root: 0` —
the pin and the docstring are exact, and `_UNPINNED_DIRS`/dot-dirs explain the rest. Both directions
red:

```
convert one site in harness/bin/corpus.py, pin untouched -> AssertionError: 1 fewer spawn(s) under harness/
add harness/bin/zz_new_tool.py (subprocess.run), pin untouched -> AssertionError: 1 more spawn(s) under harness/
```

The hole is the word **net**. Do both at once — a brand-new CLI with a raw spawn and one conversion
in another `harness/` file — and the gate is green:

```
61 files with a site, 130 sites, harness pin 116  ->  6 passed
(files: harness/bin/zz_new_tool.py appears; harness/tests/test_visibility_progress.py 5 -> 4)
```

So a new tool under `harness/bin/` is not fenced by its *existence*, only by the arithmetic of that
directory's total on the day; and the "60 files" number is literature, not a pin (`OUTSIDE_PINS`
holds no file count). That is a real hole, and it is the one a conversion lane — the very lane this
pin exists to serve — will hit, because converting and adding is exactly what a migration commit
does. A file count per directory (`harness: 60`, converted down in the same commit) would close it
for one line and no new reason; it would still not stop a *swap* inside one file (convert one site,
add another in the same file). The honest statement is: the pin stops a **net addition**, not a new
spawner.

## 4. The duplicate walker's widened sentence

`_bound_twice` forged (`def f` twice, `import os` twice, `class D` + `D = 1`, and the stated limit):

```
def_twice -> {'f': [1, 2]}        import_twice -> {'os': [1, 2]}      class_then_assign -> {'D': [1, 2]}
annassign x2 -> {'A': [1,2]}      annotated_then_assigned -> {'A': [1,2]}   asyncdef x2 -> {'f': [1,2]}
if-body x2 -> {}   top-level + if -> {}   if/else -> {}   try/except -> {}   for-body -> {}   inside def -> {}
```

The docstring's sentence — "a binding is an assignment, an annotation, a `def`/`class`, or an import:
`def f` twice, `import os` twice and `class D` then `D = 1` all count" — is now **exactly true**, and
the "top level only … a pasted block inside one branch is not seen" limit is true and stated.
`harness/core`: 11 files, `{}`; the pre-fix red still reproduces on `64a7a64b8:harness/core/ran.py`
(`{'TIMEOUT': [17, 24], 'MISSING': [20, 27]}`). Two false positives the docstring does not list, both
harmless today because the walker only reads `harness/core`: `import os` + `import os.path` reads as
`{'os': [1,2]}`, and the legal declare-then-initialise pair `A: int` then `A = 2` reads as a
duplicate.

## 5. The two corrected numbers — the lane is right on both

* **`str(x.stdout)`.** The old review said "7 places"; my `ast` walk of `str(...)` calls whose
  argument mentions `.stdout`/`.stderr` finds **12 calls in 10 files**, and the docstring's
  enumeration reproduces them exactly: quick.py:239 (2 calls on the line), quick_affected.py:90,
  harness_docs.py:153/155, reviews.py:207, capacity_guard.py:185 = 7, plus five tests
  (test_core_proc:170, test_life_coverage:121, test_law_check:59, test_quick:212, test_reviews:60)
  = 12 in 10 files. The old "7" was wrong and the lane's correction is right, and it found
  `test_life_coverage.py:121` (a `str(proc_run(...).stdout)` split over lines) that a grep misses.
  One word loose: under a literal reading of `str(x.stdout)` it is **10 calls in 10 files** — three
  of the twelve wrap `.stderr` or `stderr or stdout` (quick.py:239, harness_docs.py:153,
  reviews.py:207). The number is right for the family it enumerates; the label should say "streams",
  not "stdout".
* **`setup.py:315`.** The site is `run(args, cwd=…, check=check, text=True, env=env)` inside a
  module-level helper whose `check: bool = True` is a **parameter**; the old `_STREAM` ("streams the
  child with `check=True`") was therefore accepted wrongly. The lane's correction is right, and the
  rewritten `_STREAM` (no `check` claim, "never captured") is true of it and of reel.py:277/427.
  Correcting a number and a reason the previous review accepted is exactly what a ledger needs.

## 6. The ledger: where review evidence lives, and what the landing lane must do

The lane's diagnosis is right and exact: `evidence/reds.jsonl` on this branch holds **0** rows
matching `reds-raw-debt-*`; on `lane/rev-rawdebt` it holds **5**, all `accepted`, owner "next lane
touching harness/tests/test_primitive_duplication.py" — this lane. `lane/rev-rawdebt` is based on
`18e729a04`, this lane's own base, and adds exactly three evidence files. So the fix exists, the row
cannot be flipped, and `scripts/reviews.py --check` cannot see the gap (it only validates rows that
are present, and on this branch those five findings do not exist — proved: the same 7 pre-existing
`2026-12-15-ci` problems as the base, and nothing about raw-debt).

**Ruling.** A review's evidence belongs on the tree whose bytes it reviewed, and lands with them:
either the reviewer's branch is merged into the subject branch before the fix lane starts, or (my
preference, and the cheaper one here) **the fix lane's first commit merges the review branch**. It is
three evidence files on an ancestor of this branch, so the merge is clean except for the append-only
`evidence/reds.jsonl`/`reviews.jsonl`, which must be resolved as a **union of rows, never either
side**. A review that lives only on a sibling branch no one is scheduled to land is a diary again.

**What the landing lane must do with the five:** merge `lane/rev-rawdebt` into this branch (or into
the landing commit) before landing; then set each of the five to `state: "fixed"` with
`closed: <the landing date>` and, for the three that have a proof, the test that re-reds if the fix
is reverted — `reds-raw-debt-alias-spawn` → `test_the_counter_sees_every_subprocess_method`,
`reds-raw-debt-duplicate-def` → `test_the_duplicate_walker_sees_a_def_an_import_and_a_class`,
`reds-raw-debt-scope-outside-scripts` → `test_no_directory_outside_scripts_gained_a_raw_runner`. The
two **reason** rows (`…-stream-reason`, `…-tree-reason`) have no test on either side: flipping them
to `fixed` is a voucher by the reviewer, not a proof, because no command reads a reason string (§8).
Name them as such in the `cause`.

## 7. Provenance of the new tests

The alias tests are **hand-built sources** — seven one-line strings written to `tmp_path` and then
`ast.parse`d by the real `raw_spawns`. They are real parses of real files (no mocking, no fake tree
object), so the counter is exercised for real; they are not a walk of the repository's own files,
which is why the alias widening changed no number today (§2). Two provenance slips: the docstring
says "function-local imports count too, because `ast.walk` does not stop at a scope" and **no case in
the test is a function-local import** (it works — my forge proves it — but the sentence is not
pinned); and the case named `function_alias.py` is a *function-name* alias (`run as r`), not a
function-local import, which is exactly the kind of name that makes a reader believe the other one is
tested. The duplicate-walker test is likewise a hand-built source, and its assertion is exact
(`{"f": [1, 2], "os": [3, 4], "D": [5, 6]}`), so that one is fine.

## 8. The compound reason is not checked either — the blanket is back

No test in the file reads a reason string: `GRANDFATHERED`'s second element is used only in
`sum(sites for sites, _why in …)`. Forged in a scratch worktree: `scripts/edition_reel/loop.py` has
**one** site, one captured run, and its reason `_PLAIN`; relabelled to `_MIXED_STREAM` ("two captured
runs … plus a stream"):

```
1 file changed, 1 insertion(+), 1 deletion(-)   ->  6 passed
```

A compound claim about two kinds, on a file with one kind, is green. That is the same door the old
`_STREAM` walked through: reasons are prose and nothing can disagree with them, so the next tired
lane can paste `_MIXED_STREAM` over anything it does not want to describe. The lane cannot close
this alone (the reason is a human judgement), but it should not imply otherwise: the changed comment
("naming every kind of site that file has") is a promise with no instrument behind it.

## The one reason I would delete

**`_PLAIN` on `scripts/nightly_export.py`.** It is the file the compound reason was invented for and
did not get: `:328` is `git rev-parse` under `check=True` (raises) and `:705` is a captured engine run
that catches `OSError`, so one "plain call proc.run already covers" covers two different contracts.
Deleting it and giving the entry a compound ("a checked git read that raises, plus a captured engine
run whose OSError is a report") is the smallest true change, and it makes the new compound machinery
pay for itself on a second file. `_STREAM`, now unreachable as an entry reason, is the other free
deletion.

## Not proved

* That `_LANE`'s two files (`check_sizes.py`, `static_delta.py`) were genuinely held by another lane
  — a claim about the night, not the code; the sites are ordinary captured runs either way.
* `make verify-fast` / `verify-full`: not run (other lanes share this tree). The gate's own file:
  6 passed on the branch, 0 new `reviews.py --check` problems.
* That `core/restore` — the destination named by mutation_check.py's reason — exists: it does not,
  anywhere in the tree. The reason is a plan, and `_PLAIN`'s siblings cannot be judged against it.
