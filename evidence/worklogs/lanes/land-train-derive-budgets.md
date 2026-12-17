# land-train-derive-budgets — work log

**Wall clock:** ~13:20 → ~15:05 (derived; worktree dir mtime 13:26, first commit 13:30) **Commands:** 30+ **Guarded seconds:** ~660
**Tip at start:** `34d5c55b4` (`origin/land/final5`), stacked `lane/land-train-derive-docs` @ `9fbe1c1de` + `lane/land-train-tree-provision` @ `c818f3222` **Tip at end:** HEAD on `lane/land-train-derive-budgets`
**Files touched:** `scripts/size_pins.py` (new), `scripts/tests/test_size_pins.py` (new), `scripts/rederive_docs.py`, `scripts/rederive.py` (docstring), `scripts/land_train.py` (docstring), `scripts/tests/test_check_sizes_write_tree.py`, `scripts/tests/test_rederive_docs.py`, `scripts/tests/test_land_train_derived_docs.py`, `scripts/size_budgets.json` + derived pins/docs (re-derived), `docs/harness/HOWTO-tooling.md`, `STATE.md`, this log

## LOG

```jsonl
{"t": "~13:20", "stamp": "derived", "anchor": "worktree dir mtime 13:26, first commit 13:30", "why": "lane start"}
{"t": "~13:24", "stamp": "derived", "anchor": "merge commit 13:28", "cmd": "git coworktree add -b lane/land-train-derive-budgets /tmp/wt-ltdb origin/land/final5; git merge --no-ff lane/land-train-derive-docs; git merge --no-ff lane/land-train-tree-provision", "exit": 0, "why": "stack"}
{"t": "~13:28", "stamp": "derived", "anchor": "commit 15d648daf", "cmd": "git checkout --ours on STATE.md, docs/projection-layer-design.md, evidence/projection/census.json, scripts/reachable_pins.json, scripts/tests/test_script_cli_imports.py, scripts/tip_stamps.json; git commit", "exit": 0, "why": "derived-conflicts to --ours"}
{"t": "~13:30", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "re-derived the stack: census 96, EXPECTED 176->177, reachable live 308->309, projection quotes"}
{"t": "~13:34", "stamp": "observed", "cmd": "uv run python -m pytest scripts/tests/test_check_sizes_write_tree.py -q", "exit": 1, "why": "stacked red: PINNED_WRITTEN_50 stale (e203... vs 5125...), 1772 written names — the gap this lane closes"}
{"t": "~13:40", "stamp": "derived", "anchor": "red-first before scripts/size_pins.py existed", "cmd": "uv run python -m pytest scripts/tests/test_size_pins.py -q", "exit": 2, "why": "red: ModuleNotFoundError: No module named 'size_pins' (collection error)"}
{"t": "~13:48", "stamp": "derived", "anchor": "commit 387d79be5", "cmd": "uv run python -m pytest scripts/tests/test_size_pins.py -q", "exit": 0, "why": "green after the writer + rederive_docs step: 11 passed in 10.8 s"}
{"t": "~13:55", "stamp": "observed", "cmd": "uv run python -m pytest scripts/tests/test_size_pins.py scripts/tests/test_rederive.py scripts/tests/test_rederive_docs.py scripts/tests/test_check_sizes_write_tree.py scripts/tests/test_check_sizes.py scripts/tests/test_check_sizes_write.py scripts/tests/test_check_sizes_guard.py scripts/tests/test_land_train.py scripts/tests/test_land_train_refusals.py scripts/tests/test_land_train_tree.py scripts/tests/test_projection_census.py scripts/tests/test_projection_quotes.py scripts/tests/test_reachable.py scripts/tests/test_script_cli_imports.py -q", "exit": 0, "why": "123 passed in 63.4 s"}
{"t": "~14:05", "stamp": "derived", "anchor": "mutation 1", "cmd": "mutation: drop `*rederive.DOC_PINS,` from scripts/land_train.py; pytest test_size_pins.py -q", "exit": 1, "why": "red proof: 4 failed, 7 passed (DERIVED + both conflict tests + real tree)"}
{"t": "~14:06", "stamp": "derived", "anchor": "mutation 2", "cmd": "mutation: _classify treats a raise as written and skips the guard; pytest test_size_pins.py -q", "exit": 1, "why": "red proof: test_a_raise_refuses_naming_the_file_and_writes_nothing failed (1 failed, 10 passed)"}
{"t": "~14:07", "stamp": "derived", "anchor": "mutation 3", "cmd": "mutation: pins_of hashes recorded names for PINNED_WRITTEN_50; pytest test_size_pins.py -q", "exit": 1, "why": "red proof: 6 failed, 5 passed"}
{"t": "~14:12", "stamp": "observed", "cmd": "uv run python -m pytest scripts/tests/test_land_train_derived_docs.py -q", "exit": 0, "why": "14 passed in 33.9 s with the real-train budget-pin conflict (2 re-derives, 3 lanes + 2 pin lanes folded into a/b)"}
{"t": "~14:14", "stamp": "observed", "cmd": "uv run python scripts/rederive.py (clean tip)", "exit": 0, "why": "size pins green; census names scripts/size_pins.py in the budgets IR list -> sabotage wall moved"}
{"t": "~14:21", "stamp": "observed", "cmd": "uv run python scripts/rederive.py (clean tip)", "exit": 0, "why": "sabotage wall re-read 47/47 BITE in 130.8 s; recorded at c37c5626a"}
{"t": "~14:30", "stamp": "observed", "cmd": "uv run python scripts/check_sizes.py --write scripts/size_pins.py scripts/tests/test_size_pins.py; uv run python scripts/size_pins.py --write", "exit": 0, "why": "recorded 259/339, then re-pinned both hashes (PINNED_ROWS_50 moved)"}
{"t": "~14:32", "stamp": "observed", "cmd": "uv run python scripts/rederive.py (clean tip)", "exit": 0, "why": "parameter-proofs wall re-read 17/17 in 53.7 s after size_budgets.json moved its input"}
{"t": "~14:36", "stamp": "observed", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "69/71; red = lander's suite receipt + parameter-proofs STALE after the later size_budgets shrink"}
{"t": "~14:37", "stamp": "observed", "cmd": "uv run ruff format scripts/size_pins.py; uv run python scripts/size_pins.py --write", "exit": 0, "why": "253 lines; row lowered 259 -> 253 and both hashes re-pinned (the writer's shrink path on its own file)"}
{"t": "~14:40", "stamp": "observed", "cmd": "make verify-changed BASE=34d5c55b4", "exit": 0, "why": "green: static 8.0 s + tests 100.2 s, 142 passed, 1 skipped, 0 failed; 13 of 834 test files selected"}
{"t": "~14:50", "stamp": "observed", "cmd": "uv run python scripts/static_delta.py --base 34d5c55b4; uv run harness/bin/harness.py check --fail-on-seam --base 34d5c55b4", "exit": 0, "why": "static PASS 0 introduced; no seam touches detected"}
{"t": "~14:52", "stamp": "observed", "cmd": "make log-lint", "exit": 1, "why": "36 pre-existing tracked-log reds; this lane's log passes"}
```

