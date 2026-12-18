# telemetry-chain-pass2 — work log

**Wall clock:** 2026-12-16T17:23:01-05:00 → 2026-12-16T18:45:00-05:00 (~82 min)   **Commands:** 32   **Guarded seconds:** 0 (no `memguard`-wrapped run; `land-suite` is the lander's and is recorded in its receipt)
**Tip at start:** `d46ef52a1` (rebased onto `origin/land/final5` `9b6d5adb5`)   **Tip at end:** the receipt commit (see `git log -1`)   **Files touched:** 11

## LOG

```jsonl
{"t": "2026-12-16T17:23:01-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q (at d46ef52a1, before rebase)", "exit": 1, "why": "reproduce the review blocker"}
{"t": null, "stamp": "none", "cmd": "git rebase origin/land/final5", "exit": 0, "why": "rebase the 19-commit chain"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q (rebased)", "exit": 1, "why": "after rebase, before re-derive"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "pins"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_telemetry_defaults.py backend/tests/test_telemetry_worker_bootstrap.py backend/tests/test_config_roundtrip.py backend/tests/test_http_telemetry.py backend/tests/test_config.py scripts/tests/test_config_explain.py harness/tests/test_dev_worker.py harness/tests/test_visibility_lake.py harness/tests/test_visibility_span_key.py -q", "exit": 0, "why": "owning tests"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_kit_receipts.py harness/tests/test_parameter_guards.py -q", "exit": 0, "why": "owning tests"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip (before the refresh)", "exit": 1, "why": "tip"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q (after the §6 re-derive)", "exit": 0, "why": "blocker closed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (clean tree at 833f51433)", "exit": 0, "why": "pins + walls refresh"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 9b6d5adb5", "exit": 0, "why": "size"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 9b6d5adb5", "exit": 0, "why": "static"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=9b6d5adb5", "exit": 0, "why": "gate"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_telemetry_defaults.py backend/tests/test_telemetry_worker_bootstrap.py backend/tests/test_config_roundtrip.py backend/tests/test_http_telemetry.py backend/tests/test_config.py scripts/tests/test_config_explain.py harness/tests/test_dev_worker.py harness/tests/test_visibility_lake.py harness/tests/test_visibility_span_key.py scripts/tests/test_projection_census.py -q", "exit": 0, "why": "owning tests"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_view.py -q", "exit": 0, "why": "owning tests"}
{"t": null, "stamp": "none", "cmd": "make land-suite", "exit": 0, "why": "suite receipt"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_check_sizes_write_tree.py scripts/tests/test_concepts.py -q (after the rebased land-suite red)", "exit": 0, "why": "owning tests"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (clean tree at 0daeef342)", "exit": 0, "why": "pins + walls refresh"}
{"t": null, "stamp": "none", "cmd": "make land-suite (at 4eac8ed9d)", "exit": 0, "why": "suite receipt"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 0, "why": "tip"}
```

## 1. Where I started, and why there

The review JSON (`harness-local/agent-workflow/reviews/telemetry-chain.json`, 1 blocker) and the brief, then the
failing test itself: `scripts/tests/test_projection_census.py::test_the_doc_quotes_the_consumer_counts_the_census_holds`
fails at `d46ef52a1` with `(52, 24, 3, 10, 15) == (54, 24, 3, 10, 17)` and, in the same file,
`test_the_doc_quotes_the_wall_input_counts_and_matrix_the_census_holds` (`scenarios 125 != 126`).
Worktree `lane/telemetry-chain-pass2` off `lane/telemetry-drop-legacy-env` `d46ef52a1`, then
`git rebase origin/land/final5` (`9b6d5adb5`).

## 2. The recon that paid, and the recon that did not

- **Did `lane/projection-doc-derived` land?** No. `lane/projection-doc-derived` and its pass2 branch
  from `9b6d5adb5` and are neither merged into `origin/land/final5` nor reviewed clean (its own review
  leaves a blocker: census baseline 66 vs 70). `origin/land/final5` is still `9b6d5adb5`, so the
  brief's first fork does not apply: the §6 rows are fixed here by hand from the census, and the doc
  rewrite is left to that lane.
- `git grep -n "tip-audit" evidence/projection/census.py` — paid: consumer counts are `git grep -l`
  over tracked files, so the lane's own worklog (a `records` consumer) and STATE.md (a `docs`
  consumer) move the very numbers §6 quotes; the census had to be re-run with the worklog tracked,
  and the doc row set last.
