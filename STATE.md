# Lane verify-full-nightly-pass2 — state

**Closes the 1 blocker in `harness-local/agent-workflow/reviews/verify-full-nightly.json`:** the
`verify.yml`-header assertion in `test_the_docs_place_the_full_verification_in_nightly` was vacuous —
`split("jobs:", 1)[0]` cut `verify.yml` at its own `# Seven jobs:` comment (line 3, 70 chars / 3 lines)
instead of the top-level `jobs:` key (line 72), so restoring the old "on the machine making the change"
sentence left the suite green. Branch `lane/verify-full-nightly-pass2` off
`lane/verify-full-nightly` = `932756f54` (not in `origin/land/final5` `8abaa7ce6`, so no rebase onto it;
`223c44f80` = the `ci-calls-floor-pass2` merge is an ancestor of my base). Worktree `/tmp/wt-vfn2`.
Worklog `evidence/worklogs/lanes/verify-full-nightly-pass2.md`.

**What changed — one file, `harness/tests/test_nightly_jobs.py`:**

- `_workflow_header(text)`: cuts on the first line that *is* `jobs:` at column 0
  (`^jobs:[ \t]*(?:#.*)?$`, `re.M`), `assert`s the key exists so a keyless workflow fails loudly instead of
  handing assertions a stub. All three header reads in the file use it (slow-tests' `contents: read`,
  `nightly_head`, `verify_head`); `split("jobs:", 1)[0]` is gone as code — the tree's only remaining
  mention is the helper's docstring, and `grep -rn 'split("jobs:' --include=*.py` finds nothing else.
  `VERIFY` path constant beside `NIGHTLY`.
- Positive control in the doc test: `"name: nightly" in nightly_head` / `"name: verify" in verify_head`
  — the `name:` lines sit past the whole comment block, so a stub cut cannot pass again. **This is the
  assertion that reds at `932756f54`** and is the guard against the next regression.
- Whole unit test `test_the_workflow_header_cuts_at_the_top_level_jobs_key_not_a_comment`: a header
  comment containing `jobs:` does not truncate, a job body is not read as header, an indented-only
  `  jobs:` raises.

**Red-first, measured.** `466114d9d` (the positive control alone, on the old extraction) → RED, printing
the 70-char stub. Mutation matrix in `/tmp/mut_p2.py` (7 cases, 0.02 s each, worktree never dirtied):
M0 baseline GREEN · M1 old e2e sentence from `c7178e1f5` restored → **RED** (the blocker's own mutation,
which was GREEN before this commit) · M2 the reviewer's one-line flip → RED · M3a a header comment that
now says `jobs:` → GREEN · M3b that comment + the old sentence → RED · M4 `AGENTS.md` weekly-soak
sentence restored → RED · M5 `docs/testing-and-deployment.md` old sentence restored → RED · and
`/tmp/mut_base.py`: **base test file + old verify.yml sentence = GREEN 4 passed** (the vacuity itself),
nightly.yml header claim restored → RED.

**Checks at the final commit `53ab3fcb6`** (the code landed at `eca113f28`, the census re-derive at
`53ab3fcb6`, the worklog at the sha this file names): owning tests `pytest
harness/tests/test_nightly_jobs.py harness/tests/test_verification_workflow.py
scripts/tests/test_projection_census.py scripts/tests/test_check_sizes_write_tree.py -q` → **50 passed**
(5 in the nightly file); `make verify-changed BASE=932756f54` → green, 1 of 821 test file(s), 5 passed,
static 7.7 s + tests 1.1 s = 10.7 s; `check_sizes --changed 932756f54` → 1 file, 0 over budget, 0 over
ceiling; `static_delta --base 932756f54` → PASS 0/0/0 (ruff, format, pyrefly, sizes);
`scripts/rederive.py` → every pin matches at this tree (census 95 in universe, EXPECTED 170, reachable
300/9/1/2, report page `--check` green, 0 of 4 walls to re-read); `tip_audit --require-tip` → **65/66**,
the single red is `evidence/suite_green.json` stale (the lander's — never run `make land-suite` from a
lane), 0 of 4 walls stale; `verdict --base 932756f54` → UNKNOWN on "verify-fast: no run in the lake" only
(a lane may not start verify-fast); the six `verify-docs` pieces run directly → `harness.py scrub` 4
pre-existing home-path findings in other lanes' files, the rest green (citations, 231 ADRs, 26 deleted
paths, 730 claims 0 red, seam gate "no seam touches detected").

**The derived pin this lane moved:** the census counts tracked `evidence/` files as `tip-audit`
`records`, so this lane's own worklog (which names `scripts/tip_audit.py`) moved tip-audit 68 → 69 /
records 26 → 27; `docs/projection-layer-design.md` §6's row and its `84 + 82 + 68 + 43 = 277` sum were
updated to match, derived by `scripts/rederive.py`.

**Next command:** none in this lane — the lander merges the stack (base `lane/verify-full-nightly`
`932756f54`, which already carries `223c44f80` = the `ci-calls-floor-pass2` merge) and refreshes the
suite receipt with `make land-suite` at the merged tip, then re-derives (`scripts/rederive.py`) on that
tree — the census and the §6 row are whole-tree numbers and will move again at the merge.

**The last thing that worked:** `pytest harness/tests/test_nightly_jobs.py -q` → 5 passed; the mutation
matrix printing `OK` on all nine rows; and `scripts/rederive.py` printing "every pin matches this tree".

**Out of scope (recorded, not this pass-2):** the review's five followups — `scripts/edition_reel/tests`
in no workflow, the ADR-0034 survivor, the stale "19 findings" neighbour, the trial-merge conflict
recipe, the `backend-slow` handoff.
