# quick-clean-tree-sizes — work log

**Wall clock:** 2026-12-16T13:21 → 2026-12-16T13:56 (~35 min)   **Commands:** 6 logged   **Guarded seconds:** unknown
**Tip at start:** b88af8a04   **Tip at end:** dca14a6e0   **Files touched:** 11
(`make lane-start` ran at 13:54, so its opening row and `Tip at start` read the final tip; the real
start is the first `make quick` below, 13:22, in a clean worktree at `b88af8a04`.)

## LOG

```jsonl
{"t": "2026-12-16T13:54:34-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~13:22", "stamp": "derived", "cmd": "make quick BASE=origin/land/final5", "exit": 1, "why": "reproduce the brief's red on a clean tree at b88af8a04: sizes RED, 'size: name a base to measure the branch: --base origin/main, or --changed origin/main'"}
{"t": "~13:31", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_check_sizes.py::test_changed_with_a_named_base_on_a_clean_tree_is_vacuous_not_a_refusal scripts/tests/test_quick.py::test_a_clean_tree_sizes_run_arrives_as_vacuous_green_not_a_blank_row", "exit": 1, "why": "red first: both new tests failed against the unfixed tree"}
{"t": "~13:37", "stamp": "derived", "cmd": "make verify-static FILES=scripts/check_sizes.py scripts/quick.py scripts/explain_gates.py scripts/tests/test_check_sizes.py scripts/tests/test_check_sizes_clean_tree.py scripts/tests/test_quick.py", "exit": 0, "why": "ruff, format, pyrefly, doc headings, doc freshness, vocabulary on the changed files"}
{"t": "~13:45", "stamp": "derived", "cmd": "make quick BASE=b88af8a04", "exit": 1, "why": "green after on the lane branch: sizes green, 6 changed file(s) 0 over budget; shape still names two pre-existing reds"}
{"t": "~13:47", "stamp": "derived", "cmd": "make quick BASE=lane/quick-clean-tree-sizes (clean detached worktree at the fix)", "exit": 1, "why": "the brief's case: empty diff against a named base -> sizes green, detail 'size: green (vacuous: nothing changed, so nothing was checked)'"}
{"t": "~13:50", "stamp": "derived", "cmd": "make verify-changed BASE=b88af8a04", "exit": 2, "why": "static green, 36 files / 556 passed, 5 failed: 3 walls STALE from my inputs, 1 nested-make BASE artifact, 1 pre-existing prune-2 budget red"}
{"t": "~13:52", "stamp": "derived", "cmd": "make walls-refresh", "exit": 0, "why": "parameter-proofs 17/17, scenarios 49 cases, parity 76 passed, recorded at 7afec42d8"}
```

## 1. Where I started, and why there

The brief said `make quick BASE=origin/land/final5` is red in `sizes` on a clean tree, and named
two suspects: `scripts/quick.py:430` (caller) and `scripts/check_sizes.py:265` (callee). The red
reproduced on the first command in a fresh `git coworktree add -b lane/quick-clean-tree-sizes
/tmp/wt-qcs origin/land/final5` (`b88af8a04`):

    sizes      0.3 s  of    8 s               RED
      RED: sizes - size: name a base to measure the branch: --base origin/main, or --changed origin/main

— a refusal asking for a base that had just been passed as `--changed origin/land/final5`. The
same run was also red in `shape` twice (`page-currency` on `docs/art-direction.md`, `ledger` on
`test_concepts.py::test_the_committed_ledger_is_not_stale`); those are **pre-existing at
`b88af8a04`**, appear identically before and after my change, and are not touched here.

One premise of the brief was out of date within the hour: `origin/land/final5` moved from
`b88af8a04` (what I branched from) to `314f05206`/`8c4d8e04f` while I worked. Every `BASE=` below
is `b88af8a04`, the sha my lane started from, per HEAD.md — `origin/land/final5` would now diff
sibling lanes' work (land-q54, view-claims) into my size answer.

## 2. The recon that paid, and the recon that did not

- `scripts/verify_commit.py:295` `_check_sizes` runs `check_sizes.py --changed ctx.base` and
  already branches on `"vacuous" in ran.output` — that decided the owner in one read: a consumer
  of the same form expects vacuous green, not a refusal.
