# rev-code — the newest code: does it refuse, or guess?

**Reviewer** `lane/rev-code` · **worktree** `/tmp/wt-revc` · **base** `origin/land/batch2` @ **771f3ffac** ·
**rows** `evidence/reviews.jsonl` (`grid: "code-2"`, 7 rows) · **reds** 13 `open` rows, owner + `opened` ·
review-only: no product file changed.

## TL;DR — three of the brief's six subjects are not on this tree

`harness/core/capacity_profile.py`, `scripts/reap.py` and `scripts/quick.py` are **absent** at 771f3ffac.

```
git cat-file -e 771f3ffac:scripts/reap.py                      -> exit 1 (absent)
git ls-tree -r --name-only 771f3ffac | grep -Ei 'capacity_profile|reap|quick'  -> (nothing)
git show 771f3ffac:conftest.py | grep -c xdist                 -> 1   (a comment, no hook)
git show 771f3ffac:Makefile    | grep -c '^reap:'              -> 0
```

They live at `fcf6fdd28` / `f55025664` / `c8d2b572c`, and `git branch -r --contains` names **no remote** for
any of them. So **LAW-QUEUE 62 — "the fleet's width is now guarded at the source" — is true of a branch nobody
merged.** A reader of the law believes the machine is guarded; the head has no clamp. Reviewed as bytes at
their own shas, labelled UNMERGED below.

## The known defects: two refuted, one refuted-and-fixed

| the brief's suspicion | verdict | the measurement |
|---|---|---|
| the `pytest_configure` backstop is unreachable for `-n 0` / `-n logical` / `--dist loadfile` | **refuted** | see below — reachable, and it rewrites `tx`, which is the line that matters |
| a released claim lets `reap` kill a live suite | **refuted for the guard**, the residual gap is documented | planted ppid-1 process: kept under a live claim, a candidate at `--ttl 0` |
| `facts --check` writes the ledger | **refuted — already fixed** | `main()` returns from `check()` before `write(rows)`; the tree stayed clean across 8 `--check` runs |

**The backstop, measured with the real functions** (`laptop-shared`, `max_njobs 2`):

```
-n 18      -> numprocesses=2  AND  len(option.tx)=2      "xdist workers clamped 18 -> 2 by profile laptop-shared"
-n 0       -> (0, False)       serial stays serial, never made parallel
-n logical -> auto hook returns 2; backstop then sees int 2 -> one line, no double print
-n 2       -> no clamp, no line                             --dist loadfile + no -n -> numprocesses None -> no-op
```

The load-bearing line is `config.option.tx = ["popen"] * total`. xdist's `NodeManager` reads **`tx`**
(`parse_tx_spec_config`), and `pytest_cmdline_main` builds `tx` **before every `pytest_configure`** — so a
backstop that only rewrote the count would have printed a clamp and spawned eighteen workers. It rewrites `tx`.
`pytest_configure` is `@pytest.hookimpl(tryfirst=True)`. **A guard that clamps at creation, not launch.**

**`reap`'s guard, measured both ways** on a planted process (ppid 1, runner name, cwd inside the live claim;
killed after the test, 0 survivors):

```
claim live    -> kept:    (53221, 'live claim held by rev-code')     candidates: none
claim expired -> candidate: 53221  'parent gone (ppid 1)'            bare listing exit 1, nothing killed
```

`if lane: kept; continue` **precedes** the `ppid == 1` branch: a claim outranks rule 1's proof. An absent
`lsof` fails safe (`if not row.cwd: continue`). Costs `--execute` **and** `--quiet-worktrees`.

## What is left, per module (the grid)

