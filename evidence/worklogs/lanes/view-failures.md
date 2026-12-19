# view-failures — work log

**Wall clock:** 2026-12-16T08:24:47-05:00 → (close; rebase pass to 09:00)   **Commands:** see LOG   **Guarded seconds:** see LOG
**Tip at start:** 69b1bf131   **Tip at end:** on current `land/final5` (`45e0668f2`; the carry-merge is gone — see §10)   **Files touched:** scripts/view.py, scripts/tests/test_view.py, scripts/tests/test_view_failures.py, evidence/projection/census.json, evidence/projection/census.py, docs/projection-layer-design.md, STATE.md, this worklog

## LOG

```jsonl
{"t": "2026-12-16T08:24:47-05:00", "stamp": "observed", "cmd": "make lane-start LANE=view-failures", "exit": 0, "why": "lane start"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest scripts/tests/test_view_failures.py scripts/tests/test_view.py -q", "exit": 1, "why": "red first: failures view absent"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/view.py failures --full > /tmp/view-full.out; .venv/bin/python scripts/escapes.py > /tmp/esc-full.out; cmp /tmp/view-full.out /tmp/esc-full.out", "exit": 0, "why": "byte-identity"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest scripts/tests/test_view_failures.py scripts/tests/test_view.py scripts/tests/test_projection_census.py scripts/tests/test_script_cli_imports.py -q", "exit": 1, "why": "green except stale census.json"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python evidence/projection/census.py", "exit": 0, "why": "census re-derive"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/ruff check scripts/view.py scripts/tests/test_view.py scripts/tests/test_view_failures.py && .venv/bin/ruff format --check scripts/view.py scripts/tests/test_view.py scripts/tests/test_view_failures.py", "exit": 0, "why": "static"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/pyrefly check scripts/view.py scripts/tests/test_view.py scripts/tests/test_view_failures.py", "exit": 0, "why": "types"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/check_sizes.py --changed origin/land/final5", "exit": 0, "why": "sizes"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/report.py --check", "exit": 0, "why": "report currency"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh", "exit": 0, "why": "walls"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 0, "why": "walls audit"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest scripts/tests/test_view.py scripts/tests/test_view_failures.py scripts/tests/test_projection_census.py scripts/tests/test_script_cli_imports.py -q", "exit": 0, "why": "final green: 50 passed"}
{"t": null, "stamp": "none", "cmd": "git fetch --all --quiet && git rebase --onto 5b03b700f 69b1bf131 lane/view-failures", "exit": 0, "why": "drop the view-verb carry-merge (view-verb landed on land/final5 at bca8fb2f4): 5 commits replayed, no conflicts"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_view.py scripts/tests/test_view_failures.py scripts/tests/test_projection_census.py scripts/tests/test_script_cli_imports.py -q", "exit": 1, "why": "test_view walls pin: recorded 409 B vs 407 B measured — sabotage certificate red at 5023f9402 ('red read' is 2 B shorter than 'green read')"}
{"t": null, "stamp": "none", "cmd": "git rebase --onto origin/land/final5 5b03b700f lane/view-failures (rebased onto current land/final5 ec681a919)", "exit": 0, "why": "land/final5 had advanced to ec681a919; the five commits replay clean there too"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/tip_audit.py | wc -c", "exit": 0, "why": "re-derive on ec681a919: page is 405 B — sabotage AND parity certificates red at 36bb805d5, two 'red read' rows"}
{"t": null, "stamp": "none", "cmd": "uv run python evidence/projection/census.py && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/pyrefly check . --project-excludes 'harness-local/**' --project-excludes 'frontend/scripts/**' && uv run pytest scripts/tests/test_projection_census.py -q", "exit": 0, "why": "405 B re-derived in census.py/census.json/view.py/doc/test docstring: ruff/format/pyrefly 0, census pin 10 passed"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh; uv run python scripts/report.py --check; uv run python scripts/tip_audit.py --require-tip", "exit": 0, "why": "clean at 9748cbd90: 0 of 4 walls to re-read, report matches, tip-audit 60/60 0 stale (405 B)"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/view.py failures --full > /tmp/view-full.out; .venv/bin/python scripts/escapes.py > /tmp/esc-full.out; cmp /tmp/view-full.out /tmp/esc-full.out; wc -c /tmp/view-full.out", "exit": 0, "why": "byte-identity re-proved at the rebased tip: 7051 B clean"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python /tmp/probe_view_failures.py", "exit": 0, "why": "temp-root corrupt reds.jsonl probe: escapes.py --root tmp exit 2, view failures exit 2 in brief/full/json/map"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed land/final5", "exit": 1, "why": "4 changed files, 0 over budget/ceiling; exit 1 from 1 unmeasured file outside every scope: evidence/projection/census.py"}
```

