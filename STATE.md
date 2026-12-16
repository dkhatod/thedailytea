# STATE — lane/projection-doc-derived-pass2

**Base:** `9b6d5adb5` (`origin/land/final5`). **Branch:** `lane/projection-doc-derived-pass2`, worktree
`/tmp/wt-pdd2` (off `lane/projection-doc-derived` `302b263b5`). Unpushed, unmerged.

**What this lane did (review `reviews/projection-doc-derived.json`, blocker 1 + followups 0/1/5):**

- **Blocker closed:** `evidence/projection/census.py::RECORDED_BASELINES["tip-audit checks"]`
  66 → 70 and `evidence/projection/census.json` re-derived (one line; `tip-audit` page stays 413 B).
  The live count is 47 sabotage-catalogue anchors + 23 others (18 census, 2 agree, 1 shared, 1 pin,
  1 suite). On a clean landing tree with a current suite receipt the walls page prints 70/70 and
  `test_view.py::test_walls_clean_page_equals_the_recorded_baseline` passes (was red with 66/66).
- **§2 wording:** the `tip-audit` row now says one check per sabotage-catalogue anchor plus the
  census-witness, proof-coverage, agree, shared, pin and suite checks (count in
  `byte_baselines["tip-audit checks"]`), not "one check per proof".
- **Worklog corrections** in `evidence/worklogs/lanes/projection-doc-derived.md`: the 66 → 70 move
  is this lane's four catalogue rows (base `9b6d5adb5` itself reads 66/66; the suite check compares
  the tree digest, not the receipt's `sha` field); `HAND_COPIES` has 18 shapes; the base's §3/§6 had
  18 hand-copy shapes.
- **Doc heading red closed:** one `[[allow]]` row in `scripts/doc_heading_allows.toml` for the
  `STATE.md` base heading `STATE — lane/landing-floor (pass 2)` (the lane working statefile is
  rewritten per `docs/harness/HEAD.md`; there is no exclude hook in `check_doc_headings.py`).
- **Skip per brief:** declared-edge validation, undeclared data DOC_ONLY, shape-based guard
  (recorded in the review only).

**Next command:** none in scope; checks ran at `dd0e9f368`: `pytest` owning tests 108 passed /
1 skipped (clean-landing simulation: baseline test passes, page 70/70, 413 B), `check_sizes
--changed` 0 over budget, `verify-static-delta` PASS, `verify-static-changed` green, `rederive`
0 walls stale, `tip-audit --require-tip` 69/70 (sole red: suite receipt stale).

**Open question:** `make verify-changed BASE=9b6d5adb5` cannot scope this tree: the census.py edit is
a changed python file no static importer reaches (the guard runs it as a subprocess), so
`impact.select` falls back to the whole suite (`--plan` exit 1); stopped at 300 s per HEAD's ban on
starting the wide gate in a lane. Its static stage (`verify-static-changed`) and the owning tests
were run directly. `make land-suite` (559 s) stays the lander's; `tip-audit` at a lane tip stays
69/70 with only the `suite` check red because the tree digest moved.

**Last thing that worked:** clean-landing simulation at `dd0e9f368` with a current suite receipt →
`view.py walls` prints 70/70, 0 red, 413 B, and `test_walls_clean_page_equals_the_recorded_baseline`
passes (before: failed asserting 66/66).
