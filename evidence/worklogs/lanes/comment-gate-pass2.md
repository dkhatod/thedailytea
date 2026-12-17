# comment-gate-pass2 — work log

**Wall clock:** 2026-12-17T02:05:15-05:00 → 2026-12-17T02:17:00-05:00 (~12 min after the stamp; ~30 min with the unstamped recon)   **Commands:** 22   **Guarded seconds:** unknown
**Tip at start:** 124f73cb0   **Tip at end:** 489f83458 (the last code commit; the docs-only worklog and STATE commit sits on top)   **Files touched:** 11

## LOG

```jsonl
{"t": "2026-12-17T02:05:15-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/comment-gate-pass2 /tmp/wt-cg2 lane/comment-gate", "exit": 0, "why": "base 124f73cb0 is not an ancestor of origin/land/final5 (git merge-base --is-ancestor printed NO), so the brief's second branch did not apply"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --report", "exit": 0, "why": "baseline equal to the pins: backend 10201 · scripts 3988 · harness 2389 · evidence 15 · frontend 6234 · other 471 = 23298"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_check_comments.py -q", "exit": 1, "why": "RED FIRST at the pristine script: 8 failed, 17 passed (0.74 s) — the 2 new refusal tests and the 2 rewritten ones, the multi-line template, ruff noqa, line-leading regex, svelte style"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_check_comments.py -q", "exit": 0, "why": "25 passed (0.98 s) after the fixes"}
{"t": null, "stamp": "none", "cmd": "uv run python /tmp/cg2-ev/probe.py (base copy and this tree, 7 probes each)", "exit": 0, "why": "the review's probes on scratch trees — base: 1, 2 (argparse), 1, 1, 1 and 0 (false green after a template literal); this tree: 2, 2, 2, 2, 2 and 1 naming frontend/src/a.ts:5"}
{"t": null, "stamp": "none", "cmd": "uv run python /tmp/cg2-ev/mutate.py", "exit": 0, "why": "5 mutations, 5 red: no-newline-count, refusal-exit-1 (4 tests), drop-ruff-pragma, regex-newline-unreachable, style-as-js; restored 25 passed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --write", "exit": 0, "why": "pins lowered by 4: backend 10201 -> 10200 · harness 2389 -> 2388 · evidence 15 -> 14 · other 471 -> 470"}
{"t": null, "stamp": "none", "cmd": "make verify-static", "exit": 0, "why": "8.6 s: card current, 16 wiring tests, vocab 0 red, reachable as pinned, ruff/format/pyrefly 0 errors, sizes 0 over budget, comments equal pins"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=124f73cb0", "exit": 0, "why": "8.6 s: green for 2 file(s), 0 unmarked comments added since 124f73cb0"}
{"t": null, "stamp": "none", "cmd": "make check-sizes-delta BASE=124f73cb0", "exit": 0, "why": "scripts/check_comments.py 623/700 (grown 42) · scripts/tests/test_check_comments.py 372/700 (grown 89)"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=124f73cb0", "exit": 0, "why": "5.4 s: ruff/format/pyrefly/sizes 0 introduced, 0 pre-existing, 0 fixed"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 124f73cb0", "exit": 0, "why": "no seam touches detected (a gated doc change is named for review; copy edits, no design change)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census updated (96 in universe); EXPECTED 172 unchanged; reachable unchanged; report and stamps skipped on the dirty tree the census write just made"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q", "exit": 1, "why": "2 failed: §3 line count 581 vs census 623, §6 consumer rows — the docs/projection-layer-design.md rows re-quoted at the final commit"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "70/71, 0 of 4 walls STALE; the one red is the suite receipt the brief names as the lander's (land-suite never run here)"}
```

## 1. Where I started, and why there

The brief's base is `lane/comment-gate` @ `124f73cb0`, and its escape hatch ("if the lane branch
is already in `origin/land/final5`, base on `origin/land/final5`") did not apply:
`git merge-base --is-ancestor 124f73cb0 origin/land/final5` printed NO. The worktree is
`git coworktree add -b lane/comment-gate-pass2 /tmp/wt-cg2 lane/comment-gate`.

`harness-local/agent-workflow/reviews/comment-gate.json` (2 blockers + 6 followups) was read whole
before any edit. Both blocker premises held on this tree: `raise SystemExit(str)` exits **1**
(colliding with gate-red), and `scan_js` jumped the newlines inside `_skip_string` without
incrementing `line`.