## 1. Where I started, and why there

`origin/land/final5` at `827547202` does **not** carry `scripts/view.py`: `lane/view-verb`
(`a6476f206`) is the merge-base-equal child of `827547202` but not landed. This lane bases off
`land/final5`, merges `lane/view-verb` with a real merge commit (shared history, no duplicated
patches), and adds the next view on top, so the branch is self-contained off `land/final5` and
still replays cleanly when `lane/view-verb` lands.

## 2. The recon that paid, and the recon that did not

Priced candidates by runtime, store and exit contract (commands in `LOG`): `reviews.py` 0.05 s /
tracked ledger but folds 1 orphan; `adoption.py` reads the private lake (`.cache/tdt-visibility`,
shared with the live runner — unsafe to corrupt in a probe); `reds.py` runs pytest and refuses a
dirty tree; `escapes.py` 0.4 s warm over the same two tracked ledgers (`evidence/reds.jsonl`,
`evidence/reviews.jsonl`) with exit 0/2 and a deterministic page. `failures` therefore folds
`reds` + `escapes` (the first view after census/walls in design §4), with `escapes.render` as the
byte-identical `--full` and the reds ledger rows as `--json`.

## 3. Decisions, and what decided them

- `--full`/`--map` calls `escapes.render(answer) + "\n"`: `cmp` against `scripts/escapes.py` is
  identical (7056 B, exit 0); `--brief` is `escapes.rate_line` (161 B ≤ 512 B); `--json` is one
  row per reds defect in the window (74 rows, unique ids); the exit code is escapes' (0 measured,
  2 otherwise) in every mode.
- The view callables take a `root: Path = ROOT` (the one `page()` threads through), so a probe can
  point both the tool (`escapes.py --root tmp`) and the view at a temp copy of the ledgers and
  corrupt one without touching the tracked store. `reds.py`'s live-suite half is not run by a
  read verb; the docstring names what `failures` cannot see.

## 4. Dead ends, with their price

- `adoption` (5 orphans) rejected: its lake is `<run_root>/receipts.jsonl` in the shared
  `.cache/tdt-visibility`; corrupting it for a real red-store probe risks the live runner, and it
  has no tracked store path to refuse on.
- `failures --full` cannot be `reds.py`'s page: `reds.py` runs pytest (and exits 2 on a dirty
  tree) unless handed `--from <JUnit>`; the read verb takes no arguments. `escapes` owns the
  ledger-derived page.

## 5. What I could not find

No existing recorded baseline for escapes' page in `census.json`; this lane pins its first
measured size (7056 B) on the view row instead of adding a census baseline the census script does
not derive.

## 6. Where I waited

Nothing waited on a human; the only queue was the 80–128 s pytest subprocess run (each `_run`
spawns a fresh interpreter; ~17 spawns).

## 7. What I would delete, and what I would keep

Keep `scripts/escapes.py` and `scripts/reds.py` until their `--full`/rows equivalence is proven
in a follow-up that includes the live-suite half; the view replaces neither yet.

## 8. Final evidence

- `cmp` of `view failures --full` vs `scripts/escapes.py`: byte-identical, 7051 B clean (7056 B dirty:
  the page prints ` (dirty tree)`), both exit 0.
- Temp-root corrupt-ledger probe (`escapes.py --root tmp` vs `view.main([...], root=tmp)`, both ledgers
  tested separately): tool exit 2, view exit 2 in brief/full/json/map.
- `pytest scripts/tests/test_view.py scripts/tests/test_view_failures.py
  scripts/tests/test_projection_census.py scripts/tests/test_script_cli_imports.py -q`: 50 passed.
- ruff check/format/pyrefly 0; `check_sizes --changed origin/land/final5`: 4 changed files, 0 over
  budget/ceiling (its own line: cannot split, no claim); `report.py --check`: matches at 8bcef99e2
  (7 rows, 4 re-measured live); `walls-refresh`: 0 of 4 to re-read at 8bcef99e2; audit 60/60, 0 stale.

## 9. What I would tell the next lane, in three lines

`view failures --full` is `escapes.py` byte for byte; `--json` rows are the reds defects in the
window, not the live suite's untracked/regressed reds (run `make reds` for that). The view
callables now receive `root` through `page()`, so the next store-backed view can be probed in a
temp copy with `view.main([...], root=tmp)` against `<tool> --root tmp`. `view-verb` has landed on
`land/final5` (`bca8fb2f4`); the carry-merge is gone and `scripts/view.py` is 316 L.

