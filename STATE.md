# STATE — lane/curated-band-gap-fill-1

- Base lane/curated-band-fixture-once-1-pass2 @ 54ecb585c8d05b95c18ad413f6a39d88655878fa in /tmp/wt-bandgap1; corpus present. Skip OptMem. No merge/push.
- Owner Fork A implemented: `flow/band_rows.py` owns More rows / plan remainders offers, printed-elsewhere, unprinted_pool (re-exported by more_entries), and strip_more_rows; page_end offers More/live remainders through `desk_offer_ids(plan)` and strips taken More rows (primitives/rids/refs) with refs repointed to the band page; page_end_hole offers remainders for desk holes.
- Tests: red-first production station pin fullstory-2026-11-16 phone p9 (From More band, slack 18 <= 60, once 0, More row stripped, a4 band also) + new `test_curated_band_rows.py`; 9 integration tests now real `compose` on valid More-leftover fixture; band_paper withholding hack deleted.
- Pins: page_hashes written 6/6; page_compositions_baseline refreshed via new tracked `scripts/page_compositions_baseline.py` (baseline already red at base); docs decisions/composition-engine updated.
- Checks so far: static_delta PASS 0/0/0; check_sizes 0 over; comments 0; seam gate pass; 34 synthetic+truth passed 98.87 s; 19 integration passed; 2 new passed.
- Next: rederive/walls/context_map last, verify-static-changed + verify-changed + log-lint + tip-audit, final worklog metadata, no merge/push.
