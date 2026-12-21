# coverage-adapter-fix-1 — work log

**Wall clock:** 2026-12-20T12:50:16-05:00 (pass2 worklog open; implementation committed earlier at 04d3ad70c) → (open)   **Commands:** see LOG   **Guarded seconds:** 7.05 s owning suite; 0.48 s focused; 14.72 s corpus-absent
**Tip at start:** 04d3ad70c   **Tip at end:** final commit follows   **Base:** c95b48ba55d717367765689c754b4b4d7d989662
**Worktree:** /private/tmp/wt-covfix-p0   **Branch:** lane/coverage-adapter-fix-1
**Files touched:** backend/tests/curated_coverage_adapter.py, backend/tests/test_curated_coverage_followups.py, evidence/worklogs/lanes/coverage-adapter-fix-1.md

## LOG

```jsonl
{"t": "2026-12-20T12:50:16-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "base c95b48ba5 + tip followups test file: uv run pytest -q -p no:randomly tests/test_curated_coverage_followups.py::test_adapter_accepts_a_hyphen_wrapped_title_label ::test_adapter_does_not_label_check_a_body_subhead_heading ::test_adapter_feature_open_title_and_empty_alt_picture_are_not_phantom", "exit": 1, "why": "red-first at base: 3 failed (label_mismatch body#1 x2; phantom_home news#1)"}
{"t": null, "stamp": "none", "cmd": "tip: uv run pytest -q -p no:randomly tests/test_curated_coverage_followups.py (same 3 nodeids)", "exit": 0, "why": "green at tip: 3 passed in 0.48 s"}
{"t": null, "stamp": "none", "cmd": "tip: uv run pytest -q -p no:randomly tests/test_curated_coverage.py tests/test_curated_coverage_followups.py", "exit": 0, "why": "29 passed in 7.05 s corpus-present (2 owning files)"}
{"t": null, "stamp": "none", "cmd": "tip: TDT_CORPUS_DIR=/private/tmp/nonexistent-corpus-tdt uv run pytest -q -p no:randomly tests/test_curated_coverage_followups.py", "exit": 0, "why": "corpus-absent: 6 passed, 1 skipped in 14.72 s (slow 12-frame test skips without corpus)"}
{"t": null, "stamp": "none", "cmd": "base c95b48ba5: 12-frame replay build_real_bundles(names=*-desks) + real_day_plans + load_freeze + coverage_report", "exit": 0, "why": "base total 148: duplicate_primary_home 64, label_mismatch 33, missing_target 49, phantom_home 2"}
{"t": null, "stamp": "none", "cmd": "tip: 12-frame replay (same script/input)", "exit": 0, "why": "tip total 113: duplicate_primary_home 64, missing_target 49; label_mismatch 0, phantom_home 0"}
{"t": null, "stamp": "none", "cmd": "cd /private/tmp/wt-covfix-p0 && make log-lint", "exit": 1, "why": "our worklog passes (0 red for coverage-adapter-fix-1); exit 1 is pre-existing tracked log land-79-lander-r4.md, whose opening why is not exactly lane start (unchanged at base c95b48ba5, not edited by this lane)"}
{"t": null, "stamp": "none", "cmd": "cd /private/tmp/wt-covfix-p0 && make verify-static-changed BASE=c95b48ba5", "exit": 0, "why": "static changed gate green (comments 0, sizes/budgets unchanged, context-map checked)"}
```

## Reframe + Ambition

Reframe: the 148-violation 12-frame ledger is one instrument's mixed record, not one bug. The adapter's share is two false-positive classes: (a1) label_mismatch compared body subhead role=heading text to the title and failed hyphen line-wrapped titles because _visible joins lines with a space; (a2) phantom_home counted only part.item_id == home.item_id with visible text, ignoring open_item_id role=title text and picture primitives. Fix the instrument first, without touching semantic/freeze/oracle/product; real product debt (duplicate primary home 64, reader target 49, provenance candidate_unproved) stays visible and unchanged. Altitude: a trustworthy real-day coverage gate for the one-home contract. Depth: raw PagePlans + primitive ownership + base-vs-tip same-input replay. Range: skipped (narrow test-only fix); Speed skipped. Outside judge: red-first tests at base vs tip, 12-frame replay on the same cached input, owning 29-test suite, verify-static-changed. Rewritten brief: "Remove adapter false positives for hyphen-wrapped title labels, body subhead headings, and open-title/empty-alt-picture ownership, preserving real wrong-label, phantom, and cut-continuation negatives; prove with base-vs-tip replay and red-first tests."

## 1. Implementation (commit 04d3ad70c)