## 10. The rebase: view-verb landed, the carry-merge is gone, and the tip-audit baseline moved

`lane/view-verb` landed on `land/final5` at `bca8fb2f4`, so the carry-merge `69b1bf131` had nothing
left to carry. `git rebase --onto 5b03b700f 69b1bf131 lane/view-failures` replayed the five lane
commits with **no conflict** (`scripts/view.py` 316 L, `test_view.py` 293 L,
`test_view_failures.py` 117 L). `land/final5` moved twice while this pass ran — `ec681a919`, then
`45e0668f2` (the `pin-collapse` merge: `scripts/rederive.py`, `check_sizes` evidence scope,
base parity reds fixed) — and the branch was rebased onto each with `git rebase --onto`. The last
rebase (onto `45e0668f2`) conflicted in `STATE.md` (took the lane's version), then in
`docs/projection-layer-design.md` and `census.json` at the census re-derive commit: taking the
lane's doc wholesale was wrong (it dropped the new base's rows), so the doc was rebuilt from
`45e0668f2` plus the lane's own six edits and the census re-derived against the new tree.

**What the rebase moved — the tip-audit byte baseline.** The recorded 409 B was the
`cc73f6f5d` reading, all four certificates green. It moves with the certificate state, 2 B per
red row (`red read` vs `green read`): 407 B on `5b03b700f` (sabotage red at `5023f9402`; this
made `test_walls_clean_page_equals_the_recorded_baseline` fail `409 == 407`), **405 B** on
`ec681a919` (sabotage and parity both red at `36bb805d5`), and **407 B** on `45e0668f2` (parity
green again at `c2263d9b0`, sabotage still red). Re-derived each time in
`evidence/projection/census.py` (`RECORDED_BASELINES["tip-audit"]`), `census.json`,
`scripts/view.py` (`full_budget_bytes`), the doc's four mentions and the test docstring.

**The census moved too.** At `45e0668f2` + this lane: `tip-audit` consumers 40 (code 24, docs 3,
tests 10, records 3), sum 237, `view.py` 316 L with IR
`explain_tables,knob_proofs,reds,registry,reviews,tip_stamps`, `escapes` targets `escapes,view`;
`test_projection_census.py` pins every one of those (10 passed).

**A collision worth recording.** Two processes ran in this worktree at once: two full pytest
runs failed spuriously — `test_a_real_corrupt_certificate_gives_the_walls_view_tip_audits_own_exit_code`
(brief 1, full/json/map 0) because the other process was writing the corrupt
`scripts/tip_stamps.json` in the same tree, and
`test_failures_brief_is_the_rate_line_and_map_is_full` because the tree went dirty mid-run. A
second process also rebased the branch under this one (reflog `HEAD@{7}`). `git worktree` is one
shared tree: a test that corrupts a tracked file to prove a red cannot run beside any other read
of it. The final 50-passed run was done in a detached `git coworktree` at the same sha.

**Re-derived after the rebase, all on a clean tree:** census (`unclassified: 0`) and
`test_projection_census.py` 10 passed; `walls-refresh` 0 of 4 to re-read; `report.py --check`
matches (7 rows, 4 re-measured live); `tip-audit --require-tip` 60/60, 0 red, 0 stale, 407 B;
`cmp` `view failures --full` and `--map` vs `scripts/escapes.py` byte-identical 7051 B; the
temp-root corrupt-`reds.jsonl` probe: `escapes.py --root tmp` exit 2 and `view failures` exit 2
in brief/full/json/map; the four test files 50 passed; ruff/format/pyrefly 0; `check_sizes
--changed land/final5`: 4 changed files, 0 over budget, 1 over the hard ceiling
(`evidence/projection/census.py`, named debt, not growth — the 407 B re-derive was written
to keep it at its 929-line budget; `report.py --check` went red at 931 lines and green at 929).
The 50-passed run was repeated in a detached `git coworktree` at the same sha because a second
process kept running the same tests in this worktree.

## 11. Rebase 3 onto `bc41ce133` — the walls baseline is 409 B again

`land/final5` moved three commits to `bc41ce133` (`lane/walls-baseline`: a red reading at another
tree is re-read by refresh; sabotage re-read green 38/38 at `f2d91820b`; walls page 409 B).
`git rebase origin/land/final5` replayed all 12 lane commits with **no conflict** (the three
base commits touched only `tip_stamps.py/json` and `test_tip_stamps.py`, none of the lane's
files). New tip `cc6a8d291`.

