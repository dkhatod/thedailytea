# STATE — lane grab-completeness-2-pass2

**Status: in progress on branch `lane/grab-completeness-2-pass2` (no merge, no push).**
Base: origin/land/final5 @ 0d0687fbb; stack merges lane/refresh-decisions-1-pass2 @ 409fb8a28
(tip; brief named ee407d52b, the lane added 3 derived/sabotage commits) and lane/grab-completeness-2 @ 5c1748eef.
Worktree: /tmp/wt-gc2b. Brief: harness-local/agent-workflow/briefs/grab-completeness-2-pass2.md.
Spec: harness-local/agent-workflow/reviews/grab-completeness-2.json.

## Blockers (red -> green)
1. **Stale census**: to rederive at the FINAL commit after STATE + worklog are written, then commit.
2. **Broken doc citations**: concepts.md regenerated (PoolCandidate -> edition_pool.py, IngestResult ->
   ingest_result.py); projection doc restored from refresh pass2 with explain_provenance_rows.py:606;
   `check_doc_citations.py` exit 0.
3. **Probe deferral fields**: `completeness.source_completeness` now takes `next_fetch_at`; `probe_debt`
   returns `next_fetch_of` from `source_state.next_fetch_at`; `probe_scorecard` passes it. Unit test red
   (`state ok` vs `deferred`), green; DB proof in `test_grab_completeness_db.py`.
4. **Telemetry test**: patches `app.services.refresh_batch.run_ingest`; FakeDeferRepository answers
   `next_fetch_at_map` + `recent_published` via AsyncMock (file stays 70 lines == budget). 1 passed.

## Followups
- M3b: no-cursor archive makes exactly one archive request (verified red under a guessed `&offset=25`
  mutation); next_offset and string `next` cursor forms covered.
- Story cap: two-run oldest-expiring test with distinct expires_at (verified red under idx-order
  mutation); bounded re-cut delay min(300, window/2) and 5 s floor pinned.
- Ratchet: `FROZEN_OUT_OF_SCOPE_TYPE_IGNORES` 385 -> 380 (pass2 removed the 5 ignores); parity 22 passed.
- Merge budget table: fullstory 556 and substack 385 (combined splits) recorded; lowered rows follow
  actual sizes; edition_header dropped below 50; both >=50 pins re-derived.

## Next command
Write worklog, commit, run `rederive.py` clean at the final code commit, commit derived, then run the
checks in the brief (owning fast + DB proofs, census, doc citations, sabotage 47/47, seam, tip-audit,
log-lint) and re-quote §6 of the worklog as needed.
