# STATE — lane/projection-doc-derived

**Base:** `9b6d5adb5` (`origin/land/final5`). **Branch:** `lane/projection-doc-derived`, worktree `/tmp/wt-pdd`. Unpushed, unmerged.

**What this lane did (the class: `reviews/surface-ratchet.json` blocker, `reviews/p7-night-dispatch.json`
blocker 1 — a census re-derive left `docs/projection-layer-design.md` §3/§6 quoting old counts and
`verify-changed` never selected the guard).**

- **One owner for the doc numbers: `evidence/projection/census.json`.** The design page quotes none of
  them (`§1`–`§8` tables/inline counts replaced by pointers; five section titles lost their counts,
  recorded in `scripts/doc_heading_allows.toml`). `scripts/tests/test_projection_census.py` is now a
  census guard — committed census == script, census invariants (unclassified 0, `views_without_ir` 0,
  the falsifier `views/orphans < 0.5` pinned on the data, grouping/line-split/consumer/wall sums), and
  the old hand-copy shapes asserted absent. Nothing compares the page with a census figure.
- **Selection gap closed:** `harness/harness.toml` `[[visibility.data_edges]]` declares
  `evidence/projection/census.json` -> `scripts/tests/test_projection_census.py`; `scripts/impact.py`
  reads the rows as its `data` rung (`Selection.data`), and `verify_changed.route/unattributed/
  plan_lines` read `data`, so a census-only branch runs the guard instead of printing "no python
  changed". Pinned by `scripts/tests/test_impact_base.py`, four mutations in
  `scripts/sabotage_catalogue_gates.py`.
- Docs: `docs/projection-layer-design.md` header + §7; one paragraph in `docs/harness/HOWTO-tooling.md`.
- Census re-derived and walls re-read at the final commit (`scripts/tip_stamps.json`: sabotage 47/47
  bit green, parameter-proofs, scenarios, parity).

**Next command (the lander):** `make land-check BASE=<integration ref>` — `tip-audit --require-tip` is
69/70 with only the `suite` check red (`evidence/suite_green.json` names `5624084ece9d`, the floor
tip is `9b6d5adb5`; that is pre-existing at the base and signed by `make land-suite` at the landing tip).

**Open question:** writing `STATE.md` per `docs/harness/HEAD.md` reds `check_doc_headings.py --base
origin/land/final5` (the make gate compares against `origin/main`, so it is green there). Not fixed
here — out of scope, noted for the doc-headings owner.

**Last thing that worked:** `uv run python scripts/rederive.py` at the tip → "every pin matches this
tree", 0 walls to re-read; `uv run python scripts/verify_changed.py --base 9b6d5adb5` → green, 10 of
819 selected (imports + pytest + data).