- `sed backend/app/worker.py` around `_run_compose` — paid: `refreshes_before_compose` is true only
  for `trigger == 'manual'`, and the `pictures` stage is `job.first_edition` only; so the cost
  bullet's "49, 50" is a manual compose and a scheduled compose records 3 spans; and
  `first_edition` is set only by `enqueue_compose`'s `onboarding` slot, a manual compose.
- `sed scripts/rederive.py` — paid: on a **clean** tree it also runs `tip_stamps.refresh`, i.e. the
  four stale walls are re-read by `rederive` itself; on a dirty tree it skips report and stamps.
- `make tip-audit ARGS=--require-tip` before the refresh — paid: 65/70, 5 red: the suite receipt is
  stale (read at `5624084ece9d`) and **all 4 walls are STALE** because the rebase moved their inputs
  (Makefile, harness/selftest.toml, docs/extension-seams.md, …) — the walls-refresh step is required.
- `grep -rn first-edition-performance-telemetry-design` — did not pay: no test pins that page's prose
  or size; its size is 8617 B after this pass, **over the ~8 KB read cut** (already 8538 B at
  `d46ef52a1`; the commit `dd69ccf10` that brought it to 8181 was undone by `cfef75d13`'s cost
  bullet). Left for the owner: trimming ~450 B or a TL;DR.

## 3. Decisions, and what decided them

- **Rebase, not stack.** The doc-derived lane is unlanded and has its own open blocker; stacking the
  telemetry chain on it would tangle two lanes' reviews. The §6 rows are re-derived by hand at this
  tip; when the doc-derived lane lands the rows disappear and its test stops checking them.
- **Conflicts resolved by re-deriving, not by picking a side.** `scripts/reachable_pins.json` and
  `scripts/tip_stamps.json` from rerere, then `scripts/rederive.py` at the tip (live 297 → 298, four
  walls re-read at this tree); each conflicted `evidence/projection/census.json` taken from the
  rebased base and rewritten by `evidence/projection/census.py` at that commit's tree.
- **Manual compose wording:** "a 15-source **manual** compose job — the only compose that refreshes
  — records 49, 50 for a first edition with `pictures`; a scheduled compose does not refresh and
  records only `compose`/`persist`/`job` = 3 spans". Reversibility: one sentence.
- **STATE count 125 → 124:** the drop-legacy-env commit deleted the `('TDT_PERFORMANCE_DIR',
  '/legacy/telemetry')` parametrized case; the 8-file owning command re-run here gives 124 passed,
  1 skipped (128 with `test_visibility_span_key.py`).

## 4. Dead ends, with their price

- **rerere in a worktree** stopped the rebase twice with `MERGE_RR.lock: File exists`: a stale lock
  in the shared git dir after the first conflict. Removed the lock and continued; the census
  resolution is regenerated, never trusted from rerere.
- **`git rebase --continue` after resolving census.json** answered "you have staged changes in your
  working tree" and left the pick uncommitted; `git commit -q -C <original>` then continue moved on.
  Price: two extra minutes on two commits.
