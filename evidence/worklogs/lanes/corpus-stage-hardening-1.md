# corpus-stage-hardening-1 — work log

Lane `corpus-stage-hardening-1` · branch `lane/corpus-stage-hardening-1` · base `2b8bd7be0` · tip `b04fcd9eb` · worktree `/private/tmp/wt-corpusstage2`

Reframe + Ambition. The corpus stage was fail-open at three seams the review named: a skip guard that only refused missing env vars, an AST oracle that ignored import forms and silently swallowed unreadable files, and a receipt reader that called an existing directory "missing". The outcome is a corpus gate whose green receipt means every listed test really ran: refuse any non-xfail skip, scan every import form and fail closed on read/parse errors, and accept an absent receipt only when the path is genuinely absent. Depth: fix at the three owners (skip_guard, land_suite_config, land_rows) rather than in callers, with red-first tests for each edge. Range: test-tier audit and fail-closed oracle design. Skipped: full 111-file stage wall run, which stays a bounded followup (>881 s on two shared workers, no new receipt here).

## What landed

- `scripts/skip_guard.py`: extracted `_junit_skip_rows`, `junit_skip_counts`, kept `junit_refusal` env-only for land-suite, and added `corpus_stage_refusal` refusing every non-xfail skip with file and reason (xfail stays allowed; no unstated allowlist).
- `scripts/land_corpus.py`: `_measure` refuses NOT MEASURED on any non-xfail skip; green receipt records non-xfail `skipped` (required 0) and `xfail`; gap detail names unreadable/unparseable files.
- `scripts/land_suite_config.py`: `CorpusScanError`; `_corpus_lines` handles `ast.Import` for `CORPUS_MODULES` and package-import forms (`from pkg import module`), raises on read/parse errors; `corpus_reference_sites` fails closed; `corpus_coverage_gaps` returns scan failures as gaps, which revealed and added 2 real corpus-referencing files (`test_curated_fixture_night.py`, `test_curated_measured_overlay.py`), now 111 files.
- `scripts/land_rows.py`: `corpus_receipt_refusal` uses `lstat` to distinguish genuinely absent receipt from existing directory/special/dangling symlink/unreadable path, refuses invalid paths even with absent corpus, and requires integer `skipped == 0` on a green receipt.
- Tests: new red-first cases in `test_corpus_stage_coverage.py`, `test_land_corpus.py`, `test_skip_guard.py`; accepted receipt fixtures in `test_land_suite_scope.py` now carry `skipped: 0`.
- Docs/help: `docs/harness/LANDING.md`, `docs/harness/HOWTO-tooling.md`, `scripts/explain_non_gates_lane.py`, `scripts/land_corpus.py` docstring updated to the new guarantees. Schema keeps all existing corpus receipt fields and adds `xfail`; `skipped` is now the non-xfail count.

## Root cause

Three fail-open defaults: `junit_refusal` modeled only env skips; `_corpus_lines` returned `()` on any error and ignored `ast.Import`/package imports; `corpus_receipt_refusal` used `Path.is_file()` as the missing check. Each fixed at its owner with a failing test first.

## TDD red → green

- RED: `PYTHONDONTWRITEBYTECODE=1 /private/tmp/wt-land79/.venv/bin/python -B -m pytest scripts/tests/test_corpus_stage_coverage.py scripts/tests/test_skip_guard.py scripts/tests/test_land_corpus.py -q -p no:randomly --timeout=0` → exit 1, 16 failed, 36 passed (missing `corpus_stage_refusal`, `CorpusScanError`, stage accepted non-env skip, receipt accepted skipped=1, absent-corpus directory accepted, aliases missed). Tightened package-import and directory assertions then re-ran that subset → exit 1, 6 failed.
- GREEN: same three files → exit 0, 52 passed (5.35 s).
- Focused: coverage/land_corpus/scope/land_check*/skip_guard/obligations/suite_green/stdout/selection/floor/explain_targets → exit 0, 158 passed (33.84 s, 00:10:01Z).

## Perf

No production hot path changed; the oracle runs once per stage and adds an AST walk plus 2 files to the stage selection (109 → 111). Full stage wall not rerun here (bounded/not authorized; prior lower bound 881 s on two shared workers, flagged >600 s).

## Coordination / overlap

Sent `agents.steer` to `corpus-acceptance-fix-1` (419bc35fa58944c6aa422fda2756cd2c) at start naming my files and receipt schema, offering to adapt; no reply observed before finish. Their worktree edits are `backend/app/curated/flow/paging.py`, `paging_seam.py`, `test_curated_desk_paper_truth.py`, `test_curated_paging_reserve.py` and a fixture JSON — no file overlap with this lane. Receipt schema remains compatible: existing fields preserved, `skipped` required 0 and `xfail` added.

## Cleanup

Removed no corpus receipt (none written); worktree `.venv` is ignored; no push or merge to main; only local commit and derived files from lane-finish.

## Limits / friction

- Full 111-file `make land-corpus` still not completed; no `evidence/corpus_quality.json` written or committed. The live `test_curated_desk_paper_truth.py` red is still owned by `corpus-acceptance-fix-1`.
- No full suite, browser or seam check beyond focused scripts tests and lane-finish static.
- Friction: the widened stage exceeds the 600 s wall flag on two shared workers, so a real green receipt needs a solo/4-worker or heavy/light split run (obstacle → cost → smallest fix: split corpus stage into light/heavy receipts or run `make land-corpus` solo at 4 workers; measured 881 s lower bound).

## 10. Tools I did not use, and why

- `make verdict` — not_used: lane is not integrated and has no suite receipt at tip; lander owns integration.
- `make cost` — not_used: read the owning scripts/tests directly; no DX change.
- `make explain` — not_used: updated `explain_non_gates_lane.py` and its target tests directly.
- `make find` — not_used: repository facts came from direct reads and grep.
- `make lanes` — not_used: worktree-local files only, no shared checkout edits.
- `make verify-fast` — not_used: brief scopes focused tests and static, not the full fast suite.
- `make verify-full` — not_used: brief forbids heavy/full suite beyond the bounded stage check.
- `make land-corpus` — not_used: full >881 s stage not authorized here; stage behavior covered by focused fake-run tests.

## LOG

```jsonl
{"t": "2026-12-20T19:08:24-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~2026-12-20T23:58Z", "stamp": "derived", "cmd": "pytest scripts/tests/test_corpus_stage_coverage.py scripts/tests/test_skip_guard.py scripts/tests/test_land_corpus.py -q -p no:randomly --timeout=0", "exit": 1, "why": "red: 16 failed, 36 passed; tightened subset 6 failed"}
{"t": "~2026-12-21T00:04Z", "stamp": "derived", "cmd": "pytest scripts/tests/test_corpus_stage_coverage.py scripts/tests/test_skip_guard.py scripts/tests/test_land_corpus.py -q -p no:randomly --timeout=0", "exit": 0, "why": "green: 52 passed after skip/scan/receipt fixes"}
{"t": "2026-12-21T00:09:26Z", "stamp": "observed", "cmd": "pytest focused landing/corpus/skip/scope/obligations/explain suite", "exit": 0, "why": "158 passed in 33.84 s"}
{"t": "~2026-12-21T00:08Z", "stamp": "derived", "cmd": "make verify-static-changed BASE=2b8bd7be0", "exit": 1, "why": "only context-map STALE; ruff/pyrefly/sizes/comments/doc checks green"}
```
