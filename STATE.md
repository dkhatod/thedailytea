# Lane `page-plan-wire-1-pass2` — state

**Where.** Branch `lane/page-plan-wire-1-pass2`, worktree `/tmp/wt-ppw1p2`, based on
`lane/page-plan-wire-1` (f3baff330) merged with `origin/land/final5` (ab6df69e9). Page-plan ADR renumbered
0196 → **0197** (land's CONTEXT ADR stays 0196).

**Done.**
- Merge ledgers derived: blind_pins 15 via `impact.blind_files`, sabotage anchor 15→16, `BLIND_PINNED = 15`,
  adr index/concepts/census/quote rederived.
- Blocker 1 leak: `_WIRE_CACHE` keyed `(user_id, edition_id, frame_id, page_n)`; red-first test in
  `test_edition_plan_wire.py` (owner warms, stranger 404; mutation reds with 1,293 B).
- Followup 1: `lead.json` page 4 has refs + unique story; identity test asserts non-null `mapFramePage` and
  `seenItemIds` (mutation red).
- Followup 2: reader state merges slice `reading_order`; reordering fixture test (mutation red).
- Followup 3: `gen_schema_doc` golden `render()` test (mutation red).
- Followup 4: re-measured canonical wire gzip via `wire_artifacts()`; ADR-0197/worklog/study updated.
- Followup 5: `ReaderPage` optional-absent fields nullable, `reading_order` nullable, router tag dedupe;
  `openapi.json` + `client.ts` regenerated; schema + tag tests (mutation red).

**Checks so far.** Owning backend 54 passed; frontend 173 files / 1,721 tests; svelte-check 0/3; sizes 0 over;
static_delta PASS; seam 4 passed; verify-changed BASE=ab6df69e9 at f3aa2ffb4 1,328 passed / 2 skipped / 5 failed
(2 walls stale pre-refresh, 1 census stale pre-rederive, 2 source-plugin reproduced at base ab6df69e9).

**Next command.** Commit this worklog + STATE, then `uv run python scripts/rederive.py` at the final commit
(commit derived census/quote), re-run rederive clean (refreshes the 4 walls + `tip_stamps.json`), commit stamps,
re-run rederive clean, then `scripts/tip_audit.py --require-tip` (only red = lander's `suite_green.json`),
`scripts/tests/test_projection_census.py`, `worklog_lint.py`, and the final `verify-changed BASE=ab6df69e9`.
