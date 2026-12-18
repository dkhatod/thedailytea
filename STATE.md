# STATE — lane/floor-docs-gates-1

## Done
- Restored MILESTONES C docs gates at the floor 8b4a44baa by trimming only (no baseline raised):
  - `docs/extension-seams.md` 8116 -> 7851 B (Summarizer and `capabilities` restatements inside the
    page linked to their §2 owners) — T2 **45226 -> 44961** (floor 45026).
  - `docs/testing-and-deployment.md` 18496 -> 17943 B and `harness/README.md` 19772 -> 19202 B —
    T3 **48466 -> 47343** (floor 47397); the page also stopped saying `Run \`make verify-full\` on the
    final revision before integration`, which turns the pre-existing red
    `harness/tests/test_nightly_jobs.py::test_the_docs_place_the_full_verification_in_nightly` green.
  - `docs/lanes.md` 28920 -> 27328 B ("What it costs" history archived in this lane's worklog;
    the duplicated §2b link dropped) — read-cut baseline row lowered 27547 -> 27328.
  - Three `docs_dupes` restatements cleared: `docs/ARCHITECTURE.md` (x2, net -2 B after a second
    trim: 12635 B, baseline 12637 -> 12635), `docs/decisions.md`, `docs/harness/STANDARD-CHANGELOG.md`.
- Baselines written down by the tools' own `--write-baseline` only: context-budget T2 44961,
  T3 47343 (also picked up pre-existing slack T1 74547 -> 73822, L3 21 -> 16); read-cut
  lanes.md 27328, ARCHITECTURE.md 12635; docs-dupes dropped 2 stale rows.

## Next command (for the lander)
Run the land suite for the receipt, then land; no push from this lane.

## Last thing that worked
`context_budget --check`, `check_read_cut --check`, `docs_dupes --check`, `context_map --check`,
citations/headings/freshness/vocab/harness_docs all exit 0 at this tree; `make log-lint` 0 red.

## Open question
`harness/tests/test_product_facts.py::test_the_product_fact_count_only_falls` is red at the floor
(`harness/bin/tdt_test_visibility` 96 pinned / 100 measured) — pre-existing, not this lane's.
