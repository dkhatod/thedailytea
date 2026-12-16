# STATE — lane/org-map

**Base:** `origin/land/final5` `4faad4ca5`. **HEAD:** see `git log -1`. **Unpushed.** **Not merged.**

Next command: run `make log-lint` and the five doc checks after committing, then report.

Open question: none. `make check BASE=` / `make land-check BASE= [FULL=1]` are named in MAP.md as
planned and not built at `4faad4ca5` (the `landing-floor` lane holds `land-check`); repoint when it lands.

Last thing that worked: all five doc checks exit 0 on the working tree (`harness_docs`,
`check_doc_headings`, `check_doc_citations`, `vocab`, `check_doc_freshness`).
