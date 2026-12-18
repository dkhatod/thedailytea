# repo-hygiene — work log

## LOG

```jsonl
{"t": "2026-12-16T20:22:00-05:00", "stamp": "observed", "why": "lane start", "note": "brief path /tmp/wt-rh was occupied by lane/reachable; why trimmed to the exact lane start row by ci-green-after-land76-1"}
{"t": "2026-12-16T20:33:41-05:00", "stamp": "observed", "cmd": "git worktree list | wc -l", "exit": 0, "why": "647 worktrees, 197 detached, 232 merged"}
{"t": "2026-12-16T20:41:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/worktree_prune.py --apply", "exit": null, "why": "background one-off; 30 min cap killed it after 196 of 208 removals"}
{"t": "2026-12-16T21:21:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/worktree_prune.py --apply", "exit": 0, "why": "remaining 12 removed; 0 failed; 440 worktrees left"}
{"t": "2026-12-16T21:27:00-05:00", "stamp": "observed", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "65/66; 0 of 4 walls stale; only suite green stale (land-suite is the lander's receipt)"}
{"t": "2026-12-16T21:42:00-05:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_worktree_prune.py scripts/tests/test_script_cli_imports.py scripts/tests/test_explain_targets.py scripts/tests/test_explain_provenance.py scripts/tests/test_view.py scripts/tests/test_projection_census.py scripts/tests/test_static_argv_parity.py -q", "exit": 0, "why": "100 passed, 1 skipped (clean-tree walls test); verify-changed --plan falls back to the whole suite because evidence/projection/census.py has no static importer"}
```

**Wall clock:** 20:22 → 21:35 (~73 min)   **Commands:** many (bounded)   **Guarded seconds:** unknown
**Tip at start:** `c7178e1f5`   **Tip at end:** see branch `lane/repo-hygiene`   **Files touched:** 14

## 1. Where I started, and why there

The brief named worktree `/tmp/wt-rh`; it already held a live lane (`lane/reachable`), so I created
`/tmp/wt-repo-hygiene` on `lane/repo-hygiene` from `origin/land/final5` (`c7178e1f5`). Read the
brief, `HEAD.md`, `MAP.md`, `review_verdict.py` and the existing view/census contracts first.
The premise was measured on 16 Dec 20:10 (642 worktrees, 873 lane branches); at lane start the same
commands printed **647 worktrees**, **880 `lane/*` branches**, **1020 local branches**. `origin/land/final5`
moved during the lane (`c7178e1f5` → `480625e49`, a landed lane); this branch stays on its cut base.

## 2. The recon that paid, and the recon that did not

- **Paid:** `git worktree list --porcelain` + one `git for-each-ref --format='%(ahead-behind:origin/land/final5)'`
  gave every branch's merged/ahead/behind in **0.27 s** for 647 worktrees; per-worktree `git status`
  measured **50.7 ms** each (~33 s for 647) so only merged candidates are measured, in a thread pool.
- **Paid:** reading `harness/core/registry.py` and `pyrefly_suppressions.toml` before wiring showed a
  new Makefile script needs a `[[registered]]` selftest row and the `EXPECTED` count needs updating.
- **Paid:** `review_verdict.py` and `docs/harness/REVIEW.md` gave the exact queued rule
  (`trustworthy*` + `blockers: []` under `harness-local/agent-workflow/reviews/`), and a scan of all
  worktree copies found the main checkout's copy 2 files old vs a lane clone's 45 — hence "freshest copy wins".
- **Did not pay:** trying `git branch -d` alone (refuses when HEAD/upstream does not contain the branch);
  the thin pruner uses `branch -d` first and a compare-and-delete `update-ref -d` only after the planner proved the ancestor.
- **Did not pay:** inspecting `/tmp/wt-*` directory counts; the git worktree list is the one owner.

## 3. Decisions, and what decided them

- **One reader, pure planner:** `scripts/worktree_prune.py` owns the view (`make worktrees`), the
  plan (`--dry-run`) and the pruner (`--apply`); `plan()` is pure, git calls are thin, no new framework.
- **Views only for merged candidates:** `git status` costs 50 ms/tree; unmerged trees are kept
  regardless, so their dirty column is `-`. A merged tree whose status cannot be read is refused.
- **Protected set:** main/current worktree, `main`, `master`, `land/final5`, `final5`, `/tmp/pi-bg`,
  `/tmp/wt-lf`, and anything touched in the last 120 min (matches `MANAGER.md`'s 2 h live-lane rule —
  `/tmp/wt-plb` was a clean branch at the base tip 0.02 h after creation). Extra safety is cheap; reverse is a flag.
- **Queued:** unmerged branch + landable verdict (`blockers: []`) → `KEEP ... queued: reviewed-clean, unlanded`.
- **Default reviews dir:** the freshest `harness-local/agent-workflow/reviews` among worktrees, because
  `git coworktree add` copies a stale private tree; `--reviews DIR` overrides.

## 4. Dead ends, with their price

- **`/tmp/wt-rh`** was taken; ~30 s to discover and create `/tmp/wt-repo-hygiene` instead.
- **`git branch -d` fallback:** tested in a fixture; refusal when HEAD/upstream lacks the branch.
  Cost ~4 min; fixed with verified compare-and-delete fallback.
