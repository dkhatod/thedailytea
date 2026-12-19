# STATE — lane/curated-band-fixture-once-1

- Base land/land-79 @ 0d2fa215b in /tmp/wt-band1; corpus present. Skip OptMem.
- Fork A tests-only: backend/tests/curated_band_fixtures.py owns band_spares and band_paper; band_paper composes the fixture paper without the m* spare facts, then runs page_end.fill_last_page once with full plan/facts so band candidates are genuinely unprinted (asserted absent from PrintedIds, rids, feats, non-band primitives). _with_spares uses band_spares; second-consumer fixtures add two spares on essays; 7 edition_shape + 2 band_pool nodes green (19 passed).
- Proofs: baseline 9 failed / 10 passed; post 19 passed; mutation page_end.py band_for pool emptied -> 9 failed / 10 passed, restored 19 passed; synthetic band 26 + truth pins 3 = 29 passed; watching aired + desk-flow once 8 passed.
- Checks: verify-static-changed BASE=0d2fa215b (pending after context_map), static_delta PASS 0/0/0, check_sizes 0 over (shape 688/710, band_pool 108/108, new helper 54), comments 0 unmarked, seam no seam touches, log-lint 0, worklog/STATE written.
- Observation: at base 0d2fa215b and all 14 real corpus days, unprinted_pool minus PrintedIds is 0 and bands 0; fixture needs withheld spare facts to test the band ladder; product seam left untouched for owner.
- Next command: commit, run context_map --write and rederive clean (0/4 walls), final tip_audit/verify-static-changed; no merge/push.
