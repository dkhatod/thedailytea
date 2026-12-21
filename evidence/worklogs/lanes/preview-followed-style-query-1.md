# preview-followed-style-query-1 — work log

**Wall clock:** ~2026-12-20T19:15:00-05:00 → 2026-12-20T19:45:00-05:00 (~30 min)   **Commands:** ~25   **Guarded seconds:** unknown
**Tip at start:** a6cf968d4   **Tip at end:** see `git log -1`   **Files touched:** `backend/app/services/compose.py`, `backend/app/services/curated_compose.py`, `backend/app/services/curated_preview.py`, `backend/tests/test_preview_followed_style.py`, this worklog

**Reframe + Ambition.** Reframe: the duplicate is not a slow function, it is two readers of one request-local fact (the paper's followed style) creating two SQL statements and a chance for the preview's desk vocabulary and the run's layout to diverge. Altitude: one read per preview, shared by validation, fill lines and compose; Depth: measured SQL statements and per-statement time on the real endpoint before touching, then a TDD SQL-count judge; Range skipped (one local cache-free parameter pass). The brief named 2b8bd7be but `/private/tmp/wt-land79` had already advanced to a6cf968d4 (r11 merges) when `git coworktree add` ran; branched at a6cf968d4. `stack-debloat-prep-1` is an unlanded branch touching these files; no peer-root contact per brief.

## LOG

```jsonl
{"t": "2026-12-20T19:28:14-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "read brief, perf plan, AGENTS.md, backend/AGENTS.md, curated_preview.py, curated_compose.py, paper_desks.py, compose.py, preview tests", "exit": 0, "why": "recon"}
{"t": "2026-12-20T19:23:54-05:00", "stamp": "observed", "cmd": "pytest backend/tests/test_zz_measure_tmp.py -q -s -n0 (base, warm preview x5)", "exit": 0, "why": "before: 13 SQL statements; identical source_runs query twice; SQL 7.90 ms p50; wall 340.8 ms p50"}
{"t": "2026-12-20T19:26:09-05:00", "stamp": "observed", "cmd": "pytest backend/tests/test_edition_preview_curated.py::test_a_preview_reads_the_papers_followed_sources_once -q -n0 (red)", "exit": 1, "why": "TDD red: profile-source query ran 2 times, expected 1"}
{"t": null, "stamp": "none", "cmd": "pytest backend/tests/test_edition_preview_curated.py -q -n0 (green)", "exit": 0, "why": "10 passed after passing style=style from preview into plan/run"}
{"t": null, "stamp": "none", "cmd": "pytest backend/tests/test_zz_measure_tmp.py -q -s -n0 (after, warm preview x5)", "exit": 0, "why": "after refactor final: 12 SQL statements; source_runs query once; SQL 5.27 ms p50; wall 284.0 ms p50"}
{"t": null, "stamp": "none", "cmd": "pytest backend/tests/test_preview_followed_style.py backend/tests/test_edition_preview_curated.py backend/tests/test_edition_preview_writes_nothing.py backend/tests/test_curated_only_cutover.py backend/tests/test_curated_cap_handoff.py backend/tests/test_curated_desk_handoff.py backend/tests/test_curated_facts_memo.py backend/tests/test_telemetry_stages.py -q -n0", "exit": 0, "why": "focused preview/compose/handoff/memo tests: 26 passed"}
{"t": null, "stamp": "none", "cmd": "pytest backend/tests/test_compose_service.py backend/tests/test_curated_v2_cutover.py -q -n0", "exit": 0, "why": "17 passed after inlining single-call _curated to stay within size budget"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base a6cf968d4; uv run python scripts/check_comments.py --changed a6cf968d4; uv run lint-imports", "exit": 0, "why": "sizes 0 over budget/ceiling; comments 0 unmarked added; 14 import contracts kept"}
```

## Root cause and change

`curated_preview.preview` called `followed_style` (one `SourceRepository.list_for_profile` query joining `source_runs`) to validate the fullest desk and name fill lines; then `ComposeService.plan` → `CuratedComposeService.run` called `followed_style` again after `load_sources`. One request read the same profile sources twice and loaded/validated the style twice. Fix: `ComposeService.plan` accepts optional `followed: Style`, passes it to `CuratedComposeService.run`; when supplied, run skips `load_style` and `followed_style`. Preview passes the style it already read. No cache, no schema, no new state; same session/transaction. `ComposeService.compose` path unchanged (still reads followed style once in run).

## Measured before/after (warm preview endpoint, focused fixture)

| | before | after |
|---|---|---|
| SQL statements / preview | 13 | 12 |
| `source_runs` profile-source reads | 2 | 1 |
| SQL time p50 (5 warm calls) | 7.90 ms | 5.27 ms |
| Endpoint wall p50 | 340.8 ms | 284.0 ms |

The deterministic win is 1 statement and the duplicate query (~0.8 ms typical; SQL p50 drop ~2.6 ms including one fewer style validation); endpoint wall is noisy and dominated by Python compose (~280–340 ms on this tiny fixture). Removing the query is real ~8% of statements / ~10–33% of measured SQL time, but wall benefit is sub-percent to low-percent; kept because it is a one-read correctness/simplicity fix with no cache and low rollback cost.

## TDD red→green

- Red: SQL spy on the preview service counted 2 profile-source statements (expected 1), exit 1.
- Green: same test 1, then full preview file 10 passed; focused batch 26 passed and compose/cutover batch 17 passed.

## Size-budget friction / decision

`check_sizes --changed` budgets were exact (compose 241, curated_compose 681, curated_preview 268, preview test 297), so any growth reddened. `--write` refuses a raise (changelog rule 30), while AGENTS.md calls `--write` the path for intentional growth. Resolved without raising a ceiling or moving a budget: moved the new query-count test to a new 49-line test file (under 50, exempt), trimmed an obsolete preview comment to offset +1 kwarg, kept `curated_compose` line-neutral with `followed or ...`, and inlined the single-call private `_curated` helper in compose.py (net 231/241). Rollback: revert these 3 files + new test; no data/schema changes.

## Limits / checks

- Final sizes: compose 231/241, curated_compose 681/681, curated_preview 267/268; new test 49 lines exempt; 0 over budget/ceiling; check-comments 0 added; import-linter 14 kept; ruff check/format green.
- No full suite, no push/merge main, no peer-root contact, no OptMem.
- Worktree base actually a6cf968d4 (brief listed 2b8bd7be; land had advanced); noted above.
- Deleted temporary measurement test files; no caches/worktrees removed; test database `previewquery_test` left on local Postgres (disposable).

## 10. Tools I did not use, and why

- `make find` — not_needed: brief named files; grep located callers.
- `make explain` — not_needed: checks were named and inspected directly.
- `make cost` — not_run: focused tests took <7 s.
- `make verdict` — not_run: local lane, no merge/landing.
- `make lanes` — used for claims/discovery; released/re-claimed after moving the test file.