| module @ sha | bound | refusal: malformed / absent / empty | second reader | revert test |
|---|---|---|---|---|
| `facts.py` 771f3ffac | 42 rows @ sha, 0.5 s | **crash** (`null`/`[]`/`{}` → `TypeError`, syntax → `JSONDecodeError`, all exit 1) · **absent tool reads as stale** (5 broken vs 3) · empty **exit 2** · missing **exit 2** | `scripts/tests/test_facts.py` 10 tests | **none** for `check()` |
| `life_sources.py` 771f3ffac | `GIT_TIMEOUT` 30 s | **`null` claim → `AttributeError` in `cover()`** · **absent `git` → `FileNotFoundError`** · empty → `[]` (honest) | `test_life*.py` (no PATH test) | partial; no absent-binary case |
| `ops.py` 771f3ffac | per step 45–300 s, `BUDGET_S` printed | absent tool **NOT MEASURED** ✓ · timeout → `killpg` ✓ · target absent proved by `git show HEAD:Makefile` ✓ | `harness/tests/test_ops.py` | yes |
| `capacity_profile.py` fcf6fdd28 | width 2 · line printed once | **malformed rung fails open** (18 workers, no line) · absent module → no clamp, silent · `-n 0` never widened ✓ | `test_capacity_profile.py` 304 lines | yes |
| `reap.py` f55025664 | `TERM_GRACE_S`, `--ttl` | absent `lsof` fails safe ✓ · empty → `nothing to reap`, exit 0 ✓ · **`null` claim row would crash** | `test_reap.py` 217 lines | yes |
| `quick.py` c8d2b572c | `--cap` printed | exit 2 = cannot measure, tested ✓ | `test_quick.py` 27 | yes |

**The one shape that recurs.** Three readers pass a JSON `null` through where a sibling guards it:
`life_sources.read_claims` vs `read_events` (same file, 250 lines apart — `isinstance(parsed, dict)`);
`facts.check`; `reap.live_checkouts`. LAW-QUEUE 48 asks every reader for valid / malformed-syntax /
malformed-shape. **The pattern is already in the tree and has not spread.**

**Two `--check`s that write.** `facts --check` is now clean; **`make ops ARGS=--check` is not** — `main` runs
`loop(dry_run=False)`, `write_page` always writes, and `args.check` is read afterwards. LAW-QUEUE 52's rule
survived in the file that quotes it and was fixed in the file that broke it.

**§58 inverted inside `ops`.** The plan is `report(4) scorecard(5) life(6) reds(7)` and all three before
`reds` are writers; `reds` refuses a dirty tree (`scripts/reds.py` on a one-line edit → **exit 2 in 0.1 s**).
On any night a page changes, the loop's reds row is **structurally NOT MEASURED**.

## The command-test and the comment-test

* **A test passes on its own comment** — `facts --check`'s four failures are all invisible to its 10 tests,
  because none calls `check()`. That is the comment test failing: the tests exercise `build()`/`render()` and
  describe a check path nothing runs.
* **The revert test is `none`** for exactly that path. Everywhere else in the set (ops, capacity, reap, quick)
  a revert reds a named test.

## The five commands run, and the ones skipped

Ran: `scripts/facts.py --check` (honest, `null`, `[]`, `{}`, syntax, empty, missing, `PATH=/usr/bin:/bin`);
`scripts/reap.py --json` + `--ttl 0` against a planted process; `scripts/ops.py --dry-run`; `scripts/reds.py`
on a dirty tree; `scripts/reviews.py --check`. **Skipped:** `make reds` (301 s, and it refuses a dirty tree —
its 0.1 s refusal was measured instead), `make ops` (a writer), any `harness/tests` run, `-n` live runs of the
clamp (falsified against the real functions with a fabricated config — no fork bomb on the owner's laptop).

**Every command held under 300 s**; the longest was 0.5 s.

## What I could not find

No test anywhere removes a binary from `PATH` to prove a refusal contract (LAW-QUEUE 47), so "an absent tool
is NOT MEASURED" is unproven for `facts`, `life_sources` and `reap` on the machine that wrote them. `ops.py`
is the one module whose absent-tool path is code (`ran.missing → NOT MEASURED`), and it has no test doing it.

## Handoff

1. The §38/§62 contradiction first: either land the clamp or correct the law. Today the law overstates the tree.
2. `isinstance(parsed, dict)` at three readers — one pattern, already written in the tree.
3. `ops --check` should not call `write_page`; `reds` should precede the writers.
4. `facts` ledger: refresh it, or every lane inherits a red `--check`.