- `backend/tests/curated_coverage_adapter.py` only:
  - hyphen line-wrap normalization (`_unwrapped`, HYPHEN_WRAP) used by `_label_matches`;
  - label_mismatch checks only `role == "title"` primitives (both home and target paths), so body `heading` subheads are not compared to the title;
  - `_owns`/`_titles` count open_item_id role=title text and picture primitives in owned/title_parts, preserving phantom_home for genuinely titleless pages.
- `backend/tests/test_curated_coverage_followups.py`: 3 new tests (hyphen-wrapped title, body subhead heading, feature open title + empty-alt picture). Existing negatives (wrong heading, cut-continuation duplicate, phantom) unchanged.
- No product, freeze, oracle, or semantic.py edits; no comments added (comments gate 0).

## 2. TDD red -> green receipts

- Red at base c95b48ba5 (scratch worktree with tip test file, base adapter):
  `cd /private/tmp/wt-covfix-base-red/backend && uv run pytest -q -p no:randomly tests/test_curated_coverage_followups.py::test_adapter_accepts_a_hyphen_wrapped_title_label tests/test_curated_coverage_followups.py::test_adapter_does_not_label_check_a_body_subhead_heading tests/test_curated_coverage_followups.py::test_adapter_feature_open_title_and_empty_alt_picture_are_not_phantom` → exit 1, **3 failed** in 0.59 s (label_mismatch:f12436c4f445:body#1 x2; phantom_home:2a1640ff9721:news#1).
- Green at tip 04d3ad70c: same 3 nodeids → exit 0, **3 passed** in 0.48 s.
- Owning corpus-present: `uv run pytest -q -p no:randomly tests/test_curated_coverage.py tests/test_curated_coverage_followups.py` → exit 0, **29 passed** in 7.05 s.
- Owning corpus-absent: `TDT_CORPUS_DIR=/private/tmp/nonexistent-corpus-tdt uv run pytest -q -p no:randomly tests/test_curated_coverage_followups.py` → exit 0, **6 passed, 1 skipped** in 14.72 s.

## 3. Replay receipts (same 6 days x A4/phone = 12 frames, same cached corpus)

Script: `build_real_bundles(names=tuple(f"{day}-desks" for day in oracle.DAYS))`, `real_day_plans()`, `oracle.load_freeze()["days"]`, `coverage_report(PagePlan.model_validate(frame["plan"]), pool, expected)` with `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B`.

| kind | base c95b48ba5 | tip 04d3ad70c |
|---|---:|---:|
| label_mismatch | 33 | **0** |
| phantom_home | 2 | **0** |
| duplicate_primary_home | 64 | 64 (unchanged) |
| missing_target | 49 | 49 (unchanged) |
| total | 148 | 113 |

## 4. Performance

No perf change: test-only adapter and tests; one regex normalization per label comparison, no product/runtime code, no query or render path touched.

## 5. Cleanup

Own scratch only: red-scratch worktree /private/tmp/wt-covfix-base-red removed with `git worktree remove --force` after receipts; no old worktrees/storage/corpus deleted; `uv run` created the worktree-local ignored `.venv` for tests only and no tracked scratch remains; sidecar progress opened by `make lane-start` under the clone scratch dir is durable lane evidence.

## 6. Friction

Obstacle: the lane committed only code/tests without the mandatory tracked worklog/report block at 04d3ad70c. Cost: reviewer had to reconstruct TDD red/green and replay receipts independently and the lane was blocked/not landable, adding one pass2 lane and re-review. Smallest fix: the lane-start/worklog step is already prescribed; make the first lane commit include the worklog with report block/receipts (or the brief's finish checklist order: worklog -> context map -> commit).

## 7. Limits / could_not_check

- No full `verify-fast`/full suite, no land-suite, no trusted lake run, and no browser/keyboard proof in this lane (test-only scope; focused owning suite + static gate + replay).
- Product debt remains by scope and is visible in replay: duplicate_primary_home 64, missing_target 49, plus 412 candidate_unproved provenance identities; this lane only removes adapter false positives.
- Corpus-present receipts ran against worktree harness-local/corpus; corpus-absent branch checked via TDT_CORPUS_DIR pointing to an absent path. Base-red scratch ran without committing any base code.
- `make log-lint` is red only on pre-existing tracked log `evidence/worklogs/lanes/land-79-lander-r4.md` (opening `why` is not exactly `lane start`; unchanged from base c95b48ba5); this lane's worklog has 0 defects. Left untouched as another lane's historical record.

## 10. Tools I did not use, and why

- `make verify-fast` — not_needed: test-only adapter change; focused owning suite (29 passed corpus-present, 6 passed 1 skipped corpus-absent) plus verify-static-changed ran.
- `make verify-full` — not_run: full suite/soak is CI/nightly scope, not this test-only lane.
- `make verdict` — not_run: no merge/push in this lane.
- `make cost` — not_used: bounded local test/replay measurements, no spend path.
- `make explain` — not_used: target semantics read directly in Makefile.
