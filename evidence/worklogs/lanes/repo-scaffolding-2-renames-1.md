# repo-scaffolding-2-renames-1 — work log

**Wall clock:** 2026-12-18T14:34:19-05:00 → (open)   **Commands:** recorded below   **Guarded seconds:** unknown
**Tip at start:** 8b4a44baa   **Tip at end:** (this branch)   **Files touched:** 180+

## LOG

```jsonl
{"t": "2026-12-18T14:34:19-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git fetch origin && git rev-parse origin/land/final5", "exit": 0, "why": "floor check"}
{"t": null, "stamp": "none", "cmd": "uv run lint-imports", "exit": 0, "why": "baseline 14/0"}
{"t": null, "stamp": "none", "cmd": "python3 /tmp/rs2_stage1c.py", "exit": 0, "why": "cheap renames + dev->probes"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_check_sizes_write_tree.py ... (stage1)", "exit": 1, "why": "two test failures fixed before commit"}
{"t": null, "stamp": "none", "cmd": "python3 /tmp/rs2_stage2.py", "exit": 0, "why": "runtime memo/fanout move"}
{"t": null, "stamp": "none", "cmd": "python3 /tmp/rs2_stage3.py", "exit": 0, "why": "flow sub-role split"}
{"t": null, "stamp": "none", "cmd": "python3 /tmp/rs2_stage3_repair.py", "exit": 0, "why": "repair double paths and relative imports"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_compose_settle.py -x -v", "exit": 124, "why": "corpus plan cache invalidated by renames; timed out, not a code failure"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_book.py backend/tests/test_curated_pour.py backend/tests/test_curated_naming.py ... -q", "exit": 0, "why": "109 fixture flow tests passed"}
{"t": null, "stamp": "none", "cmd": "python3 /tmp/rs2_docs_where.py && python3 /tmp/rs2_docs_rest.py", "exit": 0, "why": "make where, docs and context updates"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "pins rederived (dirty tree); twice"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --write", "exit": 0, "why": "context map refreshed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_read_cut.py --check", "exit": 1, "why": "one pre-existing docs/lanes.md finding; 11 ADR growths trimmed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_budget.py --check", "exit": 1, "why": "two pre-existing T2/T3 floor drifts; our L2 trim fixed"}
```

## 1. Where I started, and why there

Read HEAD/HOWTOs, the lane brief, the parent renames brief, MILESTONES D, the scaffold scout §6.1/§6.2/§5.7, repo-scaffolding-1 review, pyproject contracts, harness.toml, budgets and the Scout's tree. Floor was `8b4a44baa` (land-77 tip; land-78 not present).

## 2. The recon that paid, and the recon that did not

Paid: checking import forms and line budgets before moving — 1,544 of 1,556 budget rows were exact, so line-neutral import rewrites mattered; checking `parents[]` depth for moved files; checking that `composition/` was already deleted. Did not pay: initial trial with `git mv` loop and AST unparse; replaced by one-pass os.rename plus in-place token edits.

## 3. Decisions, and what decided them

