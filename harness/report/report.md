# The harness, on one page

One row per fact. Every value below was read from a file a tool owns, or from that tool's own output in this run — none is typed into this page. A row that could not be measured says so and names why. Reproduce any row with the command in its source column.

| fact | measured | source | rules live in |
|---|---|---|---|
| defect replay | 14 caught of 19 replayable (74 %) · 5 missed · 5 could not replay, of 24 attempts · 78 defects mined from 172 commits | `scripts/defect_corpus.json (taken 2026-12-13)` | `scripts/defect_replay.py` |
| mutation floor | backend/app/api/v1/onboarding.py — 0 of 8 judged mutants killed (0 %) · 8 survived · taken 2026-12-16T23:01:13+00:00 | `harness/report/sources/kill-map/backend/app/api/v1/onboarding.json (`--keep-kills`)` | `scripts/README-mutation-check.md` |
| mutation floor | backend/app/config.py — 10 of 12 judged mutants killed (83 %) · 2 survived · taken 2026-12-16T22:56:41+00:00 | `harness/report/sources/kill-map/backend/app/config.json (`--keep-kills`)` | `scripts/README-mutation-check.md` |
| mutation floor | backend/app/core/auth/service.py — 0 of 12 judged mutants killed (0 %) · 12 survived · taken 2026-12-16T22:59:35+00:00 | `harness/report/sources/kill-map/backend/app/core/auth/service.json (`--keep-kills`)` | `scripts/README-mutation-check.md` |
| mutation floor | backend/app/core/picture_quality.py — 4 of 8 judged mutants killed (50 %) · 4 survived · taken 2026-12-16T04:23:36+00:00 | `harness/report/sources/kill-map/backend/app/core/picture_quality.json (`--keep-kills`)` | `scripts/README-mutation-check.md` |
| mutation floor | backend/app/main.py — 8 of 11 judged mutants killed (73 %) · 3 survived · taken 2026-12-16T22:48:56+00:00 | `harness/report/sources/kill-map/backend/app/main.json (`--keep-kills`)` | `scripts/README-mutation-check.md` |
| mutation floor | backend/app/services/compose.py — 1 of 12 judged mutants killed (8 %) · 11 survived · taken 2026-12-16T22:50:54+00:00 | `harness/report/sources/kill-map/backend/app/services/compose.json (`--keep-kills`)` | `scripts/README-mutation-check.md` |
| mutation floor | backend/app/services/layouts.py — 3 of 6 judged mutants killed (50 %) · 3 survived · taken 2026-12-16T04:27:23+00:00 | `harness/report/sources/kill-map/backend/app/services/layouts.json (`--keep-kills`)` | `scripts/README-mutation-check.md` |
| mutation floor | backend/app/services/picture_scope.py — 8 of 10 judged mutants killed (80 %) · 2 survived · taken 2026-12-16T04:04:28+00:00 | `harness/report/sources/kill-map/backend/app/services/picture_scope.json (`--keep-kills`)` | `scripts/README-mutation-check.md` |
| mutation floor | backend/app/services/source_tag_report.py — 0 of 10 judged mutants killed (0 %) · 10 survived · taken 2026-12-16T04:06:20+00:00 | `harness/report/sources/kill-map/backend/app/services/source_tag_report.json (`--keep-kills`)` | `scripts/README-mutation-check.md` |
| mutation floor | backend/app/worker.py — 3 of 12 judged mutants killed (25 %) · 9 survived · taken 2026-12-16T22:58:15+00:00 | `harness/report/sources/kill-map/backend/app/worker.json (`--keep-kills`)` | `scripts/README-mutation-check.md` |
| mutation floor | backend/app/core/matte.py — 10 of 11 judged mutants killed (91 %) · 1 survived · taken 2026-12-18T10:22:17+00:00 | `harness/report/sources/kill-map/matte.json (`--keep-kills`)` | `scripts/README-mutation-check.md` |
| static delta | 218 introduced (ruff 12 · format 4 · pyrefly 202 · sizes 0) · 0 fixed by this tree (measured at a789f8e07 on a clean tree) | `uv run python scripts/static_delta.py --base origin/main` | `make explain ARGS=verify-static-delta` |
| sizes | 0 over budget · 30 over the hard ceiling (named debt, not growth) (measured at a789f8e07 on a clean tree) | `uv run python scripts/check_sizes.py --quiet` | `make explain ARGS=check-sizes` |
| sizes | 2208 files · 1556 with a recorded budget (measured at a789f8e07 on a clean tree) | `uv run python scripts/check_sizes.py --quiet` | `make explain ARGS=check-sizes` |
| examples | 178 examples · 52 ran · 126 skipped · 3 disagreed (2 make-masked) · 59.7 s | `harness/report/sources/examples.json — `uv run python scripts/check_examples.py --json` at 0023fa76e (2026-12-14)` | `scripts/check_examples.py` |
| gates with a decision | 48 of 50 gates name the decision they change (measured at a789f8e07 on a clean tree) | `uv run python scripts/explain.py --map` | `make explain ARGS=<gate>` |
| gates with a decision | 116 make targets, 0 unclassified (measured at a789f8e07 on a clean tree) | `uv run python scripts/explain.py --map` | `make explain ARGS=<gate>` |
| unscored channels | # Time to cause (MTTC): a test file's first red, and the run that attributed it (measured at a789f8e07 on a clean tree) | `uv run python harness/bin/observe mttc` | `docs/harness/STUDIES.md` |
| unscored channels | Following the protocol exactly therefore produced 20 identical `UNKNOWN`s for one structural reason, and the study is UNSCORABLE, not safe. | `harness/report/sources/s2-specificity.txt — `harness-local/agent-workflow/evidence/studies/s2-specificity/RESULT.md` at 0023fa76e (2026-12-14)` | `docs/harness/STUDIES.md` |
| unscored channels | 4 rows known, 1 reproducible, 2 UNSCORABLE Partial | `harness/report/sources/s4-discovery.txt — `docs/harness/STUDIES.md` at 0023fa76e (2026-12-14)` | `docs/harness/STUDIES.md` |

Reproduce: `make report` (fast facts live) · `make report ARGS=--capture` (re-take the slow artefacts) · `make report ARGS=--check` (fail if this page has drifted). Every fact on this page was measured. What all of this cost the harness — runs, seconds, peaks, kills, adoption — is `make scorecard`. Reds: `make reds` — fixed, or accepted with an expiry.
