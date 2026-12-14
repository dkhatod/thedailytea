# The harness, on one page

One row per fact. Every value below was read from a file a tool owns, or from that tool's own output in this run — none is typed into this page. A row that could not be measured says so and names why. Reproduce any row with the command in its source column.

| fact | measured | source | rules live in |
|---|---|---|---|
| defect replay | 14 caught of 19 replayable (74 %) · 5 missed · 5 could not replay, of 24 attempts · 78 defects mined from 172 commits | `scripts/defect_corpus.json (taken 2026-12-13)` | `scripts/defect_replay.py` |
| mutation floor | backend/app/core/matte.py — 9 of 10 judged mutants killed (90 %) · 1 survived · taken 2026-12-14T14:35:13+00:00 | `harness/report/sources/kill-map/matte.json (`--keep-kills`)` | `scripts/README-mutation-check.md` |
| static delta | 0 introduced (ruff 0 · format 0 · pyrefly 0 · sizes 0) · 33 fixed by this tree (measured in a dirty tree at 8ca79a1c6 — not that commit's facts) | `uv run python scripts/static_delta.py --base origin/main` | `make explain ARGS=verify-static-delta` |
| sizes | 1792 files · 1661 with a recorded budget · 0 over budget · 30 over the hard ceiling (named debt, not growth) (measured in a dirty tree at 8ca79a1c6 — not that commit's facts) | `uv run python scripts/check_sizes.py --quiet` | `make explain ARGS=check-sizes` |
| examples | 177 examples · 52 ran · 125 skipped · 3 disagreed (2 make-masked) · 52.6 s | `harness/report/sources/examples.json — `uv run python scripts/check_examples.py --json` at ee2ba85d4 (2026-12-14)` | `scripts/check_examples.py` |
| gates with a decision | 30 of 32 gates name the decision they change · 59 make targets, 0 unclassified (measured in a dirty tree at 8ca79a1c6 — not that commit's facts) | `uv run python scripts/explain.py` | `make explain ARGS=<gate>` |
| unscored channels | **Takeaway:** MTTC UNKNOWN — insufficient history: 99 runs, 1 resolved episode. A median needs 5 resolved episodes over 10 runs; this lake has 4 reds, 3 never attributed. (measured in a dirty tree at 8ca79a1c6 — not that commit's facts) | `uv run python harness/bin/observe mttc` | `harness-local/agent-workflow/STUDIES.md` |
| unscored channels | Following the protocol exactly therefore produced 20 identical `UNKNOWN`s for one structural reason, and the study is UNSCORABLE, not safe. | `harness/report/sources/s2-specificity.txt — `harness-local/agent-workflow/evidence/studies/s2-specificity/RESULT.md` at 4900a321c (2026-12-14)` | `harness-local/agent-workflow/STUDIES.md` |
| unscored channels | 4 rows known, 1 reproducible, 2 UNSCORABLE Partial | `harness/report/sources/s4-discovery.txt — `harness-local/agent-workflow/STUDIES.md` at 4900a321c (2026-12-14)` | `harness-local/agent-workflow/STUDIES.md` |

Reproduce: `make report` (fast facts live) · `make report ARGS=--capture` (re-take the slow artefacts) · `make report ARGS=--check` (fail if this page has drifted). Every fact on this page was measured. What all of this cost the harness — runs, seconds, peaks, kills, adoption — is `make scorecard`.
