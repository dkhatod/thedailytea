# STATE — lane grab-completeness-2-pass2

**Status: complete on branch `lane/grab-completeness-2-pass2` (no merge, no push).**
Base: origin/land/final5 @ 0d0687fbb; stack merges lane/refresh-decisions-1-pass2 @ 409fb8a28
(the lane tip; brief named ee407d52b, three derived/sabotage commits landed after it) and
lane/grab-completeness-2 @ 5c1748eef. Worktree: /tmp/wt-gc2b.
Brief: harness-local/agent-workflow/briefs/grab-completeness-2-pass2.md.
Spec: harness-local/agent-workflow/reviews/grab-completeness-2.json.

## Blockers closed (red -> green)
1. **Stale census**: worklog + STATE written first, then `rederive.py` on the clean FINAL commit,
   then the derived commit; `test_the_committed_census_is_what_the_script_prints_now` passes
   (live 97 universe / 89 orphans; the census matches the committed file at HEAD).
2. **Broken doc citations**: `docs/concepts.md` regenerated (`PoolCandidate` -> `edition_pool.py`,
   `IngestResult` -> `ingest_result.py`); `docs/projection-layer-design.md` restored from pass2 and
   re-quoted (`explain_provenance_rows.py:606`); `check_doc_citations.py` exit 0; sabotage wall
   re-read 47/47 BITE.
3. **Probe deferral fields**: `completeness.source_completeness` takes `next_fetch_at`;
   `probe_debt` returns `next_fetch_of` from `source_state.next_fetch_at`; `probe_scorecard` feeds
   it and falls back to the plugin's next_check_at. Unit test red (`state ok` vs `deferred`) then
   green; DB proof in `test_grab_completeness_db.py` (cut source -> deferred, deferred_s 299).
4. **Telemetry test**: patches `app.services.refresh_batch.run_ingest`; the fake repository answers
   `next_fetch_at_map` + `recent_published`; file stays 70 lines == budget; 1 passed.

## Followups closed
- **M3b**: no-cursor archive makes exactly one archive request (verified red under a guessed
  `&offset=25` mutation); `next_offset` and string `next` cursor forms covered (5 passed).
- **Story cap**: two-run oldest-expiring test with distinct `expires_at` (verified red under
  idx-order mutation); bounded re-cut delay `min(300, window/2)` = 60 s for 120 s and the 5 s floor
  pinned in `test_refresh_defer_window.py`.
- **Ratchet**: `FROZEN_OUT_OF_SCOPE_TYPE_IGNORES` 385 -> 380 (pass2 removed the 5 ignores);
  parity 22 passed; docstrings follow.
- **Merge hygiene**: `test_refresh_defer_db.py` patch also repointed to `refresh_batch.run_ingest`;
  `size_budgets.json` reconciled to merged actual sizes (fullstory 556, substack 385, lowered split
  rows, `edition_header` dropped under 50) and both >=50 pins re-derived;
  `test_projection_quotes` and `test_land_train_derived_docs` read the explain-map baseline from
  the census instead of a hardcoded number; `docs/data-model.md`, `docs/postgres-architecture.md`,
  `docs/user-flows.md` re-read and verified 2026-12-17 after `repositories/` and `worker.py` moved.

## Checks at the final tree
- Owning fast tests: 185 passed (21.4 s, 29 files); slow Postgres proofs: 11 passed (7.8 s,
  5 files, fresh scratch DB `dailytea_gc2b_test` with `alembic upgrade head`); doc freshness green.
- `scripts/tests/test_projection_census.py`, `test_concepts.py`, `test_projection_quotes.py`,
  `test_grab_probe.py`, `test_check_sizes_write_tree.py`, `test_static_argv_parity.py`: 70 passed.
- `check_doc_citations.py`: exit 0 (0 bad citations); `sabotage --strict-coverage`: 47/47 BITE
  (read by rederive at 36ff04791); parameter-proofs 17/17; scenarios 49; parity 76.
- `check_sizes --changed --base 0d0687fbb`: 74 changed, 0 over budget, 0 over ceiling.
- `static_delta --base 0d0687fbb`: PASS (ruff 0, format 0, pyrefly 0 introduced).
- Seam gate `harness.py check --fail-on-seam --base origin/land/final5`: passed, 3 checks
  (plugins, schema).
- `tip-audit --require-tip`: 69/70 · 1 red · 0/4 walls STALE — only RED is the lander's suite
  receipt at `evidence/suite_green.json`.
- `log-lint`: `grab-completeness-2-pass2.md` clean.
- `make verify-changed BASE=0d0687fbb`: NOT run — plugin paths fall back to whole-suite
  `verify-fast` (forbidden in a lane); owning tests + static + sizes + seam run instead.
- `rederive.py`: run clean at the final code commit; every pin matches this tree.

## Next command
Lander: review (gated: ADR-0091 am.04, refresh_defer window bound), merge, `make land-suite` at the
merge tree for the suite receipt, then `make rederive` for the stamps at that tree.