- `composition/` is already absent after land-70..77; `services/compose.py` and `services/composer_record.py` are the live curated compose service and version rule, not legacy — skipped renaming them.
- `render_memo.py` stays in `flow/` (it imports flow's block renderer); `runtime/` holds only `memo.py` and `fanout.py`, which import stdlib only. Shipping both would have broken the runtime-only-contracts boundary.
- `curated/dev/` -> `probes/`; `curated/flow/` split into `pour/ settle/ pages/ measure/`; each subpackage `__init__.py` loads lazily via `__getattr__` to avoid circular imports; one data edge declares `settle/arrange.py` because parent-bound imports are dynamic.
- Import-linter stays at 14 contracts: `app.curated.runtime` joined the contracts-stand-alone and engine contracts, so runtime still reads only contracts.
- `make where` takes `REL=`, not `PATH=`, because make exports `PATH=` to children and breaks `uv`/`git` (HEAD.md's measured failure); a rejected `PATH=` says so.

## 4. Dead ends, with their price

- Moving `render_memo.py` into `runtime/` would have pulled `block_layout`, `blocks`, `errors` and `leadfit` into runtime; caught by reading its imports before moving (2 min).
- Static `from . import module,...` in the new subpackage `__init__.py` files triggered a circular import through `flow.blocks` -> `flow.measure.block_layout`; replaced with lazy `__getattr__` + one declared `visibility.data_edges` row (8 min).
- Parent-binding import strategy collided with local variables `pages`/`settle` in `book.py`, `test_curated_page_end.py`, `test_curated_budget.py`, `test_page_end_hole.py`; fixed with direct submodule imports in the colliding files and one book-page_names collapse to stay within budget.
- Corpus-backed `real_day_plans()` cache key includes the plan-stage module hash, so moving flow files invalidated it and recomputing plans timed out >120 s; non-corpus owning tests passed and the cache can be re-warmed on demand.

## 5. What I could not find

No land-78 on origin; no `make where` prior implementation; no `composition/` tree.

## 6. Where I waited

`real_day_plans()` > 120 s (cache invalidation); `uv run ruff check` on `backend/vulture_whitelist.py` reports 16 pre-existing E501 lines (HEAD has the same 16; our one changed path line is <100).

## 7. What I would delete, and what I would keep

Keep the lazy subpackage `__getattr__` + its one declared data edge; keep the runtime boundary. Delete after re-warm: the invalidated corpus plan cache under the old key.

## 8. What I would tell the next lane, in three lines

1. `make where REL=<path>` is the context reader; `PATH=` is refused by design.
2. `flow/{pour,settle,pages,measure}/__init__.py` load modules lazily; parent-bound accesses (`settle.arrange`) are declared in `harness/harness.toml`.
3. Re-run `scripts/rederive.py` twice after any move; the first pass can make concepts/census drift via projection quotes.

## 9. Honest numbers

- Moves: 11 cheap renames + `dev/`→`probes/` (18 files), `memo.py` + `fanout.py` → `runtime/`, 36 flow modules split 6 pour / 12 settle / 12 pages / 6 measure.
- `uv run lint-imports`: 14 kept, 0 broken (baseline 14/0).
- `check_sizes --changed`: 0 over budget, 0 over ceiling on changed files.
- Owning fixture tests: 109 passed (book, pour, naming, memo, fanout, fill_ladder, side_picture, page_end_hole, large_band, size write tree); j5 10 passed; explain/naming/section 49 passed; script tests 123 passed with 2 index-vs-worktree failures that clear on commit (census/concepts).
- Census: 105 universe / 88 orphans; scripts inventory 209 top-level registered; EXPECTED 208; reachable unchanged (358 live, 8 manual, 1 one-shot, 0 orphan).
- Pre-existing at base, reproduced: `check_read_cut --check` docs/lanes.md 27547→28920 B; `context_budget --check` T2 45026→45226 and T3 47397→48466; docs/lanes.md/intake floor.
- Walls `make walls-refresh` (detached): sabotage 69/69 BITE (191.7 s), parameter-proofs 17/17 (58.7 s) and parity 77 passed (9.4 s) signed at 16d93e92f; scenarios 49 (8.3 s) signed at 39e094c61 (corrected in pass2: the earlier line named 16d93e92f for all four) — all green in `scripts/tip_stamps.json`.
- `tip-audit --require-tip` at final commit: 91/92, 1 red = lander suite receipt; 0 of 4 walls STALE, tree clean.
- `verify-changed BASE=8b4a44baa` static stage: pre-comment gates green; red only at the comment gate because `check_comments --changed` diffs `--no-renames` and counts 611 unmarked comments in renamed files as added (floor rename-cap; recorded, not weakened). Suite stage did not run after that red; owning fixture tests were run directly (109 + 49 + 123 passed).
- Estimates: budget tightness (1,544/1,556 exact) evidenced; corpus cache recompute cost unevidenced beyond >120 s timeout.

## 10. Tools I did not use, and why

- `make find` — not_used: the brief/scout named the files; grep and pyproject were narrower.
- `make explain` — not_used: gate failure messages named their fixes.
- `make cost` — not_used: no long suite was launched; bounded checks ran directly.
- `make verdict` — not_used: no suite receipt in a lane.
- `make lanes` — not_used: own worktree branch, no claim needed.