- **`evidence/projection/census.py` at its 929-line budget:** adding 6 lines made `make parameter-proofs`
  red ("size gate already red: census.py 935, budget 929"), which cost one full 4-min walls-refresh
  before the split. Cost ~10 min total; fixed properly by moving `CLASSES` (157 lines) to
  `evidence/projection/census_classes.py` (owner table split, same shape as `explain_non_gates_lane.py`).
- **`explain_provenance.py` at 700 lines:** my 10-line row pushed it to 709; red in the same wall.
  Cost one more walls-refresh; fixed by making the row the same one-line `manual`/0 shape `view` uses.
- **The background `--apply` hit the 30 min bg cap** after 196 of 208 removals; the remaining 12
  were re-run and completed in 95 s. Partial removals are safe and idempotent by design; cost ~2 min.

## 5. What I could not find

A cheap, true dirty check for every worktree: no per-tree signal (index mtime vs commit date) was
reliable and `git status` costs 50 ms. **What a tool would need to print:** a single git command
reporting dirty state for every worktree at once, or a persistent index-mtime/HEAD comparison that
git itself trusts. Today the view prints `-` for non-candidates and says so in "what it cannot see".

Also: no live-lane roster in the repo beyond branch ancestry; a fresh clean worktree at the base tip
looks exactly like litter except its directory mtime (the 2 h guard is the only witness).

## 6. Where I waited

- `make walls-refresh` four times (190–420 s each) because the census split and the provenance row
  each moved wall inputs; the last read needed only parity (10 s).
- One `--apply` removed 196 worktrees at ~6 s each (~20 min) before hitting the 30 min bg cap; the
  second `--apply` removed 12 in 95 s.
- `verify-changed` took 207 s for 16 selected test files (base `c7178e1f5`).

## 7. What I would delete, and what I would keep

- **Delete:** the stale copy of `harness-local/agent-workflow` that `git coworktree add` gives each
  worktree when `.worktreeinclude` lists the whole directory (measured: 579 reviews directories,
  32 GB logical each); it is why a default reviews path needs a "freshest copy" rule.
- **Keep:** `scripts/view.py`'s one-read-verb contract, but `worktrees` could not be a `VIEWS` row: its
  `full_budget_bytes` cannot be a constant on a live git store, so it is a script with `--json` rows.

## 8. What I would tell the next lane, in three lines

1. Run `uv run python scripts/check_sizes.py --changed <base>` **before** `make walls-refresh`; a
   file at its recorded budget turns the whole wall red and costs another 3–4 min.
2. `make worktrees ARGS=--dry-run` is the view/pruner; `make worktrees ARGS=--apply` removes only
   merged, clean, unprotected, not-recent, non-queued worktrees — check the plan first.
3. Adding a module touches four derived tables: `scripts/tests/test_script_cli_imports.py` EXPECTED,
   `scripts/reachable_pins.json`, `evidence/projection/census.json` + `docs/projection-layer-design.md`,
   and the selftest manifest; run `uv run python scripts/rederive.py` at the clean tip.

## 9. Honest numbers

- `make verify-changed BASE=c7178e1f5` at the final commit refused the selection: `verify-changed --plan`
  prints "no importer: nothing static reaches evidence/projection/census.py ... the gate runs the whole
  suite instead: make verify-fast". Per HEAD.md a lane does not start verify-fast; the owning tests ran
  directly (100 passed, 1 skipped). The earlier run, before `census.py` was touched, selected 16 files
  (214 passed, 2 failed — both our new census/provenance registrations, then fixed). `evidenced`.
- `make check-sizes-changed BASE=c7178e1f5`: 10 changed files, 0 over budget, 1 over ceiling at its
  recorded budget (`evidence/projection/census.py` 781 <= 929 named debt); `static_delta` PASS (0 new). `evidenced`.

- One-off: **647 → 441 worktrees** at the final read (`git worktree list | wc -l`; 208 removed in two
  passes, 0 failed; other lanes created 2 during the run; `lane/*` branches 880 → 681, all local
  branches 1020 → 815). `evidenced` (commands above; `/tmp/rh-apply2.txt`).
- View cost: **5.3 s** for 647 worktrees pre-prune (230 merged × status in an 8-thread pool; 0.27 s
  git metadata); **0.97 s** for 441 worktrees post-prune (`time uv run python scripts/worktree_prune.py --dry-run`). `evidenced`.
- Dead-end cost: census budget red → split `CLASSES`; ~10 min. `unevidenced` rough total.
- Kept classes at the final read (441): detached 197, unmerged 193, queued 26, dirty 20, protected 5;
  plan `0 remove` (`/tmp/rh-plan-final.txt`). `evidenced`.

> §10 backfilled by `ci-green-after-land76-1` (make log-lint red at 3b048f13b): the lane wrote none; values are `not_known` unless the worklog records the verb.

## 10. Tools I did not use, and why

- `make find` — not_known: the lane worklog records no use of it.
- `make explain` — not_known: the lane worklog records no use of it.
- `make cost` — not_known: the lane worklog records no use of it.
- `make verdict` — not_known: the lane worklog records no use of it.
- `make lanes` — not_known: the lane worklog records no use of it.
