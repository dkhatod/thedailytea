# comment-gate-pass2 — work log

**Wall clock:** 2026-12-17T02:05:15-05:00 → (open)   **Commands:** 14   **Guarded seconds:** unknown
**Tip at start:** 124f73cb0   **Tip at end:** (open)   **Files touched:** 6

## LOG

```jsonl
{"t": "2026-12-17T02:05:15-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/comment-gate-pass2 /tmp/wt-cg2 lane/comment-gate", "exit": 0, "why": "base 124f73cb0 is not an ancestor of origin/land/final5 (git merge-base --is-ancestor printed NO), so the brief's second branch did not apply"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --report", "exit": 0, "why": "baseline equal to the pins: backend 10201 · scripts 3988 · harness 2389 · evidence 15 · frontend 6234 · other 471 = 23298"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_check_comments.py -q", "exit": 1, "why": "RED FIRST at the pristine script: 8 failed, 17 passed (0.74 s) — the four refusal tests, the multi-line template, ruff noqa, line-leading regex, svelte style"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_check_comments.py -q", "exit": 0, "why": "25 passed (0.98 s) after the five fixes"}
{"t": null, "stamp": "none", "cmd": "uv run python /tmp/cg2-ev/probe.py", "exit": 0, "why": "the review's own probes on scratch trees: base exits 1,2,1,1,1 and 0 (false green); this tree exits 2,2,2,2,2 and 1 naming frontend/src/a.ts:5"}
{"t": null, "stamp": "none", "cmd": "uv run python /tmp/cg2-ev/mutate.py", "exit": 0, "why": "5 mutations, 5 red: no-newline-count, refusal-exit-1 (4 tests), drop-ruff-pragma, regex-newline-unreachable, style-as-js; restored 25 passed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --write", "exit": 0, "why": "pins lowered by 4: backend 10201 -> 10200 · harness 2389 -> 2388 · evidence 15 -> 14 · other 471 -> 470"}
```

## 1. Where I started, and why there

The brief's base is `lane/comment-gate` @ `124f73cb0` and its escape hatch ("if the lane branch is
already in `origin/land/final5`, base on `origin/land/final5`") did not apply: `git merge-base
--is-ancestor 124f73cb0 origin/land/final5` printed NO, so the worktree is
`git coworktree add -b lane/comment-gate-pass2 /tmp/wt-cg2 lane/comment-gate`.

The review (`harness-local/agent-workflow/reviews/comment-gate.json`, 2 blockers + 6 followups) was
read whole before any edit. Both blockers are in `scripts/check_comments.py`, and both premises
held on this tree: `raise SystemExit(str)` exits **1** (colliding with gate-red), and `scan_js`
jumped the newlines inside `_skip_string` without incrementing `line`.

## 2. The recon that paid, and the recon that did not

- `git ls-tree` + `git ls-ancestor` on `origin/land/final5`: 3 s, settled the base question — paid.
- `uv run python scripts/check_comments.py --report` at base: 2 s, proved the six pins already
  equal the tree (so any count move would be my own doing) — paid.
- `grep -rn '^\s*#\s*ruff:\s*noqa'`: 1 s, found **four** real sites, not the review's three — the
  review missed `harness/tests/selftestfix.py:1`, which is why harness moves 2389 -> 2388 too.
- Reading `harness/selftest.toml` and `Makefile` for a `check_comments` seam row: 0 lines (zero
  bytes back) — the gate has no seam row, so the seam gate has nothing to say about this diff.
- Reading `scripts/rederive.py`'s docstring instead of guessing the re-derive order — paid; it
  names the pinned artefacts and refuses on a dirty tree for two of them.

## 3. Decisions, and what decided them

- **Refusals raise `SystemExit(2)` through one helper `refuse(message)` returning the exception**
  (`raise refuse(msg) from exc` inside `except`), not a `return 2` from `main`: the two existing
  refusal tests already asserted `pytest.raises(SystemExit)`, and bugbear's `B904` wants the
  `from` chain the old `raise ... from exc` carried. Reversal: one constant, `REFUSAL_EXIT`.
- **The message now goes to stderr, not into `SystemExit(str)`**: `SystemExit(2)` cannot carry a
  string, and an exit code with a silent reason is worse than the drift it fixes. Every refusal
  test reads `capsys.err`; `test_write_refuses_a_raise_with_a_named_reason` keeps its name and
  its two assertions, plus `code == 2`.
- **Newline counting lives in `scan_js`, not in `_skip_string`/`_skip_regex`**: both helpers are
  recursive (`_skip_template_expr` calls `_skip_string`), so `text.count("\n", index, end)` at the
  one call site cannot double-count. The two call sites are the whole fix (4 lines).
- **`_regex_context` gets a `saw_newline` flag instead of a new signature**: the old
  `if text[probe] == "\n"` sat *after* the loop that skips whitespace, so it was unreachable. The
  flag is the loop's own memory, and a `//` or `/*` on the next line never reaches this branch
  (both are matched earlier in `scan_js`).
