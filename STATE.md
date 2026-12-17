# Lane perf-loop-b-bench-pass3 — state

Branch `lane/perf-loop-b-bench-pass3` off `lane/perf-loop-b-bench-pass2` = `4be808750`
(not in `origin/land/final5` 8ed86c438; `git merge-base --is-ancestor 4be808750
origin/land/final5` exit 1). Worktree `/tmp/wt-plb3`. Base for checks: `4be808750`.
Worklog: `evidence/worklogs/lanes/perf-loop-b-bench-pass3.md`.

**Done — the pass2 review's one BLOCKER is closed at the final tree.**
- The citation: `STATE.md` named the census table's `CLASSES` constant with the pre-split module's
  file name, which the doc-citation sweep read as a citation whose file no longer holds that symbol
  (base `4be808750`: "no such symbol" in a bare tree, "ambiguous file" in a checkout with the
  gitignored `harness-local` scratch copies). The page now names the table where it lives,
  `census_classes.py::CLASSES`, and the history of the fix carries no stale citation.
- The pass2 worklog: the sum line reads `85 + 82 + 64 + 43 = 274` at that tip (it said 271→275) and
  the header's tip is `4be808750` (it said `cb75214c8`). Docs-only, two lines.
- `scripts/tests/test_projection_census.py`'s assertion message names `census_classes.py::CLASSES`
  and fits 100 columns at 700/700 lines (the `tests` directory is outside the sweep, so this was a
  stale pointer, not a finding).
- **This lane's own worklog moved the census**: it names `tip-audit`, so consumers read 65 = 25
  code / 3 docs / 11 tests / 26 records and the doc's §6 row and sum follow (`85 + 82 + 65 + 43 =
  275`). `rederive.py` at the committed tree: census unchanged, report page green, 0 of 4 walls to
  re-read (the wall declares no `STATE.md`, no worklog and no `docs/projection-layer-design.md`).

**Checks at the final tree.** `check_doc_citations.py` exit 0; `test_check_doc_citations.py` 14
passed; `test_projection_census.py` 10 passed; `make sabotage` 43/43 guards bit (43 BITE), tree
clean, exit 0; `check_sizes --changed 4be808750` 0 over budget; `static_delta --base 4be808750`
PASS; `make tip-audit ARGS=--require-tip` 65/66 with 0 of 4 walls STALE, the sole red the lander's
`suite` receipt (never run `land-suite` in a lane).

**Next.** Nothing open on this lane; no merge/push. Followups 1–3 of the pass2 review are recorded,
not fixed here: the second home of the `explain --map` byte count in the view's budget literal, the
sabotage wall's declared inputs missing root pages and worklogs, and `verify-changed` not reaching
the doc-citation test from a `.md` change.

**Open question for the owner.** Sabotage's declared input set still omits `STATE.md` and the
worklogs, so this exact red can come back with `tip-audit` reading 0 walls stale — followup 2 is the
fix; until then a lane touching a root page runs `make sabotage` itself.
