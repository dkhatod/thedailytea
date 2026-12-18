# land-q68 — landing `lane/land-train-pass2` onto `land/final5`

**Wall clock:** lane start ~10:22 (observed at the first rebase output), end at the merge commit.
**Commands:** the ordered log is the `## LOG` block below. **Guarded seconds:** owning tests 93 s
(14 files, 167 passed, 1 skipped), rederive walls 170 s, land-suite and land-check below.
**Tip at start:** `4be8047f5` **Tip at end:** merge commit on `land/final5`

## 1. Where I started, and why there

`git coworktree add -b lane/land-q68 /tmp/wt-lq68 origin/land/final5` at `4be8047f5`
(q66's merge of `lane/verify-changed-parallel`). Read the brief, `docs/harness/HEAD.md`,
`docs/harness/HOWTO-report.md`, `briefs/land-queue-67-land-suite-parallel.md`,
`reviews/land-train-pass2.json` (0 blockers, 4 one-off followups), `evidence/worklogs/lanes/
land-q66.md`. Skpped OptMem per the task.

**Already-landed check first:** `lane/land-train-pass2` @ `8b594c1a854` is NOT on
`origin/land/final5`: `git merge-base --is-ancestor 8b594c1a854 origin/land/final5` exits 1,
`git ls-tree -r origin/land/final5 | grep land_train` is empty, and the pass2 branch has 20
commits not reachable from final5 → the land is real work. `lane/land-train` @ `4084304d0` is
also not an ancestor. (q67's lesson applied: check before rebasing.)

## 2. The recon that paid, and the recon that did not

- `git show --stat` over the 20 pass2 commits named derived-only commits before rebasing; 8
  replayed empty after resolving to base and were dropped.
- `scripts/tests/test_projection_census.py` (3 s) named every §1/§2/§3/§6 drift at once, and
  `census.json` carries each orphan's `why`, `lines`, `targets`, `ir`, so §3 was regenerated
  from the census rather than hand-typed.
- `make tests FILES=…` on the owning set (93 s) named the four drifts that mattered:
  `explain_provenance.py` 707 > 700, `census.json`/pins, `test_check_sizes_write_tree` pins,
  and the view census byte baseline.
- Recon that did not pay: `check_sizes.py --write` with no paths rewrote 592 <50 rows (rule 4
  noise) and 345 missing >=50 rows; reverted and used filtered `--write` for only the two new
  files.

## 3. Decisions, and what decided them

- **Rebase:** `git rebase --onto 4be8047f5 c7178e1f5 lane/land-train-pass2` on `lane/land-q68`;
  12 commits kept, 8 derived-only dropped empty. `STATE.md` resolved to the lane's on replay,
  then this landing's page written at the tip. Derived conflicts (`census.json`, report page,
  `tip_stamps.json`, `suite_green.json`, `reachable_pins.json`, `size_budgets.json`,
  `test_check_sizes_write_tree.py`, `test_script_cli_imports.py`, `view.py`, projection doc)
  resolved to `--ours` and re-derived at the tip.
- **`scripts/explain_provenance.py` conflict: kept the lane's one-line `land-train` row, not the
  earlier detailed block.** q61's land-check/land-suite rows put the file at 699; the one-line
  row holds it at 700 (the ceiling), where my first resolution (detailed block) made 707 and
  redded `check_sizes --write` and `test_check_sizes_write_tree`.
- **`harness/harness.toml`: declared `evidence/projection/census_classes.py` as a data edge**
  (`glob` → `test_projection_census.py`, `test_primitive_duplication.py`,
  `test_named_paths.py`) instead of bumping `BLIND_PINNED` (18, may only shrink). That clears
  the one BASELINE RED sabotage guard (`test_no_new_blind_python_file_arrives_unpinned`)
  without a ceiling bump.
- **new budgets recorded with filtered `check_sizes --write`:** `scripts/land_train.py` 685,
  `scripts/tests/test_land_train_refusals.py` 149; both >=50 name sets re-pinned in
  `test_check_sizes_write_tree.py` (49 lines, one-line comment compression). `census.py` stays
  778 named debt (over its 700 ceiling at its recorded budget, not growth).
- **Projection doc §1/§2/§3/§6 re-quoted from `census.json`** at the rebased tip: 96 universe /
  88 orphans (23 view / 27 one-off / 38 different; 34 renderer + 54 printer), explain catalogue
  48/112/35/3/74/0, explain map `19 861 B` (view census baseline 19 861), consumers
  85+85+90+44=304 (tip-audit 15 test files). §3 tables regenerated from census rows.

## 4. Dead ends, with their price

- **First `check_sizes.py --write` (no paths)** rewrote 592 <50 rows (rule 4 noise) and added
  345 missing >=50 rows, none of it this lane's; reverted in one `git checkout` (~20 s).
- **First owning-test run** had 4 failures before derivation (2 projection census, view census
  bytes, test_check_sizes_write_tree guard on explain_provenance 707): all derived, fixed
  forward before the single suite.
- **First sabotage read** (via rederive) was 46/47 BITE, 1 BASELINE RED on the blind inventory
  for the new `census_classes.py`; declared the edge and re-read green.

## 5. What I could not find

No live GitHub Actions run: PR #129 check states are read via
`gh pr view 129 --json statusCheckRollup`, not reproduced locally. The `land_train` train itself
is exercised only by its unit tests + `--dry-run` (its own stated gap: no live end-to-end train).

## 6. Where I waited

- walls refresh through `scripts/rederive.py`: sabotage ~111 s, parameter-proofs ~46 s,
  scenarios ~5 s, parity ~8 s (170 s total).
- owning tests through `make tests FILES=…`: 14 files, 167 passed, 1 skipped, 93 s, peak
  448 MB.
- `make land-suite` once and `make land-check BASE=4be8047f5 LANE=land-train-pass2`.

## 7. What I would delete, and what I would keep

- **Delete**: derived-only lane commits that re-derive identically — 8 of 20 replayed empty
  and cost a conflict each.
- **Keep**: the census-driven §3 regeneration and the `explain_provenance` one-line row as the
  budget-preserving form.

## 8. What I would tell the next lane, in three lines

1. `lane/land-train-pass2` is on final5: the next landing uses the train —
   `make land-train LANES="<lane1> <lane2> …" BASE=<tip>` with `ARGS=--dry-run` first.
2. Adding a tracked worklog moves the census consumers (tip-audit/explain rows) and stales
   sabotage (`census.json` is a wall input): run `rederive.py` after the worklog commit and
   re-quote §6 if a consumer row moves, before the single `land-suite`.
3. `scripts/explain_provenance.py` is exactly 700/700 and `census.py` 778/778: any next edit
   needs a split or a budget row in the same commit.

## 9. Honest numbers

- Rebase: 20 lane commits -> 12 kept, 8 derived-only dropped empty; conflicts in 12 paths
  (1 kept-both `explain_provenance.py`, 1 kept-both `view.py` budget then re-derived, the rest
  derived to `--ours`).
- Owning tests: 14 files, 167 passed, 1 skipped, 0 failed, 93 s, peak 448 MB (evidenced:
  `make tests FILES=…` summary; the skip is test_view's clean-baseline skip while the receipt
  is stale).
- Derived at the rebased tip: census 96 universe (88 orphans: 34 renderer + 54 printer, 23/27/38),
  EXPECTED 173, reachable live 305, consumers 85|41|11|20|13, 85|30|7|23|25, 91|27|5|15|44,
  44|19|11|2|12 (sum 305), explain map 19 861 B (evidenced: rederive + census test).
- Walls: sabotage (see re-read below), parameter-proofs 17/17, scenarios 49, parity 76.
- Landing wall time from worktree add to merge: unevidenced (no clock read at start; derived
  from commit times ~10:22 → merge).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_used (the brief and review named every file and test)
- `make explain` — not_used (no red gate to explain; every red was named by its detector)
- `make cost` — not_used (the `make tests` line priced the cap; peak 448 MB vs 4000 MB cap)
- `make verdict` — not_run (landing gate is `land-check` + `tip-audit`)
- `make reds` — not_run (no unexplained red)
- `make lanes` — not_used (own worktree)
- `make verify-fast` / `make verify-full` — not_run (never in a lane; `land-suite` is the wide gate)

## LOG

```jsonl
{"t": "~10:22", "stamp": "derived", "why": "lane start"}
{"t": "~10:22", "stamp": "derived", "cmd": "git merge-base --is-ancestor 8b594c1a854 origin/land/final5", "exit": 1, "why": "already-landed check: not on final5"}
{"t": "~10:25", "stamp": "derived", "cmd": "git rebase --onto 4be8047f5 c7178e1f5 lane/land-q68", "exit": 0, "why": "20 commits -> 12 kept, 8 derived-only dropped empty"}
{"t": "~10:30", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census 96, EXPECTED 173, reachable 305; report/stamps deferred on dirty tree"}
{"t": "~10:33", "stamp": "observed", "cmd": "make tests FILES=\"<14 owning test files>\"", "exit": 1, "why": "4 derived reds: census doc, view census bytes, check_sizes pins, explain_provenance 707"}
{"t": "~10:40", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q", "exit": 0, "why": "10 passed after §1/§2/§3/§6 requote"}
{"t": "~10:43", "stamp": "observed", "cmd": "uv run python scripts/sabotage.py --strict-coverage", "exit": 2, "why": "46/47 BITE, 1 BASELINE RED: blind-inventory-unpinned-file census_classes.py"}
{"t": "~10:46", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_blind_inventory.py -q", "exit": 0, "why": "14 passed after the harness.toml data edge"}
{"t": "10:48", "stamp": "observed", "cmd": "make tests FILES=\"<14 owning test files>\"", "exit": 0, "why": "167 passed, 1 skipped, 93 s, peak 448 MB"}
```
