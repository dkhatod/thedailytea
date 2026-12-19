# landing-obligation-ledger-1-pass2 — work log

Close the 6 review followups on `lane/landing-obligation-ledger-1` @ `c00d5e2fa` with red-first
tests: fail-closed skip rows, owned-invoker exit, derived receipt refusal, precheck report,
provenance tests, and one green/deferred wording decision.

## LOG

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/landing-obligation-ledger-1-pass2 /tmp/wt-lol1p2 lane/landing-obligation-ledger-1", "exit": 0, "why": "base c00d5e2fa"}
{"t": null, "stamp": "none", "cmd": "uv sync --offline --no-progress -q", "exit": 0, "why": "worktree has no .venv"}
{"t": null, "stamp": "none", "cmd": "pytest test_landing_obligations.py test_land_check.py test_land_suite_scope.py -q", "exit": 0, "why": "baseline 34 passed in 11.22 s"}
{"t": null, "stamp": "none", "cmd": "pytest test_landing_obligations.py -q (new tests, base source)", "exit": 1, "why": "red-first: 13 failed / 11 passed (12 followup reds + 1 trimmed-archive artifact)"}
{"t": null, "stamp": "none", "cmd": "pytest test_landing_obligations.py test_land_check.py test_land_suite_scope.py + 5 precheck cases -q", "exit": 0, "why": "52 passed after the fixes"}
{"t": null, "stamp": "none", "cmd": "pytest test_land_precheck.py (3 real-tree red-stage cases)", "exit": 0, "why": "3 passed in 44.31 s after the partial report"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=c00d5e2fa", "exit": 0, "why": "green for 7 changed python files"}
{"t": null, "stamp": "none", "cmd": "scripts/static_delta.py --base c00d5e2fa", "exit": 0, "why": "PASS — 0 introduced (ruff, format, pyrefly, sizes)"}
{"t": null, "stamp": "none", "cmd": "scripts/check_sizes.py --changed c00d5e2fa --base c00d5e2fa", "exit": 0, "why": "7 files, 0 over budget; land_obligations 696/700, land_check 698/700 untouched"}
{"t": null, "stamp": "none", "cmd": "scripts/check_comments.py --changed c00d5e2fa", "exit": 0, "why": "0 unmarked comments added"}
{"t": null, "stamp": "none", "cmd": "harness/bin/harness.py check --fail-on-seam --base c00d5e2fa", "exit": 0, "why": "no seam touches detected"}
{"t": null, "stamp": "none", "cmd": "scripts/context_map.py --write; scripts/rederive.py", "exit": 0, "why": "context-map, scripts inventory, report page and parameter-proofs wall stamp refreshed; rederive clean"}
{"t": null, "stamp": "none", "cmd": "scripts/verify_changed.py --base c00d5e2fa", "exit": 0, "why": "green · 391 passed, 0 failed, 1 skipped · static 15.1 s + tests 490.2 s = 509.1 s · 30 of 884 files · run 20261219T101901-e64ef306a8"}
{"t": null, "stamp": "none", "cmd": "harness/devx/worklog_lint.py", "exit": 0, "why": "0 red (LOG + §10 on the tracked corpus)"}
{"t": null, "stamp": "none", "cmd": "scripts/tip_audit.py --require-tip", "exit": 1, "why": "96/97 · the one red is the lander receipt (evidence/suite_green.json stale at f3dab3b70) · 0 of 4 walls stale"}
```

**Wall clock:** untimed start → 2026-12-19T10:28Z   **Commands:** ~40   **Guarded seconds:** unknown
**Tip at start:** c00d5e2fa   **Tip at end:** cd298ff63 (code tip; worklog/derived commits follow — final sha in the report)   **Files touched:** 16

## 1. Where I started, and why there

Read the pass2 brief, `docs/harness/HEAD.md` and the review JSON's 6 followups, then the lane's
own files: `scripts/land_rows.py`, `scripts/land_obligations.py` (667/700),
`scripts/land_check.py` (698/700), `scripts/land_precheck.py`, `harness/landing_obligations.toml`,
the three owning test files + `test_land_suite_scope.py`, `docs/harness/LANDING.md`,
`scripts/skip_guard.py`, and `lane/corpus-quality-gate-1:scripts/skip_guard.py` for the dedupe
rule (`CORPUS_RE` / `is_corpus_guard` / `corpus_skipped`). Baseline: 34 passed in 11.22 s.

Approach: all new rules live in the readers (`land_rows`, `land_obligations`,
`land_precheck.run_precheck`); `land_check.py` stays at 698/700 (zero lines). Tests were written
and run red before the source changes.

## 2. The recon that paid, and the recon that did not

- **Paid:** `land_check.py` is 698/700 and every receipt decision already routes through
  `land_obligations.suite_report`/`receipt_refusal`, so fixes 1/2/3/6 cost zero lines there.
- **Paid:** `lake_ingest.py:320` folds sink rows `xfail` by `reason_code == "xfail"` and
  `native.py` writes outcome `xfail` — `runs.skipped` always equals the non-xfail skipped
  rows on a real run (real-observer test: `runs == (4, 0, 1, 1)`), so count equality is safe.
- **Paid:** `lake.connect(read_only=True)` on a missing lake returns an empty in-memory schema,
  not an exception — "unreadable" had to be absent `runs` row + count mismatch, proven by temp
  lake tests, not an `except` branch.
- **Paid:** the precheck stage-removal mutation test: dropping `merge-audit`/`static`/
  `doc-freshness` now reds through the ledger's "stage absent" UNKNOWN/blocking; the test asserts
  the stronger red naming the row instead of green.
- **Bought nothing:** counting skipped outcomes only by SQL `outcome = 'skipped'` — the lake
  stores xfail rows with `outcome='skipped'`, `reason_code='xfail'` (46 = 40 + 6), so the
  reason_code filter is the one that matters.

## 3. Decisions, and what decided them

- **Green/deferred (followup 6):** chose **rename `green` → `local_green` + `deferred` list**,
  not "green false unless all always-rows PASSED": the land-suite receipt can never own
  `ci-land-check`, `comment-pins`, `walls-refresh` or nightly rows, so the strict option would
  make a green receipt impossible at landing. `local_green` is true only when this report owns
  no blocking non-PASSED row; `deferred` names every deferred UNKNOWN (including
  `required_when="always"` rows); the refusal sentence says "a green receipt cannot carry a
  blocking obligation UNKNOWN or FAILED"; `receipt_refusal` derives from `state` + ledger id
  coverage and never reads `local_green`/`summary`. Cost to reverse: one field name + docs.
- **Unreadable skip rows:** `skipped_reasons` returns `list[str] | None`; `None` is passed as
  `corpus_skipped=None` into `evaluate`/`_status` → UNKNOWN blocking when the corpus is on the
  tree, UNKNOWN deferred naming the absent corpus when it is not.
- **Dedupe with `corpus-quality-gate-1`:** that lane's `skip_guard.corpus_skipped` is not on this
  base, so the reader excludes xfail itself and matches the ledger's `skip_markers`; the merge
  note (module docstring, LANDING.md, STATE.md) names `skip_guard.corpus_skipped` as the one
  owner to route through.
- **Precheck:** `run_precheck` prints `land_obligations.report(exits, root, label="land-precheck")`
  and reds when a blocking obligation is not PASSED; `make land-check` keeps showing the 3
  precheck rows deferred UNKNOWN naming their invoker. On a red stage the report runs
  `partial=True` (only rows whose invoker this run executed), so a stopped precheck never names
  a stage it did not reach.

## 4. Dead ends, with their price

- **Whole-tree copy for an isolated mutation proof:** `rsync` without excluding `harness-local`
  copied 13 GB in 2 min before I killed it; the mutation proof ran in an 11 MB `git archive` tree
  with the 3 source files checked out from `c00d5e2fa`.
- **Keeping `receipt_refusal` trusting per-row `blocking` but checking `FAILED` only:** a
  tampered `{"state":"UNKNOWN","blocking":false}` would pass; a deferred UNKNOWN cannot be
  recomputed from the receipt alone (it needs the run's owned set and corpus presence) — stated
  as a limit; FAILED is refused regardless of the flag.
- **Foreground `verify_changed.py`:** killed at the 120 s tool wall; rerun detached.
- **Full 23-row report after a red precheck stage:** it put unrun stage names (doc-freshness,
  derived-pins) in stdout and reded 3 existing real-tree precheck tests (they assert the later
  stage never appears); fixed with the partial report, not by loosening those assertions.

## 5. What I could not find

- No shipped precheck receipt file: the precheck report is stdout only (writing `evidence/...`
  would dirty the tree before its own derived-pins stage). A lander reading
  `obligations.statuses.merge-audit` in the suite receipt still sees deferred UNKNOWN for that
  row; the PASSED lives in the precheck's stdout report. A recorded precheck report path the
  ledger could name would close this.
- `receipt_refusal` cannot distinguish a legitimately deferred UNKNOWN from a tampered
  `blocking:false` UNKNOWN without the run context; a receipt carrying the owned-invoker set and
  corpus presence would make that derivable.

## 6. Where I waited

- `verify_changed.py --base c00d5e2fa`: 392 selected tests, including the 5 scratch-worktree
  precheck cases and two xdist-count cases; run detached via `bg_run`.
- `rederive.py` stamp read of `parameter-proofs`: 65.9 s (17 proved) each time LANDING.md moved
  (it is one of its 56 inputs); two reads in this lane, the second at 711b3f7c2.

## 7. What I would delete, and what I would keep

- **Delete:** `obligations.green` — removed, not kept beside `local_green` (no backwards compat:
  receipts without per-obligation statuses are refused until `make land-suite` rewrites them).
- **Keep:** the 23-row ledger and `meta_gate_problems` — no new row was needed; every fix lives
  in the readers (23 rows, 0 meta-gate problems at the tip).

## 8. What I would tell the next lane, in three lines

- Read `scripts/skip_guard.py` on `lane/corpus-quality-gate-1` before touching corpus skip
  counting; at merge route through `corpus_skipped`, never two rules.
- `land_check.py` is 698/700 and `land_obligations.py` 696/700 — put receipt logic in
  `land_obligations.py` / `land_rows.py`, and check `wc -l` before editing.
- The lander must re-run `make land-suite` at the landed tree: the old receipt is refused by
  design (no statuses), and `local_green` + `deferred` are the new block; rederive refreshes the
  parameter-proofs wall when LANDING.md changes (~66 s).

## 9. Honest numbers

- Owning tests after the fixes: **38 passed in 12.40 s** (test_landing_obligations +
  test_land_check) and **26 passed, 6 deselected in 1.38 s** (precheck unit cases); baseline 34
  passed in 11.22 s; the 3 real-tree precheck red-stage cases 3 passed in 44.31 s (**evidenced**).
- Red-first / mutation proof (**evidenced**, tip tests vs c00d5e2fa source in an 11 MB
  `git archive` tree with `git init`):
  - all three source files reverted: **18 failed / 15 passed** over the 24 obligation tests + 2
    precheck report tests + 7 stage-removal cases (12 + 5 followup reds, plus 1 trimmed-archive
    missing `backend/tests`).
  - only `land_rows.py` reverted (fix 1): 4 reds (5 failed incl. the archive artifact) —
    `test_skipped_reasons_reads_real_lake_rows_
    and_excludes_xfail`, `test_unreadable_or_mismatched_skip_rows_fail_closed_as_blocking_unknown`,
    `test_run_suite_refuses_a_corpus_skip_read_through_the_real_lake`,
    `test_run_suite_writes_the_receipt_when_the_only_corpus_row_is_xfail`.
  - only `land_obligations.py` reverted (fixes 2/3/6): 10 reds (11 failed incl. the artifact) —
    the 5 `local_green` renames,
    `test_an_owned_invoker_nonzero_exit_...`, `test_receipt_refusal_refuses_statusless_tampered_
    and_null_status_entries`, `test_a_deferred_required_unknown_is_named_deferred_...`, plus the
    fail-closed skip-row cases.
  - only `land_precheck.py` reverted (fix 4): 5 failed / 4 passed — both precheck report tests +
    the 3 parametrized stage-removal cases for ledger rows.
  - `test_land_check.py` + `test_land_suite_scope.py`: 17 passed on the base source too — their
    change was fixture honesty (real status maps); the refusal behaviour is pinned in
    `test_landing_obligations.py`.
- `verify-static-changed BASE=c00d5e2fa`: green, 7 changed python files (**evidenced**);
  `static_delta --base c00d5e2fa`: PASS, 0 introduced (**evidenced**).
- `check_sizes --changed`: 7 files, 0 over budget; `land_obligations.py` 696/700,
  `land_check.py` 698/700 (untouched), `land_rows.py` 256, `land_precheck.py` 384 (**evidenced**).
- `check_comments --changed c00d5e2fa`: 0 unmarked added (**evidenced**).
- `harness.py check --fail-on-seam --base c00d5e2fa`: exit 0, no seam touches (**evidenced**).
- doc checks (`check_doc_citations`, `adr_index --check`, `harness_docs`, `vocab`): all green
  (**evidenced**).
- `rederive.py`: clean at the tip; parameter-proofs wall 17/17 green, 4 walls current
  (**evidenced**).
- `verify_changed.py --base c00d5e2fa`: **green** · 391 passed, 0 failed, 1 skipped · static 15.1 s + tests 490.2 s = 509.1 s · 30 of 884 files · selection recorded run 20261219T101901-e64ef306a8 (**evidenced**).
- `worklog_lint`: 0 red (LOG + §10 on the tracked corpus) (**evidenced**).
- `tip_audit --require-tip`: 96/97 at cd298ff63, tree clean · the one red is the suite receipt
  (stale at f3dab3b70 — the lander's `make land-suite`) · 0 of 4 walls stale (**evidenced**).
- Not run: `make land-suite` (lander receipt), `make verify-fast` / `make verify-full` (forbidden
  in a lane), `make instruments`, `make sabotage` (no wall re-read demanded beyond
  parameter-proofs). Seconds saved: unevidenced, not totalled.

## 10. Tools I did not use, and why (an enum, not a feeling)

- make find — not_used (git grep and rg on known file lists)
- make explain — not_used (no gate failed outside the owning tests)
- make cost — not_used (no run above ~10 s apart from verify-changed, run directly)
- make verdict — not_used (changed tests were run directly; no unrelated red met)
- make lanes CLAIM — not_used (single-lane worktree, no overlapping edit)
- make lane-start — not_present (worklog written at the end from the LOG block)