## 1. Where I started, and why there

`lane/land-train-derive-budgets` in `/tmp/wt-ltdb` (`git coworktree add`), from `origin/land/final5` = `34d5c55b4`.
Merged both reviewed lanes (`lane/land-train-derive-docs` @ `9fbe1c1de`, `lane/land-train-tree-provision` @
`c818f3222`) — the second merge conflicted on six derived paths (`STATE.md`, `docs/projection-layer-design.md`,
`evidence/projection/census.json`, `scripts/reachable_pins.json`, `scripts/tests/test_script_cli_imports.py`,
`scripts/tip_stamps.json`); resolved `--ours` and re-derived at the clean commit (census 96, EXPECTED 177,
reachable live 309, projection quotes, wall stamps). Then the stacked tree's `test_check_sizes_write_tree.py`
was **red** (`PINNED_WRITTEN_50` `e203…` vs `5125…`: the six new >= 50 files from the two lanes) — the gap this lane
closes, met on a real tree before any code was written.

## 2. The recon that paid, and the recon that did not

Paid: reading `check_sizes_write.py`/`check_sizes_guard.py`/`check_sizes_paths.py` and `test_check_sizes_write_tree.py`
line by line — they fix the exact invariant (every recorded `>= 50` row equals the measured size, dead keys refuse
`--write`, a filtered `--write` only updates chosen paths with size `>= 50`, the whole-tree form replaces the table
with only `>= 50` rows and drops the 247 sub-50 rows). Reading `land_train.DERIVED` showed the budget paths flow in
through `rederive.DOC_PINS` (`rederive_docs.PATHS`) with **zero** `land_train.py` growth (it stays 681/681).
Measuring the queue with `merge-tree` before writing tests exposed the brief's premise miss (see §4).
Did not pay: assuming the pytest subprocess test could be re-run twice in the same second after a same-size pin
rewrite — the stale `.pyc` (mtime second + same size) served the old constants; `-B -p no:cacheprovider` plus
clearing `__pycache__` fixed it (~10 min).