- `scripts/static_delta_page.py:21` says the same in prose ("a base checkout asked `--changed
  <its own ref>` answers `vacuous: nothing changed` and exits 0").
- `scripts/check_sizes.py` docstring item 6 + `scripts/tests/test_check_sizes.py` refusal test:
  the refusal's stated reason is that `--changed` *alone* never sees committed growth. That reason
  is true of the working-tree form (`--changed`, default `HEAD`) and false of `--changed <ref>`.
- `scripts/quick.py` `stage_sizes` and its detail filter: showed the vacuous line is not captured
  into the row (`"changed file(s)"` / `branch:` only), so a fixed `sizes` row would have been a
  green with nothing under it.
- `scripts/explain_gates.py:304` (`check-sizes-changed` causes) named the refusal — reworded in
  place to say the working-tree form, keeping the file at its 935-line budget.
- Paid little: grepping `docs/` for the refusal text (only `check_sizes.py` had it); reading
  `quick_page.py`'s render ladder (no change needed there).

## 3. Decisions, and what decided them

- **Callee owns it, not the caller.** `quick.py` passing `--changed <base>` is the documented lane
  form; making `quick.py` additionally pass `--base <base>` would have hidden the defect for one
  caller and left `check_sizes --changed <ref>` (and `make check-sizes-changed BASE=<ref>`) refusing
  on a clean tree with the wrong message. Cost to reverse: one condition in one file.
- **Narrow the refusal to the working-tree form** (`args.changed == "HEAD"`), not delete it: bare
  `--changed` and `--changed HEAD` still exit 2 with the same two lines. The existing refusal test
  is untouched in substance (moved to the new file, plus an explicit `--changed HEAD` assertion).
- **Print the vacuous line in quick's `sizes` row** (`"vacuous" in line` joins the detail filter):
  a green row with no detail read the same as a measured zero.
- **Split the empty-change-set tests into `scripts/tests/test_check_sizes_clean_tree.py`** because
  `scripts/tests/test_check_sizes.py` sat on its recorded 482-line budget; moved the two neighbours
  (refusal, out-of-scope vacuous) with it and re-recorded the shrink 482 → 438 with `--write`.
  Nothing referenced those node ids (checked by grep).
- **`make walls-refresh`** rather than leaving STALE: `check_sizes.py`, `quick.py`,
  `explain_gates.py` and `test_check_sizes.py` are inputs to parameter-proofs, scenarios and parity.

## 4. Dead ends, with their price

- A new test file with a raw `subprocess.run` git helper → `raw-runner` red in `make quick`'s shape
  stage (`harness/tests/test_primitive_duplication.py::test_no_file_under_scripts_gained_a_raw_runner`).
  Cost: one `make quick` (29 s) plus a rewrite to `harness.core.proc.run`. Signal: the gate named
  the file and the fix verbatim.
- Writing the new `check_sizes.py` docstring/comment at full length put the file 5 lines over its
  439 budget (`check_sizes --changed` named it at 444/439). The house rule is no raised ceilings,
  so the prose was tightened to net zero — twice, because the first trim was still 441.
- `make verify-changed BASE=…` reported `test_verdict_base.py::test_make_verdict_passes_a_base_only_when_the_caller_named_one`
  failing: the nested `make` inherits `BASE=…` from the outer command line, so it looks like a
  caller-named base. Passes with `env -u BASE`. Pre-existing behaviour of the test, not a defect
  introduced here.

## 5. What I could not find

Whether the brief's `--base <the sha your lane started from>` ought to be available as a symbol
(`make lanes`/`verdict_base` print `BASE=origin/main`); a lane whose `origin/land/final5` moved has
to remember the sha it branched from. A tool that printed `make quick BASE=<the sha you started
from>` would have saved the grep.

## 6. Where I waited

- `make lane-start`: 16 s waiting on the capacity semaphore (two `parameter_proofs` runs held 4/4).
- `make verify-changed BASE=b88af8a04`: 217 s of tests (36 files selected by the import closure).
- `make walls-refresh`: 63.4 s measured (parameter-proofs 50.5 s, scenarios 4.5 s, parity 8.4 s).

## 7. What I would delete, and what I would keep

- **Delete:** the `--changed` default `const="HEAD"` string comparison as a proxy for "the caller
  named a base" — the honest fix is one sentence in the docstring, which I added; a `const=None`
  sentinel would make the distinction visible in `parse_args` instead of at 260 lines deep.
- **Keep:** the refusal itself. It is cheap, it names the remedy, and it is the only thing
  standing between a clean working tree and a green that never saw a branch's commits.

## 8. What I would tell the next lane, in three lines

1. Run `make quick BASE=<sha your branch started from>` **before** your first commit — on a clean
   tree at a fresh base it is the one command that proves this lane's fix.
2. When a refusal quotes the flag you just passed, the refusal's condition is the bug; read the
   docstring sentence its test cites before moving the caller.
3. `check_sizes --changed <ref>` now answers `green (vacuous: nothing changed…)` on an empty diff;
   that is a zero, not proof of a clean branch.

## 9. Honest numbers

- Saved a lane's first `make quick` from a spurious red: **evidenced** (`sizes` was 1 of 3 reds on
  a clean tree at `b88af8a04`; now 0 of them).
- Time to reproduce + diagnose: ~10 min **unevidenced** (no clock on the first command; file
  mtimes bracket it 13:22 → 13:31).
- Cost of the walls re-read: 63.4 s **evidenced** (`make walls-refresh` output).

## 10. Tools I did not use, and why

- `make find` — not_used (the brief named both files and line numbers).
- `make explain` — not_used, read `scripts/explain_gates.py` directly instead (and amended one
  cause line there).
- `make cost` — not_used (every command was a single-file pytest or quick; peaks seen 141–161 MB
  against a 2 048 MB cap).
- `make verdict` — not_run (the merge gate; this lane hands off a branch, no merge).
- `make reds` — not_used (the two shape reds were shown pre-existing by the before/after logs).
- `make lanes CLAIM=` — not_run (no shared checkout was edited; everything in `/tmp/wt-qcs`).
