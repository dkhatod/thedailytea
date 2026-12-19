# quick-clean-tree-sizes-pass2 — work log

**Wall clock:** 2026-12-16T16:00 → 2026-12-16T17:00 (~60 min)   **Tip at start:** `7f4e16a67`
(on `b88af8a04`)   **Base after rebase:** `9b6d5adb5` (`origin/land/final5`)   **Worktree:**
`/tmp/wt-qcs2`

## LOG

```jsonl
{"t": "~16:00", "stamp": "derived", "why": "lane start"}
{"t": "~16:02", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q", "exit": 1, "why": "red before at 7f4e16a67: 2 failed, 8 passed (quick.py 691 vs 697; explain 83/40/11/20/12 vs 84/40/11/20/13)"}
{"t": "~16:03", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_check_sizes*.py scripts/tests/test_quick*.py -q", "exit": 1, "why": "red before at 7f4e16a67: 1 failed, 95 passed (prune-2 stale budget rows 337/159 vs 332/131)"}
{"t": "~16:05", "stamp": "observed", "cmd": "git rebase origin/land/final5", "exit": 0, "why": "6 commits rebased onto 9b6d5adb5; STATE.md, tip_stamps.json, census.json conflicts resolved by taking the floor's STATE/stamps and re-deriving census"}
{"t": "~16:08", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q", "exit": 1, "why": "red before at rebased tip: still 2 failed, 8 passed"}
{"t": "~16:09", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_check_sizes*.py scripts/tests/test_quick*.py -q", "exit": 1, "why": "red before at rebased tip: 1 failed, 95 passed; PINNED_WRITTEN_50 a58ae256 vs computed e6e2c539"}
{"t": "~16:12", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q", "exit": 0, "why": "green after doc rows fixed: 10 passed"}
{"t": "~16:14", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_check_sizes_clean_tree.py -q", "exit": 1, "why": "red before alias fix: 1 failed, 3 passed (--changed @ exited 0 vacuous)"}
{"t": "~16:25", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_check_sizes*.py scripts/tests/test_quick*.py -q", "exit": 0, "why": "green after pin + alias fix + budget record: 97 passed"}
{"t": "~16:30", "stamp": "observed", "cmd": "make verify-changed BASE=9b6d5adb5", "exit": 2, "why": "red: raw subprocess under scripts (test_primitive_duplication), walls STALE, nested-make BASE artifact; moved the git call to harness.core.proc.run"}
{"t": "~16:35", "stamp": "observed", "cmd": "make walls-refresh", "exit": 0, "why": "re-read parameter-proofs 17/17, scenarios 49 cases, parity 76 passed at 3914d7953 (51.5 s measured)"}
{"t": "~16:40", "stamp": "observed", "cmd": "make land-suite", "exit": 0, "why": "1846 passed, 4 skipped, 0 failed in 715.2 s; receipt digest 7a1bf7eeffe4, sha 27d89c1e1b06"}
{"t": "~16:52", "stamp": "observed", "cmd": "make tip-audit ARGS=--require-tip", "exit": 0, "why": "66/66 check(s) pass, 0 red, 0 of 4 walls STALE, staleness checked, tree clean at 6c296d595"}
{"t": "~16:55", "stamp": "observed", "cmd": "uv run python scripts/verify_changed.py --base 9b6d5adb5", "exit": 0, "why": "green: static 10.3 s + tests 274.3 s, 584 passed, 38 test files selected"}
{"t": "~16:57", "stamp": "observed", "cmd": "uv run python scripts/check_sizes.py --changed 9b6d5adb5", "exit": 0, "why": "8 changed file(s) checked, 0 over budget, 1 over ceiling (scripts/explain_gates.py, recorded debt, not growth)"}
{"t": "~16:58", "stamp": "observed", "cmd": "uv run python scripts/static_delta.py --base 9b6d5adb5", "exit": 0, "why": "PASS — format, pyrefly, sizes: 0 introduced, 0 pre-existing, 0 fixed"}
```

## 1. Where I started, and why there

The blind review named two blockers: the census commit left `docs/projection-layer-design.md`
stale (2 failed / 8 passed) and the owning tests were 1 failed / 95 passed once rebased onto the
floor tip. I read the review JSON first, created `/tmp/wt-qcs2` with `git coworktree add -b
lane/quick-clean-tree-sizes-pass2`, reproduced both reds at `7f4e16a67`, then rebased onto
`9b6d5adb5` and reproduced both again before touching code.

## 2. The recon that paid, and the recon that did not

- **Paid:** running the failing tests first gave the exact doc rows (test assertion names them)
  and confirmed the review's pin mismatch verbatim after rebase.
- **Paid:** computing the written set with the test's own formula (scratch copy + `--write`)
  instead of typing the hash; the count moved again when the alias guard pushed
  `check_sizes_base.py` past 50 lines (1745 → 1746).