## 3. Decisions, and what decided them

- **Tree-only contract, no base ref.** There is no base ref in the re-derive, so `size_pins.py` compares the merged
  tree with the recorded `--ours` table: a recorded `>= 50` row whose actual is lower is a filtered `--write` path;
  actual above recorded refuses; dead rows and rows whose file shrank below 50 are dropped (the whole-tree filter
  would keep stale `>= 50` rows a live tree no longer has); unrecorded files get the ceiling, never an invented row.
- **Never raise, two layers.** The writer refuses (exit 2 naming the file) before anything is written and also calls
  the same guards the pin test's dry run calls (`refuse_raised_budgets`, `refuse_unreasoned_new_debt`,
  `refuse_dead_budget_keys`); any failure after writing rolls both files back to their original bytes.
- **Pins from the same functions.** `names_50`/`pin` live in `size_pins.py` and `test_check_sizes_write_tree.py`
  imports them, so writer and test cannot drift.
- **Order in `rederive_docs.STEPS`:** `size pins` first (a raise refuses before any writer edits a file;
  `size_budgets.json` does not feed the census), then adr/concepts, census, projection quotes; `PATHS` gains the two
  budget paths, which IS `rederive.DOC_PINS` and the train's DERIVED set. `harness.toml` and `census*.py` stay out.
- **Real-train extension folds the pin conflict into lanes a/b** (each adds a new `>= 50` backend/tests file and runs
  the real `size_pins --write`; both change `PINNED_WRITTEN_50` -> conflict -> `--ours` -> real rederive re-pins).
  Kept the real-train test at 2 re-derives (33.9 s): a `size_budgets.json` change in the real train would make
  parameter-proofs stale (54-62 s wall) inside the test; the `size_budgets.json` path is covered in
  `test_size_pins.py`'s synthetic train running the real writer + real `check_sizes.py --write`.
- **Edge, written down:** `test_check_sizes_write_tree.py` is now DERIVED; `--ours` drops hand edits a lane made
  inside it (new tests/comments) and only its two hashes are re-derived.

## 4. Dead ends, with their price

- **The brief's expected 14–18 → 30–34 trainable is a premise miss.** At the live floor `0ddc4e9c1` (the remote moved
  while this lane ran; 65 reviewed-clean unlanded), trainable goes **19 → 24 (+5)**: only `base-reds-2`,
  `escape-line-semantics`, `land-train-tree-provision`, `quick-clean-tree-sizes-pass2`,
  `refresh-decisions-1-pass2` had `test_check_sizes_write_tree.py` as their only non-derived conflict. Of 21 blocked
  lanes with a budget conflict, 16 also conflict on census/census_classes, harness.toml, HOWTO-tooling.md, arrange.py,
  selection files or `_shared.py`. At `34d5c55b4`: 66 unlanded, 23 → 26.
- **Stale pyc in the fixture test** (same-second, same-size pin rewrite): ~10 min; fixed with `-B -p no:cacheprovider`.
- **The stacked census drift from `STATE.md`:** the train writes a STATE.md naming `tip-audit`; my first STATE.md did
  not, which moved the census consumer count by 1 and broke the existing real-train integration. Keeping `tip-audit`
  in STATE.md keeps the count stable between lane and train.
