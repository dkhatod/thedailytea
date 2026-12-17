# Lane perf-loop-b-bench-pass2 — state

Branch `lane/perf-loop-b-bench-pass2` off `lane/perf-loop-b-bench` = `b0ad601a9`
(not in `origin/land/final5` 8abaa7ce6). Worktree `/tmp/wt-plb2`. Base for checks:
`b0ad601a9`. Worklog: `evidence/worklogs/lanes/perf-loop-b-bench-pass2.md`.

**Done — both blockers green at the final tree.**
- Blocker 1 (`missing-provenance`): `Provenance("bench", "harness/perf/bench.json", 0, "manual"),
  # [[registered]], no code reader` in `scripts/explain_provenance.py` (row at 700/700 lines,
  budget 700; `make explain ARGS=bench` works; 51 explain tests pass).
- Blocker 2 (`census-stale-after-merge`): final `rederive.py` at the committed worklog:
  `evidence/projection/census.json` updated to explain 84→85 (records 12→13, docs 11→11),
  tip-audit 62→64 (records 23→25), explain map 18 334→18 341, wall inputs parameter-proofs
  69→70 / scenarios 128→129. `docs/projection-layer-design.md`, `scripts/view.py`
  (`full_budget_bytes` 18327→18341) updated to match.
- Pre-existing `doc-citation-symbol` BASELINE RED fixed: `docs/projection-layer-design.md:48` and
  `scripts/rederive.py:91` pointed at `census.py::CLASSES`, now `census_classes.py::CLASSES`.
  `walls-refresh` at `5e036317f`: sabotage 43/43 BITE green, parameter-proofs 17/17, scenarios
  49, parity 76; `scripts/tip_stamps.json` committed at `80086e89e`.

**Checks at `cb75214c8`.** `make verify-changed BASE=b0ad601a9` green (16 files, 220 passed,
1 skipped, 126.3 s, receipt-d52b55c993bff6af); `check_sizes --changed b0ad601a9` 0 over budget (700/700 and 214/214);
`static_delta --base b0ad601a9` PASS; both blocker tests pass; `test_projection_census.py` 10
passed; `make tip-audit ARGS=--require-tip` 65/66, 0 walls STALE, only the lander's `suite`
red (`evidence/suite_green.json` at e058b0691206) — never run `land-suite`.

**Next.** Nothing open on this lane; no merge/push. Next provenance row needs the
`explain_provenance.py` split (700/700) and `scripts/view.py`'s map budget is a second home of
census's `explain map` byte count (now equal at 18341) — a followup for the owner.