## 2. The recon that paid, and the recon that did not

- `git merge-base --is-ancestor` on `origin/land/final5`: 1 s, settled the base — paid.
- `uv run python scripts/check_comments.py --report` at base: 2 s, proved the six pins already
  equalled the tree (any count move would be my own doing) — paid.
- `grep -rn '^\s*#\s*ruff:\s*noqa' --include=*.py .`: 1 s, found **four** real sites, not the
  review's three — the review missed `harness/tests/selftestfix.py:1`, which is why harness moves
  2389 -> 2388 as well as backend/evidence/other — paid.
- Reading `scripts/rederive.py`'s docstring for the pinned artefacts and its dirty-tree rule
  instead of guessing the re-derive order — paid (it skips report and stamps on a dirty tree, and
  the census write itself is what makes the tree dirty).
- Reading `harness/selftest.toml` / `Makefile` for a `check_comments` seam row: 0 hits — the gate
  has no seam row, so the seam gate has nothing to say about this diff.

## 3. Decisions, and what decided them

- **Refusals raise `SystemExit(2)` through one helper `refuse(message)` that returns the
  exception** (`raise refuse(msg) from exc` inside `except`), not `return 2` from `main`: the two
  existing refusal tests already asserted `pytest.raises(SystemExit)` and bugbear's `B904` wants
  the `from` chain the old `raise ... from exc` carried. Reversal: one constant, `REFUSAL_EXIT`.
- **The message goes to stderr, not into `SystemExit(str)`**: `SystemExit(2)` cannot carry a
  string, and an exit code with a silent reason is worse than the drift it fixes. Every refusal
  test reads `capsys.err`; `test_write_refuses_a_raise_with_a_named_reason` keeps its name and its
  two assertions, plus `code == 2`.
- **Newline counting lives in `scan_js`, not in `_skip_string`/`_skip_regex`**: both helpers are
  recursive (`_skip_template_expr` calls `_skip_string`), so `text.count("\n", index, end)` at the
  one call site cannot double-count. Two call sites, four lines.
- **`_regex_context` gets a `saw_newline` flag instead of a new signature**: the old
  `if text[probe] == "\n"` sat *after* the loop that skips whitespace, so it was unreachable. The
  flag is the loop's own memory, and a `//` or `/*` on the next line never reaches this branch
  (both are matched earlier in `scan_js`).
- **`.svelte <style>` gets `scan_css`, a `/* */`-only scanner, rather than a mask**: masking would
  hide real CSS comments; `scan_css` reuses `_body`/`classify`, so `/* why: ... · owner */` still
  passes and plain CSS prose still counts.
- **`^#\s*ruff:\s*noqa\b` added to `PY_PRAGMAS` and the docstring allow-list**: the review's
  reversal is the honest fork (counting it as prose); four real sites say the tool writes it, and
  a sweep deleting them turns ruff T201/E501 red.
- **Pins lowered 4 with `--write`, never raised**: backend 10201 -> 10200, harness 2389 -> 2388,
  evidence 15 -> 14, other 471 -> 470. Scripts and frontend unchanged: my scanner changes moved
  no frontend count, so no real comment was hidden or invented there (6234 before and after).
- **Docstring baseline replaced with the measured rows** (23 294 = 17 060 across the five
  non-frontend rows + 6 234 frontend) and labelled by row, not "in Python": the old sentence
  called area rows Python while backend/scripts/harness/other each carry a few `.ts`/`.js` files
  (measured split: 16 616 `.py` · 6 678 `.ts/.js/.mjs/.svelte`).
- **The previous lane's worklog header corrected in place**: `7c807bb30` -> `124f73cb0`,
  `Files touched: 21` -> `30` (`git diff --name-only 8ed86c438 124f73cb0 | wc -l`),
  `census_classes.py` 165 -> 163 lines (`wc -l`), because the review named all three.

## 4. Dead ends, with their price

- I first gave `scan_css` a `first_line` parameter nobody would use (the existing `start_line`
  shift in `scan_svelte` already owns it) — 2 min, deleted before it was committed.
- I looked for the exit contract on `make explain ARGS=check-comments` before editing: the page
  names the gates and their costs, not the exit codes, so the exit sentence lives in the module
  docstring and `docs/development-setup.md` only — 1 min, no edit made there.
