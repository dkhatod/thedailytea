# quick-fixes — work log

**Wall clock:** 2026-12-15T01:07:20-05:00 → 2026-12-15T03:20-05:00   **Commands:** 52
**Tip at start:** 21d9bc448   **Tip at end:** 6ff3c61ed   **Files touched:** 14
**Claim:** `scripts/quick.py scripts/quick_affected.py scripts/ops.py Makefile scripts/tests/test_quick.py`
(plus `scripts/ops_types.py`, `scripts/quick_page.py`, `scripts/tests/{conftest,quick_lake,test_quick_row}.py`,
`harness/tests/test_ops.py`, `AGENTS.md`, `docs/README.md`, `docs/testing-and-deployment.md`)
**Other lanes' claims at start** (advisory, naming only): `cost-git` on `Makefile` (7 m old),
`lake-feed` on `scripts/quick.py` + `scripts/ops.py` (16 m old), `land-quick` on 4 of the 5 paths
(1 h 27 m old, expiring). The registry is the truth; I widened as `quick-fixes` and named each here.

## LOG

```jsonl
{"t": "2026-12-15T01:07:20-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-15T01:14:00-05:00", "cmd": "python /tmp/qhrev/attack_{blank2,render,shape,rule,ops2}.py", "rc": 0, "bytes": 1706, "stamp": "observed", "why": "red first: all five attacks print the defect (blank RED, RED hiding NOT MEASURED, recent-red over sorted(), NOT MEASURED for 3 reds)"}
{"t": "2026-12-15T01:35:00-05:00", "cmd": "pytest scripts/tests/test_quick{,_row}.py harness/tests/test_ops.py", "rc": 1, "bytes": 18459, "stamp": "observed", "why": "red first: 14 failed, 64 passed — after splitting test_quick.py 675→359 (`test_quick_row.py` 228, `conftest.py` 114, `quick_lake.py` 47)"}
{"t": "2026-12-15T02:05:00-05:00", "cmd": "pytest scripts/tests/test_quick{,_row}.py harness/tests/test_ops.py", "rc": 0, "bytes": 91, "stamp": "observed", "why": "green: 78 passed in 1.9 s"}
{"t": "2026-12-15T02:20:00-05:00", "cmd": "make quick x3 (lane/quick-fixes)", "rc": 2, "bytes": 18636, "stamp": "observed", "why": "after: exit 1, 2 red(s), 9.4/9.4/9.3 s; rows byte-identical with seconds stripped — 2 red(s) is (this box, 2026-12-15), and 9.4 s is this box too; the red count is worktree-dependent, so it is not a property of the commit"}
{"t": "2026-12-15T02:35:00-05:00", "cmd": "python scripts/quick.py --base 1084f1eaa x3 (detached 21d9bc448)", "rc": 2, "bytes": 18132, "stamp": "observed", "why": "before: 11.6 s/3 reds/exit 1, 8.6 s/3 reds/exit 1, 59.4 s/4 reds/exit 2 — F6 caught live on the third run; every count and second here is (this box, 2026-12-15)"}
{"t": "2026-12-15T02:40:00-05:00", "cmd": "python scripts/quick.py --base 1084f1eaa @ 21d9bc448 and @ 6ff3c61ed (/tmp/qv-base)", "rc": 1, "stamp": "observed", "why": "F4 re-measured: 3 red(s) at BOTH shas on this box (raw-runner, static, sizes), not 3 then 2. The before/after pair above is box- and worktree-dependent: `static` lints the gitignored harness-local/** and `sizes` charges an unclaimed detached tree with the branch's debt (§8.3). The review measured 2/2 at both shas; this box reads 3/3. Keep the pair, date it, and do not read it as a property of the fix."}
{"t": "2026-12-15T02:50:00-05:00", "cmd": "make selftest / law-check / explain", "rc": 0, "bytes": 0, "stamp": "observed", "why": "see the report's command table"}
```

## 1. Where I started, and why there

At the caller: the page a lane reads is `render()`'s row, and the exit code `ops_types.status_of`
reads. Both were already diagnosed by the blind review (`/tmp/qhrev/REVIEW.md`), so the reading was
one file deep — `scripts/quick.py` — plus the two places its exit code lands (`scripts/ops_types.py`,
`Makefile:784`) and the sort that names its order (`scripts/quick_affected.py:325-350`).

## 2. The recon that paid, and the recon that did not

**Paid.** (a) Running the five attack scripts *before* touching anything: each one reproduces a
finding in under a second, and after the fixes each has a one-line predicate that fails before and
passes after — a cheaper proof than any test I could have written from the review's prose. (b)
`grep -n "def " scripts/quick.py`: the split point for the 700-line bill is obvious once the four
stages are listed. (c) Reading `ops_types.status_of` and `ops.py:350-362` together: the `selftest`
special case *is* the rule, so the fix is to move it into the mapper and delete the special case
(one home for "a red is a red").

