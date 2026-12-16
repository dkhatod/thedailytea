# telemetry-chain-pass2 — work log

**Wall clock:** 2026-12-16T17:23:01-05:00 → see the receipt commit (~50 min)   **Commands:** 20+   **Guarded seconds:** 0 (no `memguard`-wrapped run; `land-suite` is the lander's and is recorded in its receipt)
**Tip at start:** `d46ef52a1` (rebased onto `origin/land/final5` `9b6d5adb5`)   **Tip at end:** see `git log -1`   **Files touched:** 8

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
  bullet's "49, 50" is a manual compose and a scheduled compose records 3 spans (4 with pictures).
- `sed scripts/rederive.py` — paid: on a **clean** tree it also runs `tip_stamps.refresh`, i.e. the
  four stale walls are re-read by `rederive` itself; on a dirty tree it skips report and stamps.
- `make tip-audit ARGS=--require-tip` before the refresh — paid: 65/70, 5 red: the suite receipt is
  stale (read at `5624084ece9d`) and **all 4 walls are STALE** because the rebase moved their inputs
  (Makefile, harness/selftest.toml, docs/extension-seams.md, …) — the walls-refresh step is required.
- `grep -rn first-edition-performance-telemetry-design` — did not pay: no test pins that page's prose
  or size; its size is 8636 B after this pass, **over the ~8 KB read cut** (already 8538 B at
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
  records only `compose`/`persist`/`job` = 3 spans, 4 with `pictures`". Reversibility: one sentence.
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

## 9. Checks

See STATE.md and the final report; the receipt commit is `evidence/suite_green.json` at this tree.

## 10. Tools I did not use, and why

- `make find`: `not_used` — the review JSON and the failing test named the files; `git grep` was direct.
- `make explain`: `not_used` — the red was a stale doc row with a printed diff, not a gate to explain.
- `make cost`: `not_used` — no unbounded loop; `land-suite` is the landing floor's own command.
- `make verdict`: `not_used` — the lane was green-base; the one red was named by the review.
- `make lanes`: `not_used` — a continuation lane in its own worktree; the chain was handed over.