- **Did not pay:** looking for a doc writer. `rederive.py` writes census/EXPECTED/reachable/report/
  stamps, not `docs/projection-layer-design.md`; `lane/projection-doc-derived` points at the floor
  tip, and the doc rows are still hand-maintained against the census.

## 3. Decisions, and what decided them

- **Alias boundary (owner choice: reject).** `--changed` is the working-tree form whenever the ref
  is a git spelling of HEAD; refusing closes the bypass. A named ref that happens to point at HEAD
  stays a vacuous green, because the original defect was a clean checkout at `origin/land/final5`
  naming a base.
- **Helper location.** `check_sizes.py` sits exactly at its recorded 439-line budget and
  `check_sizes_paths.py` at 64; the ref classifier went into `check_sizes_base.py`, which already
  owns the other `--changed` ref question.
- **Brief correction.** The brief's sum `262 → 263` came from the pre-rebase floor; at the rebased
  tip the census totals are explain 84, selftest 82, tip-audit 60, scorecard 43 → sum **269**.

## 4. Dead ends, with their price

- Putting `is_head_spelling` in `check_sizes_paths.py` grew a 64/64 budget file and failed the
  write-tree pin test (`recorded budget 64, now 95`). ~4 min; reverted and moved to
  `check_sizes_base.py`.
- A raw `subprocess.run` for `git rev-parse` reddened
  `harness/tests/test_primitive_duplication.py::test_no_file_under_scripts_gained_a_raw_runner`;
  fixed by using `harness.core.proc.run` and reading `text_out`. ~3 min.
- Keeping the lazy `import check_sizes_base` inside `if floor_ref:` and adding a second import in
  the refusal branch would have cost two lines against the 439 budget; hoisting one top-level
  import and collapsing the floor block to a ternary left `check_sizes.py` at 435, recorded with
  `--write scripts/check_sizes.py` (a shrink is allowed).

## 5. What I could not find

Whether the root-fix lane `lane/projection-doc-derived` has a doc writer beyond `rederive.py`:
the branch pointer equals `origin/land/final5` (no unique commits visible here), and `rederive.py`
does not touch the projection doc.

## 6. Where I waited

- `git rebase origin/land/final5`: three conflicts (`STATE.md`, `scripts/tip_stamps.json`,
  `evidence/projection/census.json`), resolved in ~3 min by re-deriving census rather than picking.
- `make walls-refresh`: 51.5 s measured (parameter-proofs 52.6 s, scenarios 5.1 s, parity 9.7 s).
- `make land-suite`: 715.2 s (1846 passed, 4 skipped).
- `verify_changed --base 9b6d5adb5`: 288.3 s (static 10.3 s + tests 274.3 s, 584 passed).

## 7. What I would delete, and what I would keep

- **Delete:** the literal `args.changed == "HEAD"` test as the definition of the working-tree form;
  the predicate now lives in `check_sizes_base.is_head_spelling`.
- **Keep:** the vacuous-green answer for a named ref at HEAD. It is what let the floor's clean
  checkout pass `make quick BASE=origin/land/final5`.

## 8. What I would tell the next lane, in three lines

1. After any rebase onto the floor, re-run both `test_projection_census.py` and
   `test_check_sizes*.py` before touching anything — the floor's re-derives can mask or move both.
2. `PINNED_WRITTEN_50` moves when a new file crosses 50 lines, even an unrecorded sibling module;
   recompute it with the test's own formula at the FINAL tree.
3. `check_sizes.py`, `check_sizes_paths.py` and `check_sizes_guard.py` are all at their recorded
   budgets; new helpers must go in an unrecorded sibling or a new under-ceiling module.

## 9. Honest numbers

- Blocker 1: 2 failed / 8 passed → 10 passed **evidenced** (pytest runs above).
- Blocker 2: 1 failed / 95 passed → 97 passed **evidenced**; written set 1745 → 1746 after the
  alias split crossed 50 lines **evidenced** (formula script).
- Alias followup: `--changed @` exit 0 vacuous → exit 2 refusal on `@`, `HEAD~0`, `HEAD^0`, `@~0`,
  `@{0}` **evidenced** (new test red then green).
- `verify-changed BASE=9b6d5adb5` through `make` reds only on
  `test_verdict_base.py::test_make_verdict_passes_a_base_only_when_the_caller_named_one` because
  make exports BASE to the nested `make -n verdict`; run directly, `verify_changed.py --base
  9b6d5adb5` is green (584 passed) **evidenced**. `make verify-docs` stops at `harness.py scrub`
  on four pre-existing home-path findings in untouched files; the later doc checks were run
  individually and are green **evidenced**.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make quick` — `not_run`: the brief named the exact tests and the tree has other lanes' movement.
- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_run` (lane hands off a branch; no merge).
- `make lanes` — `not_used` (single worktree `/tmp/wt-qcs2`, no shared checkout edited).
