# perf-loop-b-bench-pass3 — work log

**Wall clock:** 2026-12-16T23:20:00-05:00 → 2026-12-16T23:45:00-05:00 (derived from the first probe and the final commit; see §9)   **Commands:** 15   **Guarded seconds:** unknown
**Tip at start:** 4be808750   **Tip at end:** see the tip-audit receipt and `git log -1` (derived files last)   **Files touched:** 4

## LOG

```jsonl
{"t": "2026-12-16T23:19:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git merge-base --is-ancestor 4be808750 origin/land/final5", "exit": 1, "why": "base is lane/perf-loop-b-bench-pass2, not in final5"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/perf-loop-b-bench-pass3 /tmp/wt-plb3 lane/perf-loop-b-bench-pass2", "exit": 0, "why": "worktree"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_doc_citations.py", "exit": 1, "why": "red first: STATE.md:17 census.py::CLASSES — ambiguous file"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_check_doc_citations.py -q", "exit": 1, "why": "red first: 2 failed, 12 passed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_doc_citations.py", "exit": 1, "why": "my rewrite kept the old spelling in prose: STATE.md:11 census.py::CLASSES — ambiguous file"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_doc_citations.py", "exit": 0, "why": "green: every pointer names code that is there"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_check_doc_citations.py -q", "exit": 0, "why": "14 passed"}
```

## 1. Where I started, and why there

`/tmp/wt-plb3` on `lane/perf-loop-b-bench-pass3` off `lane/perf-loop-b-bench-pass2` = `4be808750`
(`git merge-base --is-ancestor 4be808750 origin/land/final5` exit 1: the branch is not in
`origin/land/final5` @ `8ed86c438`, so the brief's base stands as written). Read
`docs/harness/HEAD.md`, the brief, `harness-local/agent-workflow/reviews/perf-loop-b-bench-pass2.json`,
then `STATE.md`, `scripts/check_doc_citations.py`, `scripts/tests/test_projection_census.py` and the
pass2 worklog. The red was reproduced before any edit: `check_doc_citations.py` exit 1 with one
finding, `test_check_doc_citations.py` 2 failed / 12 passed — the same two tests the reviewer named.

## 2. The recon that paid, and the recon that did not

Paid:
- `scripts/check_doc_citations.py::_walk` yields a citation only when it carries a symbol
  (`path.py::symbol`) or a line, or is a whole path inside a record tree; `_documents` reads
  `docs/`, `scripts/` and the root `*.md` pages, and skips any directory named `tests`. So:
  the worklog under `evidence/worklogs/` is not scanned, `STATE.md` is, and the assertion message
  in `scripts/tests/test_projection_census.py` is a stale pointer but not a finding.
- `_python_index` walks `root.rglob("*.py")` with a small `IGNORED` set that does **not** include
  `harness-local`, so the same citation reports `ambiguous file` in a shared checkout (four
  gitignored scratch copies of a census module) and `no such symbol` in a bare tree — the
  reviewer's two messages are one finding under two indexes.
- `consumers()` in `evidence/projection/census.py` is a `git grep -l` over the tracked tree and
  buckets `docs/` by `.md` — so editing `STATE.md` and a worklog **can** move the census counts,
  which is why the derived files are re-derived and committed last.

Did not pay: reading the full sweep for a second population — there is none; the root population
floor is 0, so the one live citation left in `STATE.md` cannot trip a floor.

## 3. Decisions, and what decided them

- **The citation in `STATE.md`.** The brief said one word (`census_classes.py::CLASSES`), but the
  sentence read "pointed at `census.py::CLASSES`, now `census_classes.py::CLASSES`" — the
  one-word swap would have erased what the pass2 fix was and left "pointed at X, now X". The
  rewrite says the table moved from the pre-split census module to `census_classes.py::CLASSES`:
  same fact, one live citation, green in both indexes. Reversal: one sentence.
- **Pass2 worklog numbers.** `85 + 82 + 64 + 43 = 274` at `docs/projection-layer-design.md:300`
  (grep line 300), not 275; the header's tip is `4be808750`, the lane's last commit, not
  `cb75214c8` (which is cited elsewhere in the log as the checks' tip and stays).
- **Assertion message** in `scripts/tests/test_projection_census.py` now names
  `census_classes.py::CLASSES`; no behaviour change, the `tests` directory is excluded from the
  sweep.

## 4. Dead ends, with their price

- **Rewriting `STATE.md` in my own words kept the old spelling in the prose.** One extra
  `check_doc_citations.py` run (2 s) and a read of the finding: `STATE.md:11 census.py::CLASSES`.
  Lesson: any `*.py::SYMBOL` written about a fix is itself a citation; write the history without
  the broken form.
- **Assuming `tests/` and `evidence/` were scanned** and grepping the whole tree for the old
  spelling: 8 hits across the pass2 worklog and `STATE.md`, only one of them a finding. Cost one
  `git grep`; signal `_documents` in the sweep.

## 5. What I could not find

Nothing blocking. The reviewer's followup 2 (the sabotage wall's declared inputs omit `STATE.md`
and the worklogs, so this class of red does not stale the wall) is confirmed by the census
`wall_inputs` list and left to its owner; nothing on this tree enforces that a root page citation
is an input of any wall.

## 6. Where I waited

- `make sabotage` (explicitly, because the wall declares no `STATE.md` input): ~90 s, single run.
- `rederive.py`: census + EXPECTED + reachable on a dirty tree, seconds; walls only when the
  stamps say so.
- `check_doc_citations.py` 2 s, `test_check_doc_citations.py` 3.9 s, `check_sizes`/`static_delta`
  under 4 s each.

## 7. What I would delete, and what I would keep

Keep: the doc-citation sweep's symbol rule — it is what turned "a split moved a table" into a
gate that reds in the lane that writes the stale pointer, not a month later. The one deletion
this lane believed in: the stale citation itself, out of `STATE.md`. Would delete next (owner =
view / census): the second home of the explain `--map` byte count in the view's budget literal
(pass2 followup 1) and, for this class, the missing root-page inputs on the sabotage wall (pass2
followup 2).

## 8. What I would tell the next lane, in three lines

- Any `file.py::SYMBOL` you write in a root page (`STATE.md`) or under `docs/`/`scripts/` is a
  citation the sweep checks; write history of a moved symbol without the broken spelling.
- `make sabotage` is the only gate that runs the citation sweep against its guard, and the wall
  does not declare `STATE.md`, so run it explicitly after touching a root page.
- Edit the worklog and `STATE.md` **before** the final `rederive.py`: the census counts the
  tracked tree with `git grep`, so a late prose edit can move the counts it pins.

## 9. Honest numbers

- Wall clock derived: first red probe ~23:19, commits and checks through ~23:45; not an observed
  start (no `make lane-start` stamp taken at the top).
- Red → green: `check_doc_citations.py` exit 1 (1 finding) → exit 0; `test_check_doc_citations.py`
  2 failed / 12 passed → 14 passed.

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief named the file, the line and the symbol.
- `make explain` — `not_used`: the gates involved were run directly and printed their own reason.
- `make cost` — `not_used`: every command is seconds to ~90 s, known from the pass2 log.
- `make verdict` — `not_used`: not a merge; the one tip-audit red is the lander's suite receipt.
- `make lanes` — `not_used`: single worktree.
