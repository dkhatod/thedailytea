# Lane perf-loop-b-bench-pass3 — state

Branch `lane/perf-loop-b-bench-pass3` off `lane/perf-loop-b-bench-pass2` = `4be808750`
(not in `origin/land/final5` 8ed86c438; `git merge-base --is-ancestor 4be808750
origin/land/final5` exit 1). Worktree `/tmp/wt-plb3`. Base for checks: `4be808750`.
Worklog: `evidence/worklogs/lanes/perf-loop-b-bench-pass3.md`.

**Done — the pass2 review's one BLOCKER is closed.**
- The citation: `STATE.md` named the pre-split census module's `CLASSES` constant with the
  old file name, which the doc-citation sweep read as a citation whose file no longer holds
  that symbol (base `4be808750`: "no such symbol" in a bare tree, "ambiguous file" in a
  checkout with `harness-local` scratch copies). The cell now names the
  table where it lives, `census_classes.py::CLASSES`, and the history of the fix keeps no
  stale citation.
- The pass2 worklog: the sum line is `85 + 82 + 64 + 43 = 274` (was written 271→275) and the
  header's tip is `4be808750` (was `cb75214c8`). Docs-only, two lines.
- `scripts/tests/test_projection_census.py`'s assertion message names
  `census_classes.py::CLASSES` (the `tests` directory is outside the sweep, so a stale
  pointer, not a finding).

**Checks at the final tree** (see the worklog for the numbers): `check_doc_citations.py`
exit 0, `test_check_doc_citations.py` 14 passed, `make sabotage` 43/43 BITE exit 0,
`rederive.py` at the committed tree, `check_sizes --changed 4be808750`, `static_delta
--base 4be808750`, `make tip-audit ARGS=--require-tip` (the one red is the lander's `suite`
receipt — never run `land-suite` in a lane).

**Next.** Nothing open on this lane; no merge/push. Followups 1–3 of the pass2 review are
recorded, not fixed here: the second home of the explain `--map` byte count in the view's
budget literal, the sabotage wall's declared inputs missing root pages and worklogs,
`verify-changed` not reaching the doc-citation test from a `.md` change.

**Open question for the owner.** Sabotage's declared input set still omits `STATE.md` and the
worklogs, so this exact red could come back on a green earth with `tip-audit` reading 0 walls
stale — followup 2 is the fix, owner = tip inputs / sabotage catalogue.
