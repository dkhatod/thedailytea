# recorder-gap — work log

**Wall clock:** 2026-12-15T11:05:00-05:00 → 2026-12-15T12:05:00-05:00 (brief: 45 min, over)
**Tip at start:** 3b0a23b2f (land/final5, detached → `lane/recorder`)   **Files touched:** 6 + this log

## The premise, corrected at the caller

The brief's measured state was read at `origin/main`, where it is still true: `git show
origin/main:Makefile | grep -c KIT_GUARD` → **0**, and `origin/main` has no `scripts/memguard.sh`.
On the base this lane was given (land/final5, 3b0a23b2f) the guard is **landed** — `Makefile:13`
declares `KIT_GUARD`, and seven recipes already route through it, `selftest:` and `law-check:`
among them. So nothing was written for the guard; it was reused. Of the brief's three blind spots,
two were already attended and one (`verify-fast`'s suite stage) was not.

## What landed (3 commits + 2 housekeeping)

- `Makefile` — the `suite=` stage of `verify-fast` now starts with `$(KIT_GUARD)`; `verify-fast`
  raises `KIT_CAP`/`KIT_TIMEOUT` **target-locally** to 6144 MB / 2400 s (a measured suite peaks at
  2 053 MB and runs for minutes — the kit's 2048/300 would have killed a green gate at 137).
- `harness/session/receipts_rows.py` — `verify-fast` joins `KIT_WITNESS` (witness
  `harness/bin/observe`), so its row corroborates instead of printing "label only, not adoption".
- `scripts/memguard.sh` — **the guard's defect this exposed**: the capacity helper was started with
  `PYTHONPATH=<checkout>`, the helper forks the child, and `harness/bin/harness.py` on that path
  shadows the `harness` package — the wrapped gate exited **2 on a clean tree**. The helper now
  reaches the checkout through `-c` + `sys.path`, so nothing is inherited and `$@` is not rewritten
  (the receipt's `cmd` stays the command the lane typed).
- Tests: `test_kit_receipts.KIT` 7 → 8 + the guard's import transparency;
  `test_kit_wiring` asserts the parsed set by name, eight.
- Docs: `docs/harness/ADOPTION.md` and `docs/testing-visibility.md` said "seven" and name the eighth.

## LOG

```jsonl
{"t": "2026-12-15T11:05:00-05:00", "stamp": "observed", "why": "lane start", "note": "worktree from land/final5 = 3b0a23b2f"}
{"t": "2026-12-15T11:20:00-05:00", "stamp": "observed", "cmd": "git grep -n KIT_GUARD -- .", "exit": 0, "why": "the guard IS on this base: Makefile:13 plus seven recipes; the brief's premise is origin/main's"}
{"t": "2026-12-15T11:22:00-05:00", "stamp": "observed", "cmd": "git show origin/main:Makefile | grep -c KIT_GUARD", "exit": 0, "why": "0 — origin/main ships a toolbelt-less Makefile: a finding, not my change"}
{"t": "2026-12-15T11:31:00-05:00", "stamp": "observed", "cmd": "pytest scripts/tests/test_kit_receipts.py scripts/tests/test_kit_wiring.py -q", "exit": 1, "why": "red first: 3 failed, 7 passed — the gate is unguarded and the parser cannot see an eighth"}
{"t": "2026-12-15T11:38:00-05:00", "stamp": "observed", "cmd": "pytest scripts/tests/test_kit_receipts.py scripts/tests/test_kit_wiring.py -q", "exit": 0, "why": "green after the wiring: 10 passed in 5.43s"}
{"t": "2026-12-15T11:44:00-05:00", "stamp": "observed", "cmd": "verify_stages.py --stage 'suite=TDT_KIT=verify-fast sh scripts/memguard.sh 6144 2400 uv run python harness/bin/observe run verify-fast -- uv run pytest scripts/tests/test_kit_receipts.py'", "exit": 2, "why": "the guarded suite red on a CLEAN tree: ModuleNotFoundError: No module named 'harness.core' — the guard's PYTHONPATH leak, not the gate"}
{"t": "2026-12-15T11:52:00-05:00", "stamp": "observed", "cmd": "sh scripts/memguard.sh 512 30 sh -c 'echo $PYTHONPATH'  (unset and set)", "exit": 0, "why": "the child now sees <unset> and /x/y: the caller's path, never the helper's"}
{"t": "2026-12-15T11:58:00-05:00", "stamp": "observed", "cmd": "make selftest ARGS='--only vocabulary' / make law-check / the verify-fast suite stage (temp lake)", "exit": 0, "why": "three pairs: unwrapped 0 rows, wrapped 1 row each, kit/lane/exit/seconds filled"}
{"t": "2026-12-15T12:02:00-05:00", "stamp": "observed", "cmd": "ruff check .  (repo-wide)", "exit": 0, "why": "All checks passed, after one E501 in the new test's docstring"}
{"t": "2026-12-15T12:04:00-05:00", "stamp": "observed", "cmd": "pytest test_memguard.py / test_capacity.py -k 'guard or memguard or receipt' / test_lanes_claim_verbs.py", "exit": 0, "why": "10 + 6 + 36 passed: the guard still measures, and the parser's consumer still agrees"}
```

## Still open (named, not touched)

- **`git merge` writes no row.** The other hole in the census, and no target owns it: a merge is
  typed, not made. `harness-local/merge.sh` is the nearest owner.
- **`origin/main` is the toolbelt-less tree.** Every lane that starts from `main` cannot emit a kit
  row at all — the denominator finding in `ADOPTION.md`, now with the gate added to it.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