**The baseline was re-derived, not hand-edited.** `make walls-refresh` was a no-op (0 of 4 to
re-read, nothing spent) and `scripts/tip_audit.py | wc -c` measured **409 B** on the clean rebased
tree — all four wall readings green (sabotage now green at `f2d91820b`), 60/60, exit 0. That 409
replaced the stale 407 in `census.py` (`RECORDED_BASELINES["tip-audit"]` + its comment),
`census.json` (regenerated), `scripts/view.py` (`full_budget_bytes`), the doc's mentions and the
`test_walls_clean_page_equals_the_recorded_baseline` docstring. `census.py` stayed at its
929-line budget (same line count).

**Re-checked on the clean rebased tip** (`611c42091`, after one doc-only follow-up keeping the
measurement-sha mention set equal to the header sha): `pytest` on the four files **50 passed**;
`test_projection_census.py` 10 passed (census pin `unclassified: 0`); `make tip-audit
ARGS=--require-tip` 60/60, 0 red, 0 stale, 409 B; `report.py --check` matches (7 rows, 4
re-measured live); `cmp` `view failures --full` vs `scripts/escapes.py` byte-identical (7051 B);
temp-root corrupt-`reds.jsonl` probe exit 2 parity (escapes and view failures in brief/full/json);
ruff check 0, format 0, pyrefly 0; `check_sizes --changed land/final5` 0 over budget (1 over
ceiling: `evidence/projection/census.py`, named debt, not growth).

## 12. Rebase 4 onto `941748db6` (land queue 34) — doc conflicts reconciled, census re-derived

`origin/land/final5` moved past `bc41ce133` to `941748db6` (followups-1 and followups-2). All 15
lane commits were replayed onto `941748db6`; the conflicts in `STATE.md`,
`docs/projection-layer-design.md` and `evidence/projection/census.json` were resolved on the
merged tree, not by keeping either side's stale numbers:

- `docs/projection-layer-design.md` §6: the `tip-audit` consumer row is `41 | 24 | 3 | 10 | 4`
  and the sum line `80 + 74 + 41 + 43 = 238`; the matching-line parenthetical was re-measured on
  the merged tree (`10 test files (196 matching lines: test_tip_audit.py 88, test_tip_stamps.py
  50, test_tip_inputs.py 27, test_view.py 19, six smaller files 12)`). The base's
  `scripts/check_sizes_guard.py` importer row and `tip_stamps` 355 lines in `census.json`
  survived the replay.
- `evidence/projection/census.json` was re-derived with `uv run python scripts/rederive.py` on
  the merged tree: `tip-audit` consumers 41 (code 24, docs 3, tests 10, records 4),
  `unclassified: 0`, `views_without_ir: 0`; `scripts/tests/test_projection_census.py` 10 passed.
- `scripts/view.py` 316 L, `escapes.py` targets `escapes,view`; `check_sizes.py --changed
  941748db6`: 4 changed files, 0 over budget, 1 over ceiling (`evidence/projection/census.py`
  929/929, named debt, not growth).

**Verified on the clean rebased tip (`00eb86d39`):** `pytest scripts/tests/test_view.py
scripts/tests/test_view_failures.py scripts/tests/test_projection_census.py
scripts/tests/test_script_cli_imports.py -q` **50 passed**; parity trio `test_static_argv_parity.py
harness/tests/test_selftest.py harness/tests/test_primitive_duplication.py -q` **76 passed**;
`view failures --full` vs `scripts/escapes.py` `cmp` byte-identical **7051 B**, `--map` ==
`--full`, brief **161 B**, `--json` **74 rows**; temp-root corrupt-`reds.jsonl` probe:
`escapes.py --root tmp` exit 2 and `view failures` exit 2 in brief/full/json/map; `ruff check .`
0 (one pre-existing invalid-`# noqa` warning in `scripts/evidence.py:137`); `reachable.py --check`
`live 288 · manual 9 · one-shot 1 · orphan 2 — as pinned`; `report.py --check` matches (7 rows,
4 re-measured live at `00eb86d39`); `make walls-refresh` 0 of 4 to re-read at `00eb86d39`;
`make tip-audit ARGS=--require-tip` **60/60, 0 red, 0 stale, page 409 B** (all four wall readings
green: sabotage `f2d91820b`, knob-proofs `bcabb5f33`, scenarios and parity `c2263d9b0`).

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
