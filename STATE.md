# STATE — lane agent-docs-1 (additive context/docs instruments)

Base = `origin/land/final5` @ `34d5c55b4557df52eb4b817b006cf636f2eb0067`; worktree `/tmp/wt-ad1`;
branch `lane/agent-docs-1`; worklog `evidence/worklogs/lanes/agent-docs-1.md`.

## What exists on this branch

- `scripts/check_read_cut.py` + `scripts/tests/test_check_read_cut.py` (+
  `evidence/read-cut-baseline.json`): the read cut widened from `docs/harness/` to every tracked
  `docs/**/*.md`, every `AGENTS.md`, and root `README.md`/`CONTRIBUTING.md`/`SECURITY.md`, as a
  ratchet (new offender red, grown baseline row red, fixed row stale until `--write-baseline`
  shrinks it; the writer refuses to add or grow).
- `scripts/context_map.py` + `scripts/tests/test_context_map.py` (+ `evidence/context-map.json`):
  path/directory → layer → nearest `CONTEXT.md` → owner doc (`governs:`/`verified:`) → declared
  owning tests (`harness.toml [[visibility.data_edges]]`) → seam command (`[seam_checks]`) → doc
  trigger → inbound links; plus the link-graph stats (orphans, ADR index links, click reachability).
- `scripts/docs_dupes.py` + `scripts/tests/test_docs_dupes.py` (+
  `evidence/docs-dupes-baseline.json`): rule-owner table first (8 `AGENTS.md` rules, deny-list
  phrases with line + example), 5-gram shingles second; report-only default, `--check` reds on a
  new restatement against a baseline that may only shrink.
- `scripts/context_budget.py` + `scripts/tests/test_context_budget.py` (+
  `evidence/context-budget.json`): layer budgets as data, the always-read stack, three task
  read-sets, and the A5 scoreboard (tracked doc bytes, verified/unverified, duplicate-rule avg,
  orphans, read-cut offenders, the two named doc gates); `--check` is 0 / 1 over budget / 2 not
  measured.
- 64 owning tests, red-first (`3131d07a5` red, `e06d4837e` green); 12/12 hand mutations bitten.

## Re-measured at base (the scout's 2ef5242db tree was stale)

- Tracked markdown **504 files / 4,837,214 B** (scout 385 / 3,668,326); `AGENTS.md` **8,046 B**
  (7,383), `docs/README.md` **10,041 B** (8,955), no `CONTEXT.md` on this tip; always-read stack
  **21,320 B** = 2.6× the 8,192 B line (scout 19,571 B); minimal task sets **72,151 / 52,355 /
  54,785 B** (T1/T2/T3; scout 68,922 / 50,606 / 49,614); read cut **101 offenders of 114 over 8 KB**
  in scope 345 pages (scout 124/132 of 385); orphans **361 / 504** (2,871,006 B), `docs/adr/README.md`
  **0** links, **167** ADR orphans of 232 ADR records; verified **14 / unverified 490** (scout 12/373);
  rule restatements **avg 9.9** in the 152-doc scope (scout 10.9; the worklog-count variant is 14.8);
  5-gram overlap **2.2 %** (match).
- The two red gates the scout named are **green** at this base: `scripts/harness_docs.py` exit 0
  (26 old paths, 14 under 8 KB, 12 over with TL;DR); `scripts/concepts.py --check` exit 0.

## Next command

Commit the final worklog + this STATE (done), then write the four evidence files with the four
scripts (`check_read_cut --write-baseline`, `docs_dupes --write-baseline`, `context_map --write`,
`context_budget --write`), commit them, run `uv run python scripts/rederive.py` on the clean tree
(re-derive census/EXPECTED/reachable/report/stamps; §6 re-quote if the census moved), then
`make tip-audit ARGS=--require-tip` (suite receipt stays the lander's), `make log-lint`, and the
owning checks at the final sha. No Makefile wiring in this lane (hot file): handoff in the worklog.
