# main-push-floor-1 — work log

**Wall clock:** 2026-12-21T12:04:32-05:00 → 2026-12-21T12:11:00-05:00   **Commands:** 7   **Guarded seconds:** unknown
**Tip at start:** 9bfd6bcab   **Tip at end:** lane tip on base 9bfd6bcab (see git log -1)   **Files touched:** 10 owned tracked files before derived pins

## LOG

```jsonl
{"t": "2026-12-21T12:04:32-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~12:05", "stamp": "derived", "cmd": "read brief, land_floor.py, test_land_floor.py, LANDING.md, verify.yml, harness floor test", "exit": 0, "why": "recon: the push short-circuit in scripts/land_floor.py returned before the receipt walk; docs and workflow comments repeated it"}
{"t": "~12:07", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_land_floor.py -q", "exit": 1, "why": "TDD red: 4 failed (push receipt and push fallback cases), 9 passed"}
{"t": "~12:08", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_land_floor.py -q", "exit": 0, "why": "TDD green: 13 passed after resolve() walks the floor for push runs too"}
{"t": "~12:09", "stamp": "derived", "cmd": "uv run ruff check scripts/land_floor.py scripts/tests/test_land_floor.py harness/tests/test_verify_jobs_floor.py harness/tests/test_ci_names_the_size_gate.py scripts/explain_gate_lane.py", "exit": 1, "why": "one E501 in the edited harness floor test message"}
{"t": "~12:09", "stamp": "derived", "cmd": "uv run ruff format ... && uv run ruff check ...", "exit": 0, "why": "format applied and all checks passed"}
{"t": "~12:10", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_land_floor.py harness/tests/test_verify_jobs_floor.py harness/tests/test_ci_names_the_size_gate.py scripts/tests/test_explain.py scripts/tests/test_harness_docs.py scripts/tests/test_check_doc_headings.py scripts/tests/test_check_doc_citations.py scripts/tests/test_docs_dupes.py scripts/tests/test_tip_audit.py -q", "exit": 1, "why": "before fixes: 6 failed, 158 passed -- moved verified date broke tip-audit sabotage anchor context-map-check, and renamed LANDING heading needed a heading allow row"}
{"t": "~12:11", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_land_floor.py harness/tests/test_verify_jobs_floor.py harness/tests/test_ci_names_the_size_gate.py scripts/tests/test_explain.py scripts/tests/test_harness_docs.py scripts/tests/test_check_doc_headings.py scripts/tests/test_check_doc_citations.py scripts/tests/test_docs_dupes.py scripts/tests/test_tip_audit.py -q", "exit": 0, "why": "after restoring verified date and recording the heading allow row: 157 passed"}
```

## 1. Where I started, and why there
Read the brief and the owning files: `scripts/land_floor.py` returned `compare_base` immediately when `pr_base` was empty, so a merge push never reached `floor()`. `docs/harness/LANDING.md`, `.github/workflows/verify.yml`, `harness/tests/test_verify_jobs_floor.py`, `harness/tests/test_ci_names_the_size_gate.py` and `scripts/explain_gate_lane.py` repeated the old push-before rule.

## 2. The recon that paid, and the recon that did not
- `git grep` for `land_floor|push run|before sha|PR base|last landed` found the stale push claim in LANDING, workflow comments, floor tests, the workflow guard test and the explain-gate row; it also found older stale CI floor commands in `docs/testing-and-deployment.md` and `docs/harness/HOWTO-tooling.md`, updated to point at LANDING.
- Reading the PR #129/merge-push evidence in LANDING confirmed the reframe: comparison-base defect, not content regression; the receipt walk is the same for both event types.
- Reading `scripts/sabotage_catalogue_gates.py` paid off when the first focused run redded: `verified: 2026-12-20` in testing-and-deployment is a mutation anchor, so that date stays.

## 3. Decisions, and what decided them
- Resolve walks `floor()` before branching on `pr_base`: both PR and push runs use the newest strict-ancestor land-suite receipt; no receipt/git failure/shallow falls back to `pr_base` for PR and `compare_base` (before sha) for push, with a reason line.
- Kept the existing PR line wording and matched it for push (`push before <sha> reserved for the seam gate`), so no consumer/test loses the PR-base explanation.
- Seam gate and selector shadow semantics untouched; only comments/docs clarify they still use `COMPARE_BASE` / PR base.
- Retitled the LANDING section to cover both run types and recorded the required `scripts/doc_heading_allows.toml` decision row; kept the testing/deployment verified date because the sabotage/tip-audit anchor pins it.

## 4. Dead ends, with their price
- Bumping `verified: 2026-12-20` in `docs/testing-and-deployment.md` to 2026-12-21 broke the `context-map-check` sabotage anchor and tripped 6 focused tests (158 passed); cost one test run (~20 s) plus diagnosis, fixed by restoring the date.
- Renaming the LANDING heading without the allow row tripped the heading gate; fixed by adding the documented allow decision rather than keeping a PR-only heading on a both-run section.
- No implementation dead ends: the failing tests named the exact old return line.

