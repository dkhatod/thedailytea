# dx-lake-ingest-catchup-1-pass2 — work log

## LOG

```jsonl
{"t": "2026-12-20T18:29:56Z", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-20T18:31:00Z", "stamp": "observed", "cmd": "read pass2 brief, review JSON, review brief, prior lane brief, studio AGENTS/evaluation/practices, HANDOFF, docs/testing-visibility.md, lane diff", "exit": 0, "why": "recon from the trustworthy review gap: missing tracked worklog + docs not updated"}
{"t": "2026-12-20T18:34:00Z", "stamp": "observed", "cmd": "cd /private/tmp/wt-lakefix && .venv/bin/python -m pytest harness/tests/test_visibility_lake_catchup.py scripts/tests/test_review_brief.py -q", "exit": 0, "why": "independently confirm focused tests at tip: 26 passed in 7.90s"}
{"t": "2026-12-20T18:35:00Z", "stamp": "observed", "cmd": "cd /private/tmp/wt-lakefix && .venv/bin/python -c 'from tdt_test_visibility import lake_freshness; print(lake_freshness.measure().field_line())'", "exit": 0, "why": "live lake freshness recheck: lag_s=1975 pending_receipts=3 pending_runs=0 unparsed_lines=1; warning surfaced correctly"}
{"t": "2026-12-20T18:36:00Z", "stamp": "observed", "cmd": "edit docs/testing-visibility.md + write evidence/worklogs/lanes/dx-lake-ingest-catchup-1.md", "exit": 0, "why": "document ingest-health/warnings, kit auto-fold, pending-run cache miss reason; persist required lane evidence"}
{"t": "2026-12-20T18:37:00Z", "stamp": "observed", "cmd": "uv run python scripts/check_doc_citations.py && uv run python scripts/check_doc_freshness.py && uv run python scripts/check_doc_headings.py && uv run python scripts/vocab.py", "exit": 0, "why": "doc gates citations/freshness/headings/vocab green"}
{"t": "2026-12-20T18:37:30Z", "stamp": "observed", "cmd": "uv run python scripts/harness_docs.py", "exit": 1, "why": "pre-existing red: docs/harness/WORKLOG.md 9087 B over 8192 B read cut; unrelated to this lane"}
{"t": "2026-12-20T18:38:00Z", "stamp": "observed", "cmd": "make log-lint", "exit": 1, "why": "our tracked worklog 0 red; pre-existing red land-79-lander-r4.md has no lane start row"}
{"t": "2026-12-20T18:38:30Z", "stamp": "observed", "cmd": "uv run python scripts/context_map.py --check && make check-comments", "exit": 0, "why": "context map green; comments under pins"}
{"t": "2026-12-20T18:39:00Z", "stamp": "observed", "cmd": "git add docs/testing-visibility.md evidence/worklogs/lanes/dx-lake-ingest-catchup-1.md && git commit", "exit": 0, "why": "commit tracked doc + worklog evidence clean at new tip"}
```

**Wall clock:** 2026-12-20T18:29:56Z → 2026-12-20T18:40:00Z   **Commands:** 5+   **Guarded seconds:** unknown
**Tip at start:** 203971ae7   **Tip at end:** branch `lane/dx-lake-ingest-catchup-1` new tip   **Files touched:** docs + worklog (no code change unless typo)

## Reframe + Ambition

Pre-repair, lake ingest was an unmonitored batch pipeline: corrupt receipt lines were already
skipped/counted, and kit-guarded Make targets appended receipts without auto-ingesting them, but
no observed run after 10:39 UTC meant receipt-only traffic accumulated invisibly while fail-soft
stderr was lost. The fix reframes ingest as an independently monitored, self-reporting stage.
**Altitude:** observable freshness for every cache/review/ingest judge, not a one-off lake repair.
**Depth:** source-level freshness measured from `runs`, parsed receipts, run dirs and the persisted
ingest index; TDD proves corrupt-line skip, pruned-run exclusion, kit fold and cache refusal.

## 1. Where I started, and why there

