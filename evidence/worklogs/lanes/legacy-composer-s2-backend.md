# legacy-composer-s2-backend — work log

**Wall clock:** 2026-12-16T18:04:00-05:00 → (open)   **Commands:** 20   **Guarded seconds:** unknown
**Tip at start:** 56134b615 (lane), rebased onto 68bfd26f0 (`lane/projection-doc-derived-pass2`)   **Tip at end:** see STATE.md   **Files touched:** 5 + re-derived pins

## LOG

```jsonl
{"t": "2026-12-16T18:04:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~17:35", "stamp": "derived", "cmd": "git coworktree add -b lane/legacy-composer-s2-backend-pass2 /tmp/wt-lc2b lane/legacy-composer-s2-backend", "exit": 0, "why": "continuation worktree from the lane tip 56134b615; origin/land/final5 already at 9b6d5adb5"}
{"t": "~17:38", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q  # at 56134b615", "exit": 1, "why": "RED before fix: §6 tip-audit row quoted 56/24/3/10/19 vs census 55/24/2/10/19 (1 failed, 9 passed)"}
{"t": "~17:39", "stamp": "derived", "cmd": "uv run pytest backend/tests/test_the_suite_can_fail.py -q  # at 56134b615", "exit": 1, "why": "RED before fix: KNOWN_UNASSERTED listed 14 nodeids of deleted test files (1 failed, 8 passed)"}
{"t": "~17:42", "stamp": "derived", "cmd": "git rebase lane/projection-doc-derived-pass2  # 25 commits, conflicts in STATE.md, report.html/md, size_budgets.json, tip_stamps.json, census.json", "exit": 0, "why": "take projection-doc-derived-pass2 (68bfd26f0, sits on origin/land/final5 9b6d5adb5) so the design page quotes no census number"}
{"t": "~17:55", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q  # after rebase, before re-derive", "exit": 1, "why": "the doc-quote test is gone (pass2 owns the doc); only census.json stale (1 failed, 8 passed)"}
{"t": "~17:57", "stamp": "derived", "cmd": "uv run pytest backend/tests/test_the_suite_can_fail.py -q  # after rebase", "exit": 1, "why": "still RED: 14 stale KNOWN_UNASSERTED rows"}
{"t": "~18:00", "stamp": "derived", "cmd": "uv run pytest backend/tests/test_the_suite_can_fail.py -q  # after removing 14 rows", "exit": 0, "why": "9 passed"}
{"t": "~18:01", "stamp": "derived", "cmd": "uv run python scripts/rederive.py  # dirty tree", "exit": 0, "why": "census.json updated; report + stamps deferred until clean commit"}
{"t": "~18:02", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q", "exit": 0, "why": "9 passed"}
```

## 1. Where I started, and why there

The continuation brief and the blind review JSON first. The original
`lane/legacy-composer-s2-backend` (`56134b615`, 25 commits off `8c4d8e04f`) had two
lane-introduced reds behind the pre-existing `test_law_check -x` stop, no tracked worklog,
and stale `app.rankers` names in `pyproject.toml`. The brief's premise held at the tip: both
reds reproduced before any edit (`1 failed, 9 passed` and `1 failed, 8 passed`). The
projection-doc-derived class was already fixed on `lane/projection-doc-derived-pass2`
(`68bfd26f0`, 19 commits on `origin/land/final5`), so the lane was rebased onto it rather
than onto `final5` alone; both blockers' proofs are independent of that choice.

## 2. The recon that paid, and the recon that did not

- **Paid:** reproducing both blockers at `56134b615` before touching anything: the exact
  drift (56→55 total, 3→2 docs) and the 14 stale nodeids (6 deleted files: `test_layout_service.py`
  4, `test_layout_look_width.py` 4, `test_layout_contents.py` 2, `test_dk0164_feed_groups_layout.py`
  2, `test_layout_height.py` 1, `test_layout_answers_contract.py` 1).
- **Paid:** checking `git rev-list --left-right --count origin/land/final5...lane/projection-doc-derived-pass2`
  → `0 19`, i.e. the pass2 branch already contains the floor tip and is the right rebase target.
- **Paid:** `git grep` (tracked files only) for the 21 deleted test filenames: `KNOWN_UNASSERTED`
  was the only gate-reading allow-list with stale nodeids; the rest are comments (`block_defaults.py`,
  `preview_fixtures.py`, `fake-api.mjs`), test-narration docs (`docs/test-taxonomy.md`,
  `test-taxonomy-queue.json` reasons), historical ADRs (ledgered), or report inputs
  (`harness/report/sources/kill-map/`).
- **Paid:** counting `KNOWN_UNASSERTED` at every ref: 47 rows at `8c4d8e04f`, `final5`, pass2 and
  the lane tip — so the docstring's "49 of 4 947 tests" was already stale before this lane; the
  14 removals leave 33.
- **Did not pay:** a filesystem-wide `grep -rnE` over `/tmp/wt-lc2b` (no `--include` scope, walked
  `harness-local`/`node_modules`): hit the 600 s timeout with nothing printed. `git grep` on tracked
  files answered the same question in under a second.

## 3. Decisions, and what decided them

