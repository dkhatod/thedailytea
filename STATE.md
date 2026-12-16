# STATE — lane/org-map

**Base:** `origin/land/final5` `fbd312df5`. **HEAD:** see `git log -1`. **Unpushed.** **Not merged.**

Pass 2: probe contract fixed (a probe's `selftest.toml` row is `[[registered]]`, never a gate row),
named-nowhere re-measured 92 → 91 with the rule stated in MAP.md, MAP.md guarded by
`scripts/tests/test_harness_docs.py::test_map_page_exists_and_is_routed` (adding it to
`check_examples.LIVE_HARNESS` would not guard it — `extract()` skips a missing page silently).

Next command: run `make log-lint` and the five doc checks after committing, then report.

Open question: none. `make check BASE=` / `make land-check BASE= [FULL=1]` are named in MAP.md as
planned and not built at `fbd312df5` (the `landing-floor` lane holds `land-check`); repoint when it lands.

Last thing that worked: all five doc checks exit 0 on the working tree (`harness_docs`,
`check_doc_headings`, `check_doc_citations`, `vocab`, `check_doc_freshness`).