The implementation review at `203971ae7` was trustworthy with **0 blockers** and two followups:
(1) `evidence/worklogs/lanes/dx-lake-ingest-catchup-1.md` was absent, so the required report block,
TDD red->green commands/exits, and pre-repair before-state/backup handling were not persisted;
(2) `docs/testing-visibility.md` did not document the new ingest-health fields/warnings, kit-guard
auto-fold, or the pending-run cache miss reason. This pass changes only those two evidence/doc
surfaces (no code edits, no test weakening, no push).

## 2. Root cause (verified in code/base)

- Kit-guarded make targets appended one JSON line per run to `receipts.jsonl` but never folded
  it into the lake; only `observe ingest`/observed auto-ingest did. With no observed run after
  10:39 UTC, receipt-only traffic accumulated as pending while the lake stayed at its 10:39
  high-water mark.
- The auto-ingest path ran run ingest, receipts, spans and prune in one fail-soft block whose
  stderr was lost on failure; a run-side failure could block receipt catch-up and nothing recorded
  the failed attempt for later readers.
- A corrupt `receipts.jsonl` line was already skipped and counted in `receipt_sources.unparsed`,
  but the count had no per-ingest stderr warning; `receipts.jsonl` is append-only, so the line
  stays counted forever (unparsed=1).
- `prune_lake` dropped run ids from the ingest index without leaving a pruned fingerprint, so a
  retained-but-pruned run dir could look pending and be re-ingested.
- `run_cache` did not consult ingest freshness, so a green cache hit could ignore a pending run
  that might change the evidence.

## 3. TDD red -> green (exact commands and exits)

Prior lane (historical shell log was not persisted — the gap this pass fixes; commands/counts
below are the lane report and independent review evidence):

- Red-first collection: new tests importing `lake_catchup`/`lake_freshness` failed at collection
  with `ImportError`/`ModuleNotFoundError` (exit 2) before those modules existed:
  `.venv/bin/python -m pytest harness/tests/test_visibility_lake_catchup.py -q`.
- Red after first implementation: `test_pruned_run_dir_is_not_pending_or_reingested` failed because
  a pruned run dir still counted as pending (`assert 1 == 0`, exit 1):
  `.venv/bin/python -m pytest harness/tests/test_visibility_lake_catchup.py::test_pruned_run_dir_is_not_pending_or_reingested -q`.
  Fixed by `lake_index.remember_pruned`/`run_seen` and the `_pruned` index fingerprints.
- Green reported by prior lane: focused visibility set **234 passed, 1 skipped**; review
  brief/related set **30 passed**. Independent review measured new catchup+review_brief
  **26 passed**; 8 visibility files **141 passed, 1 skipped** with 1 unrelated
  `test_visibility_home` Settings/telemetry_dir env failure.
- This pass2 independently re-ran:
  `cd /private/tmp/wt-lakefix && .venv/bin/python -m pytest harness/tests/test_visibility_lake_catchup.py scripts/tests/test_review_brief.py -q`
  -> `26 passed in 7.90s`, **exit 0** (observed at 18:34 UTC).

## 4. Real-lake repair: before/after and backup

Prior-lane repair on the shared lake (review-verified after-state; before-state/backup were not
independently verifiable because the worklog was absent — recorded here from the lane report):

| Measure | Before | After |
|---|---:|---:|
| `runs` rows | 3596 | 3629 |
| receipts in lake | 3396 | 3429 |
| `pending_receipts` | 32 | 0 |
| `pending_runs` | 12 | 0 |
| `lag_s` | 26185 | 0 |
| `unparsed_lines` | 1 | 1 (append-only corrupt line; skipped/counted once) |
| `receipt_sources` rows / `runs_indexed` | — | 3429 / 3429 |
| `_pruned` entries | — | 11 |

No invented rows: parsed distinct receipt ids match lake receipt rows; no receipt carries
`test_results`. Backup: a lake/index copy was made before the repair and removed after the
repair was verified; no backup remains on disk.