- My first `make lane-start` ran *after* two commits, so the header's `Tip at start` was my own
  `a52fb796a`; corrected to `124f73cb0` by hand. Cost: one header edit I would not have needed.
- Renaming the opening row's `why` to explain that the stamp came late reddened `make log-lint`
  (`the block must open with … "why": "lane start"`), and it ran late enough that the first run
  did not see it: a row's `why` is a literal there. The note lives here instead.

## 5. What I could not find

No seam row, no `check_comments` row in `scripts/size_budgets.json` (it is 623 lines, under the
700-line default), and **no test that pins the docstring's baseline numbers** — which is why that
sentence drifted twice (17 064 -> 16 640 -> 23 294) and a reviewer found it, not a gate. A tool
that printed the docstring's quoted counts beside `--report`'s would turn that drift into a red;
nothing does. Same for the worklog header's file count and tip sha: `make log-lint` checks the
`## LOG` block, not the header's numbers.

One structural finding the re-derive exposed: `evidence/projection/census.py`'s `consumers()`
buckets any `*.md` outside `evidence/` as a **doc**, so the previous lane's `STATE.md` (which named
tip-audit) counted as one of tip-audit's 4 docs; replacing it with mine (which does not) moved the
census row to `75 | 26 | 3 | 12 | 34` and reddened `test_the_doc_quotes_the_consumer_counts_the_census_holds`
until §6 of `docs/projection-layer-design.md` was re-quoted. A lane's own state file should not be
a consumer of a gate.

## 6. Where I waited

- `make lane-start`: `capacity: waiting … 6 s / 900 s` (two `observe run` holders, weight 2 each).
- Nothing else waited; `make verify-static` was 8.6 s, not the 1 364 s `verify-fast` would cost
  (and `verify-fast`/`verify-full` were not started, per HEAD.md's rule for lanes).

## 7. What I would delete, and what I would keep

Delete: the pre-fix `if text[probe] == "\n": return True` in `_regex_context` — an unreachable
branch that read like a guarantee and was quoted in the docstring as one ("at most one miscounted
line"), while the probe it answered was a swallowed next-line comment.
Keep: `--write`'s refusal message naming the exact rows (`backend 1 -> 2`) — the review quoted it
verbatim, and it is the only reason a refusal reads as a decision and not a crash.

## 8. What I would tell the next lane, in three lines

1. `git merge-base --is-ancestor <base> origin/land/final5` first; the brief's fallback branch may
   not apply, and the base is then the lane branch itself.
2. Write the refusal tests before touching `raise SystemExit(...)`: `SystemExit(str)` puts the
   message where the code should be, so `refusal.value.code == 2` fails on a string until the
   helper lands.
3. `# ruff: noqa` sites are four, not three — `grep -rn '^\s*#\s*ruff:\s*noqa' --include=*.py .`
   before trusting a count in a review.

## 9. Honest numbers

- `evidenced`: 25 owning tests 0.98 s (0.67 s warm) · `--report` 2 s · `--write` moved 4 rows ·
  5 of 5 mutations red · base counts 23298 -> 23294.
- `evidenced`: the probe matrix — base 1, 2, 1, 1, 1, false-green 0; here 2, 2, 2, 2, 2, red 1.
- `evidenced`: `make verify-static` 8.6 s · `verify-static-changed` 8.6 s · `verify-static-delta`
  5.4 s · `rederive` 4.5 s · `scripts/check_comments.py` 581 -> 623 lines of a 700 budget.
- `unevidenced`: ~10 min for the red-test pass, ~6 min for the five mutations (neither timed).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make cost` — `not_used`: no command here was near the machine's size (pytest on one file, 1 s;
  `--report`, 2 s).
- `make find` — `not_used`: the review named the file and the two functions (`scan_js`,
  `_regex_context`).
- `make explain` — `not_used`: no unexplained red on this lane's tree; read once for its text.
- `make verdict` — `not_used`: nothing red on my tree to attribute.
- `make reds` — `not_used`: same question as verdict, nothing red.
- `make lanes` — `not_used`: single-file lane, no claim collision named.
- `make verify-fast` / `make verify-full` — `not_run`: HEAD.md forbids them in a lane; the scoped
  forms (`verify-static-changed`, `verify-static-delta`, `check-sizes-delta`) answered instead.
- `make land-suite` — `not_run`: the lander's by the brief, and the one red in
  `make tip-audit ARGS=--require-tip` is that suite receipt.