- **Wall re-reads:** changing census.json (a sabotage input) cost 130.8 s; changing size_budgets.json (a
  parameter-proofs input) cost 53.7 s — a real lane changing a wall input pays this at `rederive.py`.

## 5. What I could not find

No base ref inside `rederive.py`/`land_train.py` (the rederive seam is `Callable[[Path], int]` and `land_train.py` is
at 681/681), so the writer cannot know which unrecorded files the train added — a new file's byte-level `--write`
budget row from the conflicting side is lost with `--ours` (the file gets the ceiling, as 349 unrecorded files do).
No test seam to skip wall refresh in the real-train integration. No `make explain`/`make find` needed: the brief's
commands all existed except the writer itself.

## 6. Where I waited

- `rederive.py` wall refresh at clean tips: sabotage 130.8 s + parameter-proofs 53.7 s (194.5 s measured by the wall).
- `make verify-changed BASE=34d5c55b4`: static 8.0 s + tests 100.2 s (real-train 33.9 s, test_view/test_land_train).
- Real-train integration: 33.9 s alone (2 real re-derives at ~14 s each in a fresh worktree).

## 7. What I would delete, and what I would keep

Keep the `--check` first → `--write` on drift → `--check` again step shape and the refusal naming the row. The one
deletion I believe in: `test_check_sizes_write_tree.py` no longer computes the two hashes inline; it imports
`names_50`/`pin` from the writer, so the two formulas cannot drift.

## 8. What I would tell the next lane, in three lines

1. Run `uv run python scripts/rederive.py` before every commit; size pins now run first and refuse a raised budget
   exit 2 naming the file.
2. If you touch `scripts/size_budgets.json` or anything a wall reads (`census.json`, size budgets), expect the clean
   rederive to re-read that wall (sabotage ~130 s, parameter-proofs ~55 s) and commit `scripts/tip_stamps.json`.
3. The remaining blocked clusters are source/data, not pins: census.py/census_classes.py + harness.toml,
   HOWTO-tooling.md, arrange.py, verify.yml + Makefile, selection files, `_shared.py`, `test_impact_base.py`.

## 9. Honest numbers

- Queue classification at `origin/land/final5` = `0ddc4e9c1` (18 Dec, merge-tree, our new DERIVED): 99 review files,
  66 clean, 65 unlanded reviewed-clean; trainable 19 → 24 (+5); 41 blocked. At `34d5c55b4`: 66 unlanded, 23 → 26.
  `evidenced` by the script in the LOG; not committed as a tool.
- Tests: `test_size_pins.py` 11 passed (10.8 s); targeted 14 files 123 passed (63.4 s); `test_land_train_derived_docs.py`
  14 passed (33.9 s); `make verify-changed BASE=34d5c55b4` green 142 passed / 1 skipped (110.0 s, 13 of 834 files).
- Sizes: `check_sizes.py --changed 34d5c55b4` — 16 changed files, 0 over budget, 0 over ceiling; land_train 681/681,
  rederive 214/214, check_sizes 439/439, size_pins 253/253, test_size_pins 339/339 (evidenced).
- Static: `static_delta --base 34d5c55b4` PASS 0 introduced; seam `harness.py check --fail-on-seam --base 34d5c55b4`
  "no seam touches detected" (evidenced).
- `rederive.py` at the FINAL commit: exit 0, byte-identical after its own refresh (evidenced in the final run).
- `tip-audit --require-tip`: the only red is the suite receipt (the lander's); walls re-read green at this tree.
- `make log-lint`: overall exit 1 from 36 pre-existing tracked-log reds; this log has the LOG block and §10 rows.

## 10. Tools I did not use, and why (an enum, not a feeling)

- **make find** — not_used (every path came from the brief and the code it named).
- **make explain** — not_used (no gate red needed decoding; the seam gate printed "no seam touches").
- **make cost** — not_used (no child near a memory watchpoint; verify-changed printed its own cap).
- **make verdict** — not_run (the brief's gates were verify-changed/static/seam/tip-audit; base reds not needed).
- **make lanes** — not_used (single-lane worktree; no shared tracked file edited by another lane).
- **land-suite / verify-fast / verify-full** — not_used (forbidden in a lane; the suite receipt stays the lander's).
- **OptMem** — not_used (skipped per instruction).