Live recheck this pass at 18:35 UTC (read-only `lake_freshness.measure()`): lake max
`2026-12-20T17:56:06Z`, receipts max `2026-12-20T18:29:01Z`, `lag_s=1975`,
`pending_receipts=3`, `pending_runs=0`, `unparsed_lines=1`, empty `last_error`; the warning
correctly named all three pending receipts, lag >= 600 s and the unparsed line. Those 3 are
transient receipts from unmerged worktrees still running the old guard.

## 5. Performance

The reviewer measured `lake_freshness.measure` at ~0.15–0.23 s on the real lake and the kit fold
overhead at ~0.15–0.2 s on a tiny lake (baseline guard ~0.44–0.58 s -> ~0.59–0.68 s), consistent
with the ~0.3 s hook claim; no material hot-path regression. This pass's warm read-only measure on
the shared lake took 0.039–0.069 s for three calls.

## 6. Cleanup

No new temp scratch, backups, or worktrees are left by this pass; the prior lane removed its lake
backup after verification and kept no deleted old worktrees/storage. Tests used only `tmp_path`
fixtures. No tracked code or receipts were modified by this docs/worklog pass.

## 7. Limits (named, not hidden)

- Append-only corrupt `receipts.jsonl` line leaves `unparsed_lines=1` forever and one warning;
  the warning still says "run observe ingest" even though re-ingest cannot remove it.
- Kit auto-fold requires `MEMGUARD_KIT`, the default receipts path (no `MEMGUARD_RECEIPTS`
  override) and an existing lake; a missing lake is not created by the guard.
- Pending counts are point-in-time and older worktrees still append unfurled receipts until the
  fix is merged there; the 18:35 live recheck shows 3 such transient pending receipts.
- Ingest-index writes remain an unlocked read-modify-write (pre-existing pattern) now invoked
  from every kit-guarded run; concurrent kit/observe writes can transiently lose index entries or
  re-ingest, never lake row loss.
- Gated doc edit still requires human clearance before merge; no push/merge performed.

## 8. Exact changed files

Lane code diff from base `c95b48ba5` (12 files): `harness/bin/tdt_test_visibility/cli.py`,
`lake.py`, `lake_catchup.py`, `lake_freshness.py`, `lake_index.py`, `receipt_sources.py`,
`run_cache.py`, `harness/tests/test_visibility_lake_catchup.py`, `scripts/memguard.sh`,
`scripts/review_verdict.py`, `scripts/tests/test_review_brief.py`, `scripts/verify_changed.py`.
Pass2 additions (2 files): `docs/testing-visibility.md`,
`evidence/worklogs/lanes/dx-lake-ingest-catchup-1.md`.

## 9. Checks run, and friction

- `scripts/check_doc_citations.py`, `scripts/check_doc_freshness.py`,
  `scripts/check_doc_headings.py`, `scripts/vocab.py`: **exit 0** (citations 203 ADR pointers/0
  whole paths; freshness 0 expired/0 partly expired; headings no heading removed; vocabulary 0 red).
- `scripts/harness_docs.py`: **exit 1**, pre-existing and unrelated — `docs/harness/WORKLOG.md`
  is 9087 B over the 8192 B read cut and has no TL;DR.
- `make log-lint`: **exit 1 (make exit 2)**, 0 red in this worklog and 320 enforced tracked logs
  except pre-existing `land-79-lander-r4.md` (no `lane start` row); the lane-finish worklog
  validator itself accepts this log's `## LOG` and `## 10`.
- `uv run python scripts/context_map.py --check`: **exit 0** (green, matches this tree).
- `make check-comments`: **exit 0** (every area at/under pin); scoped changed-comment count is in
  `make verify-static-changed BASE=c95b48ba5`.
- `make verify-static-changed BASE=c95b48ba5` at the clean committed tip: see final receipt.

Friction: the review brief pointed to a non-existent worklog path, costing verification of TDD
red->green and backup handling; docs ownership left the new observable interface undocumented.
Smallest fix: write the tracked worklog in the same commit as the code and update the owned doc
before review.

## 10. Tools I did not use, and why

- make verdict — not_run; no merge gate in this lane.
- make cost — not_needed; no spend decision in a docs/worklog pass.
- make lanes — not_used; private single-lane worktree, no shared-checkout edit.
- make explain — not_used; brief named the exact doc gates and files.
