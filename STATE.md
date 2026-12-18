# STATE — lane `critic-axes-1-pass2`

**Status:** complete on `lane/critic-axes-1-pass2` (worktree `/tmp/wt-cqa1p2`; no merge, no push).
**Base:** `lane/critic-axes-1` @ `0078528f6`; merged `origin/land/final5` @ `d07086b32` (merge commit `ce8538a0c`).

## Blockers closed (red -> green)

1. **Doc citations (was check_doc_citations exit 1, sabotage 46/47):** `docs/art-direction.md:356,368`
   now point at `critic/rules/measure.py::measure_off` (the symbol owner; `text.py` only re-exports it).
   `uv run python scripts/check_doc_citations.py` -> exit 0 (`docs/adr/ 283, docs/harness/ 0 whole paths`).
   `scripts/tests/test_check_doc_citations.py` -> 14 passed in 4.50 s. Mutation (one pointer back to `text.py`) -> exit 1.
   Sabotage wall re-read at the final clean commit (see `scripts/tip_stamps.json` + worklog).

## Followups

1. **Rubric rows guarded:** new `test_every_reading_axis_has_a_rubric_row_in_art_direction` in
   `backend/tests/test_curated_critic_axes.py` asserts the §13 rubric table keys equal `readings.AXES` in order.
   Mutation dropping `surprise_picture_fit` -> 1 failed in 0.14 s.
2. **FloorGuard None-cost inertness:** `flow/settle_guard.py::FloorGuard.__call__` reads `measured = self.badness(candidate)`
   and treats `None` as inert (candidate kept, no `critic.badness_floor`); `compose_settle.settle_winner` hint widened to
   `Callable[[PagePlan], float | None] | None`. New `test_a_judge_without_documents_leaves_a_stated_floor_inert`
   (axes-only `Judge` + `badness_floor=100`) -> 1 passed; mutation restoring `float(...)` -> 1 failed in 0.19 s (TypeError).
3. **Owning test command/count recorded** in `evidence/worklogs/lanes/critic-axes-1-pass2.md`:
   `uv run pytest backend/tests/test_curated_critic_axes.py backend/tests/test_curated_pairwise.py backend/tests/test_curated_compose_settle.py backend/tests/test_curated_critic_readings.py backend/tests/test_curated_critic_text.py backend/tests/test_curated_critic_badness.py backend/tests/test_curated_book.py backend/tests/test_curated_critic_counts.py backend/tests/test_curated_settle_cost.py backend/tests/test_curated_tokens.py scripts/tests/test_check_doc_citations.py -q`
   -> **126 passed, 1 xfailed in 50.76 s** (harness-local linked, cache warm; first cold-plan `compose_settle` run ~30 s extra;
   `test_curated_variety.py` excluded because its real-day setup stalls >60 s with corpus linked).

## Merge resolution

Six conflicts resolved: `backend/app/curated/flow/book.py` keeps final5's
`with timed(on_stage, "compose.settle_pinned"):` wrapper **plus** the lane's
`badness=getattr(judge, "badness", None)`; `STATE.md`, `docs/concepts.md`,
`docs/projection-layer-design.md`, `evidence/projection/census.json`, `scripts/tip_stamps.json`
resolved to final5 then re-derived. Also triaged base-level static reds uncovered by the
whole-tree vulture @60 ratchet and seam gate: deleted dead `Pair.pair_id` and `source_state.STATES`,
whitelisted 12 proven framework/loader/test-facing false positives, removed stale
`app.curated.fanout` ignore rules so `uv run lint-imports` keeps 15 contracts / 0 broken.

## Checks

- Owning selection: 126 passed, 1 xfailed in 50.76 s (command above). New tests + mutations: see worklog.
- `make verify-static-changed BASE=d07086b32`: green for 26 files; sizes 25 changed, 0 over budget/ceiling; vulture @60 0 new.
- `uv run harness/bin/harness.py check --fail-on-seam --base d07086b32`: passed (2 curated seam checks: lint-imports; book/compose_plans tests).
- `make verify-changed BASE=d07086b32`: NOT run — `verify_changed.py --base d07086b32 --plan` says no importer for
  `backend/vulture_whitelist.py` => whole-suite `verify-fast` fallback (forbidden in a lane); owning + static stand in.
- `uv run python scripts/rederive.py`: run clean at the final clean commit; size pins, census 100 in universe,
  EXPECTED 190, reachable {live 338, manual 9, one-shot 1, orphan 0}, projection quotes consistent; report/stamps at that commit.
- `make tip-audit ARGS=--require-tip`: receipt = lander's (see worklog/final stamps).
- `log-lint`: `critic-axes-1-pass2.md` clean (pre-existing reds unchanged).

## Next command

Lander: re-review `critic-axes-1-pass2`, merge, then `make land-suite` + `make rederive` at the merge tree.