**Did not pay.** Reading `docs/harness/HOWTO-*` for the row format: no page quotes it, the module
docstring is the authoritative page. Hunting for a `full N/N` case on this tree twice: the lake
here has edges only for whole test files (18 of them), which is why the after page reads
`ordered: alphabetical`.

## 3. Decisions, and what decided them

1. **Exit codes: 1 if any stage is red, else 2 if any declined, else 0.** The declined stage keeps
   its own `NOT MEASURED` row, so both facts survive. Decided by `ops.py:355-362`, which records the
   same ruling for `selftest` ("Three reds is a red no matter which code carries it").
2. **`status_of` reads the printed `N red(s)` for every step, not a `selftest` special case.** The
   attack script calls `status_of` directly, so the fix has to live there; and one rule with one home
   cannot drift from the one caller that needed it first.
3. **A killed `static`/`sizes` child is `NOT MEASURED` with its reason**, exactly as `affected` was
   already. §59: `proc.py:80-81` discards a killed child's streams, so a kill cannot be a red.
4. **The rule is the sort that ran: `recent-red` iff `ordered != sorted(nodes)`.** Presence was the
   bug; discrimination is the claim.
5. **The state is `Stage.measured`, not `skipped and not detail`.** `detail` is prose, and `main()`
   appends a `dirty:` line to it, so a dirty tree once read `green`. A default of `False` makes a
   forgotten assignment read `skipped` (honest: no verdict earned), never `green`.
6. **The row shows both facts** (`RED … (and NOT MEASURED: …)`) rather than letting one outrank the
   other; the exit code is 1, so the row cannot silently carry the 2's meaning.
7. **The third facet stays, and is tested.** `partial NOT MEASURED/40 (time)` says the numerator is
   unknown; deleting it would make a killed run claim `partial 40/346`.
8. **`quick.py` split at 673/700: `render` + `FOOTER` → `scripts/quick_page.py`**, re-exported so
   `quick.render` is still the name. The alternative — moving the `affected` stage — collides with
   `rev2-quick`/`lake-feed`'s live claims on `quick_affected.py`.

## 4. Dead ends, with their price

- **A `note` field for the `dirty:` line.** Three lines of plumbing to fix a state rule that was
  asking the wrong question; replaced by `measured`. Cost ~5 minutes.
- **Fixtures imported from a `quick_lake.py` helper.** Ruff reads an imported fixture name used only
  as a test parameter as `F811` (redefinition of an unused import), so the fixtures went to this
  directory's `conftest.py` and the helper kept only the two plain functions. Cost one failed ruff run.
- **`from quick import Stage` in `quick_page.py`.** A cycle (`quick` imports the page): the child
  entry-point test caught it (`ImportError: cannot import name 'FOOTER'`), fixed with
  `TYPE_CHECKING`. Cost one red test, which is the point of that test.
- **A blanket `run.tail` → `ran.text` change in `status_of`.** The review's attack script stubs a
  duck-typed `Ran` with only `tail()`, so `ran.text` crashed it; `tail(4)` reads the same lines and
  keeps the mapper on the interface it already used. Cost one crashed attack run.

## 5. What I could not find

`evidence/reviews/quick.md` (named by the previous lane's brief) — still absent. The findings came
from `/tmp/qhrev/REVIEW.md` and the five attack scripts, which is the stronger source: they run.

## 6. Where I waited

Nowhere over 60 s. The longest commands: `make quick` 9.4 s, the three test files 1.9 s,
`static_delta` 2 s, `make selftest` 8 s, `law-check` 3 s. One `make quick` on the *pre-fix* detached
tree took **59.4 s** (its shape stage over-promised at 20.3 s and its sizes stage at 15.2 s) — that is
the defect's cost, not mine.

## 7. What I would delete, and what I would keep

**Delete:** `stage_affected`'s `elif read.total:` branch's `sample_facet(selected=read.total, capped=0,
ran=0)` — it can only be reached with `total > 0` and no nodeids, and prints `partial 0/N` for a
stage that selected nothing runnable. **Keep:** the five attack scripts. They are the cheapest
regression suite this module has, and two of the six fixes (F1, F2b) are shapes no unit test was
watching for.

## 8. What I would tell the next lane, in three lines

1. `ops_types.status_of` is now the one place where "a run that already holds a red is red" lives —
   do not re-add a per-step special case beside it.
2. `Stage.measured` is what the row's state reads; a new stage that forgets to set it reads `skipped`,
   never `green`, and `test_a_stage_that_measured_some_candidates_never_reads_skipped` says why.
3. `check_sizes --changed <base>` charges an **unclaimed** worktree with the whole branch's debt
   (`branch: 191 changed · 12 over ceiling`), which is why `make quick`'s sizes stage is red on a
   detached tree and green in a claimed one: claim first, then measure.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