## 5. What I could not find
No local end-to-end CI push run is reproducible here; the fresh `verify-changed` gate and the synthetic git fixtures are the local proof. A full `land-suite`/CI run is not owned by this lane.

## 6. Where I waited
None over 30 s; focused runs took ≤20 s each and uv provisioned a local venv on first use.

## 7. What I would delete, and what I would keep
Delete the old push short-circuit and the stale docs/comment claim that a push keeps its before sha. Keep the explicit fallback reason line and the real-git-repo tests, including the shallow/git-error boundaries.

## 8. What I would tell the next lane, in three lines
- `scripts/land_floor.py` is the one base owner: PR and push both walk strict ancestors for the last land-suite receipt; fallback differs (PR base vs push before sha) and prints why.
- Do not "modernize" `verified: 2026-12-20` in `docs/testing-and-deployment.md`: it is a live sabotage anchor checked by tip-audit.
- Renaming a tracked doc heading needs a `scripts/doc_heading_allows.toml` decision row or `make verify-changed` reds on the heading sweep.

## 9. Honest numbers
- TDD red `test_land_floor.py`: exit 1, 4 failed / 9 passed in 2.69 s (evidenced).
- TDD green `test_land_floor.py`: exit 0, 13 passed in 2.74 s (evidenced).
- Focused floor/workflow/explain/docs/tip set after fixes: exit 0, 157 passed in 19.71 s (evidenced).
- Ruff check on 5 changed Python files: exit 0, all checks passed (evidenced).
- Performance: no runtime change in the receipt walk; now also runs for push runs (one existing `git log --topo-order` call), no new I/O or loops; no measured before/after delta (evidenced logic, not timed).

## 10. Tools I did not use, and why (an enum, not a feeling)
- make find — not_used (the brief and `git grep` named the files)
- make explain — not_used (no unexplained red gate)
- make cost — not_used (no long wait or performance claim)
- make lanes — not_used (single-lane worktree, no shared-checkout claims)
- make verdict — not_used (no suite-wide run or merge)
- make land-suite / make verify-fast / make verify-full — not_run (lane gate is `make verify-changed BASE=<base>`; no duplicate full-suite run)
- `OptMem` — not_run (brief says skip)

## Followup (21 Dec)

Wording-only followup on the same branch so PR #138 gets a new head: `scripts/tests/test_land_floor.py`
module docstring now states the PR+push rulings (18 Dec + 21 Dec, with the main push run evidence),
and `harness/tests/test_verify_jobs_floor.py` test renamed from PR-only to
`test_the_floor_step_derives_a_pr_and_push_base_from_the_last_landed_floor`. No behavior, docs,
or workflow changes; focused floor tests and fresh `make verify-changed BASE=9bfd6bcab` below.

## Report block
- **Reframe+Ambition:** the main-push red was a comparison-base defect, not a content regression; the push path now uses the same last landed land-suite receipt as PR runs, with push `before` sha only as a no-receipt fallback, one owner for both, seam gate and selector shadow unchanged. Ambition: no hidden check weakened and one fact owned once in LANDING/code.
- **TDD commands/exits:** red `uv run pytest scripts/tests/test_land_floor.py -q` exit 1 (4 failed / 9 passed); green same command exit 0 (13 passed); focused floor/workflow/explain/docs/tip set exit 0 (157 passed).
- **Perf before/after or no change:** no measurable performance change; same single `git log --topo-order` receipt walk, now for push runs too; no new I/O or process.
- **Cleanup:** no scratch files outside ignored `.venv`; no worktree/branch created beyond the assigned one; OptMem skipped; headless; no push/merge; no harness/Fabric runtime changes.
- **Friction:** bumping `verified: 2026-12-20` in `docs/testing-and-deployment.md` broke the `context-map-check` sabotage anchor in tip-audit and cost a 6-failure focused rerun; smallest fix is to leave that anchor date alone (the date is a mutation target, not prose) and record the heading allow separately.
- **Skills/docs gaps:** docs-writing, quality scale and no-ai-slop applied to the touched docs (one job per page/section, current owner facts, no new TL;DR/duplicate rule, route to LANDING); heading retitle recorded in `scripts/doc_heading_allows.toml`. Gap: did not rewrite the older LANDING/testing-deployment/HOWTO pages beyond the floor-base facts, and no full land-suite/CI push run was possible locally; fresh `verify-changed` gate result is reported in the READY packet at the final tip.
- **Limits:** synthetic git fixtures prove resolve/fallback; no real GitHub push run; derived pins/walls/context-map refreshed after the content commit and verified at the final tracked tip.