1. **Rebase target `lane/projection-doc-derived-pass2` (`68bfd26f0`), not `origin/land/final5`
   alone.** The brief names it; the branch is `0` behind `final5`; `docs/projection-layer-design.md`
   there quotes no census number, so Blocker 1's doc-quote test no longer exists. Cost to reverse:
   one `git rebase --onto origin/land/final5`.
2. **Blocker 1 closed by re-derive at the final commit, not by hand-editing §6.** `scripts/rederive.py`
   rewrote the one stale line in `evidence/projection/census.json` (the page is no longer a second
   owner of the number); `test_projection_census.py` is green (9 passed).
3. **Blocker 2 closed by deleting the 14 stale rows from `KNOWN_UNASSERTED`** (47 → 33) and noting
   the removal in the census comment; no row was kept "for history" because the guard exists to red
   on stale nodeids. The test would fail again if the rows came back.
4. **`app.rankers` removed from both import-linter `forbidden_modules` lists in `pyproject.toml`**
   (the module is deleted; import-linter silently ignores absent modules, so the entries were a
   stale name only). Reversed by restoring two list entries.
5. **`profiles.composer='legacy'` composes curated — recorded, not refused.** The review judged this
   the intended cutover (ADR-0088 am.09 forbids fallback to the old engine, which is deleted; migration
   0042 flipped every stored row; 0043/S3 drops the column). Added one sentence at `ComposeService.plan`'s
   boundary docstring and corrected the stale `composer_reasons` comment (no path writes `composer` /
   `fell-back` any more); `Profile.composer`'s unused select stays for S3, when the column is dropped.
6. **S2 frontend merge order: frontend first, or both in one batch.** `lane/legacy-composer-s2-frontend`
   still calls `/v1/profiles/{id}/layout` from the sources page and deletes `frontend/src/lib/paper/layout.ts`
   (confirmed: `D` against this tree), which also resolves this lane's hand-written `ResolvedBlock`/
   `ChosenBlock` stand-in. If backend lands first, the frontend must land in the same release; at the
   merged tip run `scripts/rederive.py` and `make walls-refresh` because both branches moved derived pins.
7. **History note only:** the brief's "new `test_curated_only_cutover.py` red-first" is unsupported —
   the implementation commit `859b0e5ae` precedes the test commit `dcdcc91b5`. Not rewritten; the test
   stands as a pin (three refusal tests still fail if the dispatch comes back).

## 4. Dead ends, with their price

- The filesystem-wide grep: ~600 s lost to the timeout, signal was a timeout with no output; `git grep`
  on tracked paths did it in <1 s.
- Intermediate rebase conflicts in derived files (`harness/report/report.*`, `scripts/size_budgets.json`,
  `scripts/tip_stamps.json`, `evidence/projection/census.json`, `STATE.md`) — took the replayed commit's
  side and let the final `rederive.py`/re-measure own the pins; resolving each by hand would have been
  re-deriving files that re-derive themselves.

## 5. What I could not find

- The original lane's report file: not tracked and not under `harness-local/agent-workflow/`; this log
  reconstructs its path from its `STATE.md` at `56134b615`, the brief, the 25 commits and the review JSON.
- No tracked `FOLLOWUPS.md`: the composer='legacy' note went into `ComposeService.plan` instead of a
  separate file; the column drop remains S3's work.

## 6. Where I waited

- `git rebase` 25 commits with 5 conflict stops: under a minute total.
- Owning tests (see report): the 44 touched backend files non-slow, 5 invariant files, blocker tests.

## 7. What I would delete, and what I would keep

- **Delete:** the 14 stale `KNOWN_UNASSERTED` rows (done); the `app.rankers` entries in `pyproject.toml` (done).
- **Keep:** the `test_the_suite_can_fail.py` equality (added/gone) — it is the reason the stale census was found.

## 8. What I would tell the next lane, in three lines

1. Rebase S2 backend on `lane/projection-doc-derived-pass2` (not `final5`) so the census number lives only
   in `census.json`; run `scripts/rederive.py` after committing, not before.
2. Delete the 21 deleted tests' nodeids from `backend/tests/assertions.py::KNOWN_UNASSERTED`; `git grep`
   tracked files for other allow-lists (there are none that gate).
3. Land the S2 frontend first or in the same batch; it takes `frontend/src/lib/paper/layout.ts` with it.

## 9. Honest numbers

- Both blocker reds reproduced before fix on the same input: **evidenced** (`1 failed, 9 passed` census;
  `1 failed, 8 passed` suite-can-fail at `56134b615`).
- `git grep` vs filesystem grep: ~600 s lost, **evidenced** (timeout); `git grep` <1 s, **evidenced**.
- Original lane total work: 25 commits / 160 files touched (`git diff --stat 8c4d8e04f...56134b615`):
  **evidenced**.

## 10. Tools I did not use, and why

- `make find` — `not_used`: the review named every file and nodeid; `git grep` was enough.
- `make explain` — `not_used`: no gate contract changed; the tests' own messages named the fixes.
- `make cost` — `not_run`: no command close to the memory cap was started.
- `make verdict` — `not_run`: the review reproduced the two lane reds at base; `test_law_check` is the
  pre-existing red.
- `make lanes` — `not_used`: worktree is a single lane; no shared checkout edits.
- `make brief-check` — `not_run`: continuation brief, no premise table (same as the prior pass2).