- **first `make land-suite` at the rebased tip** (696.7 s): red — 2 failed / 1841 passed / 4 skipped.
  Neither red existed at `9b6d5adb5`'s green receipt (1843 passed) and `verify-changed` had been
  green: `test_check_sizes_write_tree` (the chain shrank config.py 398→341, telemetry.py 435→365,
  worker.py 665→559, lake.py 606→592 and added seven ≥50-line modules without recording them) and
  `test_concepts` (`docs/concepts.md`'s committed ledger stale against the rebased tree). Fixed by
  `check_sizes.py --write` scoped to the 36 changed code files (drops no <50 row, 20+/8- lines,
  PINNED_ROWS_50 / PINNED_WRITTEN_50 moved) and `concepts.py --write` (21+/13-). Price: a second
  11.4 min `make land-suite` — and the two edits moved `parameter-proofs` and `scenarios` inputs,
  so `rederive.py` re-read both (56.3 s + 5.2 s).

## 5. What I could not find

`evidence/suite_green.json` at `9b6d5adb5` names sha `5624084ece9d`, two commits before the tip —
no receipt for the merge tip itself, which is why the suite check reads stale until `make land-suite`
runs here. The live Postgres first-edition test stays skipped (no `TEST_DATABASE_URL`).

## 6. Where I waited

`make land-suite` (the 4th command of the landing floor) dominates the wall clock; the four stale
walls cost ~155 s in `rederive.py`. Everything else was seconds.

## 7. What I would delete, and what I would keep

Would delete: the hand-copied §6 consumer rows in `docs/projection-layer-design.md` (they are the
doc-derived lane's job, and this pass is the second time they drifted). Would keep: the census
owner's `git grep` consumer rule — it counted this lane's own worklog, so the drift is visible.

## 8. What I would tell the next lane, in three lines

- Rebase rewrites the shas inside `scripts/tip_stamps.json`, so every rebased chain is 4 walls
  STALE until `rederive.py` on a clean tree re-reads and signs them.
- `make tip-audit ARGS=--require-tip` needs `make land-suite`'s receipt committed **last**: the
  receipt digest covers `git ls-files -s` minus the receipt, so any content edit after it reds it.
- The census consumer counts include `evidence/worklogs/lanes/*.md` and `STATE.md`; re-run
  `evidence/projection/census.py` with your worklog tracked before quoting a row in the §6 doc.
- A rebase can red `make land-suite` on `size_budgets.json` and `docs/concepts.md` while
  `verify-changed` is green: run the two `--write` commands and re-read the walls they move.

## 9. Checks

All at this tree, base `9b6d5adb5`: `test_projection_census.py` 10 passed (2 failed / 8 passed at
`d46ef52a1`); the drop-legacy-env worklog's 8-file owning command 124 passed / 1 skipped; the
brief's 9-file set plus the census 138 passed / 1 skipped; `test_kit_receipts.py` 13 passed;
`test_parameter_guards.py` 2 passed; `test_view.py` 34 passed / 1 skipped (dirty-baseline skip),
and the review's timing flake `test_visibility_run_completion.py::test_ingest_publishes_a_pytest_interrupt_as_not_measured`
passed standalone in 0.10 s; `check_sizes --changed 9b6d5adb5` exit 0, 36 changed files, 0 over
budget, 1 over ceiling (recorded debt `harness/tests/test_visibility_lake.py` 1087 lines, unchanged
here); `static_delta --base 9b6d5adb5` PASS, 0 introduced, 0 pre-existing; `verify-changed
BASE=9b6d5adb5` green, 223 of 821 files selected, 2092 passed / 804 skipped / 0 failed in 306 s
(static 10.2 s); `rederive.py` every pin matches, walls re-read green (sabotage 43/43, parity 76
passed at `833f51433`; parameter-proofs 17/17, scenarios 49 at `0daeef342`); `make land-suite` at the
rebased tip first red 2 failed (`test_check_sizes_write_tree`, `test_concepts`) — fixed in
`0daeef342` — then **green: 1843 passed, 4 skipped in 683.0 s** at `4eac8ed9d`; re-taken at the final
tip after this state commit (the receipt is the tip; its digest, sha and seconds are in
`evidence/suite_green.json`); `make tip-audit ARGS=--require-tip` is the last LOG row — **66/66,
0 red, 0 of 4 walls STALE at this tip, tree clean** (65/66 before the receipt commit: the suite
check is the 66th; the 65/70 seen before `rederive` counted each stale wall's finding, 4 of them).

## 10. Tools I did not use, and why

- `make find`: `not_used` — the review JSON and the failing test named the files; `git grep` was direct.
- `make explain`: `not_used` — the red was a stale doc row with a printed diff, not a gate to explain.
- `make cost`: `not_used` — no unbounded loop; `land-suite` is the landing floor's own command.
- `make verdict`: `not_used` — the lane was green-base; the one red was named by the review.
- `make lanes`: `not_used` — a continuation lane in its own worktree; the chain was handed over.
