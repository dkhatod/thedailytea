# STATE — lane/watching-native-title-1

- Base land/land-79 @ 0d2fa215b in /tmp/wt-wnt1; corpus present. Skip OptMem.
- Owner decision A: Watching owns episodes (6 aired / 2 bands) and native titles print through a new
  style-data page-part mechanism (`DeskRecord.page_parts`, `contracts/page_parts.py`,
  `flow/desk_parts.py::apply` called at the end of `with_continuation`). Watching's row declares two
  vertical `section.spine` parts (right x735/phone368, left x15/phone0; A4/phone boxes) bound to the
  page's distinct slotted items; Anime's atelier plate spine is untouched.
- Oracles: `tests/native_title_oracle.py` checks entries' `titles.native` on owning pages generically;
  `test_curated_page_compositions.py` parametrizes both refetched nights; `test_curated_page_parts.py`
  proves data-only move/disable, second desk/source, dynamic custom section/subsection ids, duplicate and
  unowned mutation failures.
- Re-pins: `page_compositions_baseline.json` rebuilt 19 Dec (36/38 pages incl watching pages);
  `page_hashes.py` 6/6 unchanged; reduced budgets recorded by `rederive`; docs decisions/style-authoring/
  composition-engine updated.
- Checks so far: verify-static-changed BASE=0d2fa215b green; static_delta PASS; seam 2 checks passed;
  owning 80 passed (504 s), room/sitting 8 passed (178 s), focused 39 passed (88 s); comments 0; sizes
  0 over; page_parts 7 passed; context_map green before final pins; rederive every pin matches.
- Final checks: walls-refresh re-read parameter-proofs/scenarios green (0/4 stale); tip-audit 97/98
  (only lander suite receipt red); rederive every pin matches; context_map green; log-lint 0 red;
  static_delta PASS; sizes 0 over; comments 0 unmarked; seam 2 checks passed. verify-changed plan
  selects 346 test files (honest gap; owning tests run directly); verify-docs seam green, pre-existing
  scrub findings unrelated; rendered 100% review lacks frontend/node_modules/playwright (Provisional).
- Next command: review watching-native-title-1; no merge/push.
