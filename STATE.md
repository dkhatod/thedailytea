# STATE — lane/scorecard

**Next command:** `cd /tmp/wt-score && export TDT_VISIBILITY_HOME=/Users/dkat/Documents/cs/tea-pgstack/.cache/tdt-visibility/runs && make scorecard` — then read `harness/scorecard/scorecard.md`.

**Last thing that worked:** `pytest harness/tests/test_scorecard.py` → 30 passed; `make scorecard` writes both
renderings and exits 2 with the four NOT MEASURED sentences (lane attribution, landing latency, interviews, S3);
`make explain` says 59 make targets · 0 unclassified with `scorecard` in the declared non-gates.

**Open questions:**
1. The worktree has no `.cache/tdt-visibility/runs`, so the page must be rendered with `TDT_VISIBILITY_HOME` set to
   the source checkout's runs dir. Is that the right seam, or should `run_root()` follow the worktree's sibling?
2. `docs/development-setup.md` needs the `make scorecard` row, and `scripts/report.py`'s footer needs the one line
   `harness's own cost: make scorecard` — then regenerate `harness/report/report.{md,html}`.
3. `harness/scorecard/facts.py` is 730 lines, over the 700 ceiling: the docstring's table and the four arithmetic
   choices are the trim candidates, or split `capture`/`parse_studies` into `harness/scorecard/capture.py`.