- **`.svelte <style>` gets `scan_css`, a `/* */`-only scanner, rather than a mask**: masking would
  have hidden real CSS comments; `scan_css` reuses `_body`/`classify`, so `/* why: ... · owner */`
  still passes and plain CSS prose still counts.
- **`^#\s*ruff:\s*noqa\b` added to `PY_PRAGMAS` and the docstring allow-list**: the review's
  reversal is the honest fork (counting it as prose); four real sites say the tool writes it, and
  a sweep deleting them turns ruff T201/E501 red.
- **Pins lowered 4 with `--write`, never raised**: backend 10201 -> 10200, harness 2389 -> 2388,
  evidence 15 -> 14, other 471 -> 470 (frontend and scripts unchanged — my scanner changes moved
  no frontend count, so no real comment was hidden or invented there).
- **Docstring baseline replaced with the measured rows** (23 294 = 17 060 over the five
  non-frontend rows + 6 234 frontend) and labelled by row, not "in Python": the old sentence
  called area rows Python while backend/scripts/harness/other each carry a few `.ts`/`.js` files
  (measured: 16 616 `.py` + 6 678 `.ts/.js/.mjs/.svelte`).
- **The previous lane's worklog header corrected in place** (`7c807bb30` -> `124f73cb0`, 21 -> 30
  files from `git diff --name-only 8ed86c438 124f73cb0 | wc -l`, `census_classes.py` 165 -> 163
  lines from `wc -l`), because the review named the three numbers and nobody else owns the file.

## 4. Dead ends, with their price

- I first wrote `scan_css` as a one-call `scanner(block, rel)` with an offset added in `scan_svelte`
  and got a `first_line` parameter nobody used — 2 minutes, deleted before it was committed.
- I tried `make explain ARGS=check-comments` looking for exit codes to update: the page names the
  gates and their costs, not the exit contract (parser in `scripts/explain.py`), so the exit
  sentence lives in `docs/development-setup.md` and in the module docstring only — 1 minute, no
  edit made.

## 5. What I could not find

No seam row, no `check_comments` budget row in `scripts/size_budgets.json` (the file is 640 lines
under the 700-line default and stays under it), and no test that pins the *number* of comments in
the docstring — the stale baseline the review flagged was unpinned, which is why it drifted twice.
A tool that printed `scripts/check_comments.py`'s docstring numbers beside `--report`'s counts
would have made that drift a red instead of a review finding; nothing does.

## 6. Where I waited

- `make lane-start`: `capacity: waiting … 6 s / 900 s` (two `observe run` holders at weight 2) —
  the only wall-clock wait ≥ 30 s was `make verify-static`'s own runtime (recorded in the report).

## 7. What I would delete, and what I would keep

Delete: the four unused lines of the pre-fix `_regex_context` (`if text[probe] == "\n": return
True`) — an unreachable branch that read as a guarantee and was quoted in the docstring as one.
Keep: `--write`'s refusal message naming the exact rows (`backend 1 -> 2`) — the review's probe
quoted it verbatim, and it is the only reason a refusal reads as a decision and not a crash.

## 8. What I would tell the next lane, in three lines

1. `git merge-base --is-ancestor <base> origin/land/final5` first — the brief's fallback branch
   may not apply, and the base is then the lane branch itself.
2. Write the refusal tests before touching `raise SystemExit(...)`: `SystemExit(str)` hides the
   exit code in the *message*, so `assert refusal.value.code == 2` fails with `AttributeError` on
   a string code until the helper lands.
3. `# ruff: noqa` sites are four, not three — `grep -rn '^\s*#\s*ruff:\s*noqa' --include=*.py .`
   before trusting a count in a review.

## 9. Honest numbers

- `evidenced`: 25 owning tests, 0.98 s; report 2 s; `--write` moved 4 rows; 5/5 mutations red.
- `evidenced`: the probe matrix (base: 1, 2, 1, 1, 1, green-0; here: 2, 2, 2, 2, 2, red-1).
- `unevidenced`: ~10 min for the red-test pass (not timed), ~6 min for the five mutations.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make cost` — `not_used`: no command here was large enough to risk the machine (pytest on one
  file, 1 s; `--report` 2 s).
- `make find` — `not_used`: the review named the file (`scripts/check_comments.py`) and the two
  functions (`scan_js`, `_regex_context`).
- `make explain` — `not_used` (read once, no red gate to explain).
- `make verdict` — `not_used`: no red on this lane's tree; `make reds` answers the same question
  and was not run either.
- `make lanes` — `not_used`: single-file lane, no claim collision named.
