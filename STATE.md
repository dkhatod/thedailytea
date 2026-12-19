# STATE — lane/curated-desk-paper-truth-1-pass2

- Base land/land-79 @ 03e32b06a in /tmp/wt-deskt1p2; corpus present. Skip OptMem.
- Dedupe: dropped all 20 pass1 ported product modules (14 byte-identical to land-79, 6 import/scaffolding-only; page_end path moved to flow/pages). Kept unique: desks.json Watching facts.episode claim, docs/decisions Watching note, desk_records oracle edit, rest_sheet 1 Dec quote oracle, new test_curated_desk_paper_truth.py (probes import), new test_curated_rest_plate_night.py (room-wire day), budgets land-79 lacked (reads 70, printed_policy 173, brief_stop 143, more_held 72, route_item_pages 173, new rest pin 58; lowered records 88->87 and rest_sheet 113->110), corrected pass1 worklog + pass2 worklog/STATE.
- Fixed land-79 base red: restored PrintedIds.of_pages block in flow/pages/page_end.py (lander reconcile 4397d7771 dropped it): truth pins 1 failed 2 passed 58.69 s -> 3 passed 101.25 s; desk_flow owning nodeids 3 passed 623.57 s; more 25 passed 187.76 s.
- Rest plate pin: room-wire-2026-12-02 real day; a4 p23 picture air:fc076b69 x=0 w=794 h=446, phone p45 x=0 w=389 h=219; pin 1 passed 49.76 s; mutations bleed x=74 != 0 (29.98 s) and plate None StopIteration (27.43 s); restored pass.
- Watching: owning group 35 passed 207.53 s (watching aired, desk_records, anime_route, desk_room, more_title); mutation removing claim reds desk_records 0.11 s anime != watching. restsheet 3 passed 179.10 s.
- Page hashes/compositions: 4 failed 9 passed 135.11 s; page_hash watching-11-15 + both only_composed pre-existing on base 03e32b06a (1.05 s/50.69 s); atelier spine red inherited from pass1 tree 6432804a (25.17 s; 薬 native title belongs to Watching episode); no oracle change invented.
- Corrections: pass1 worklog wall clock 03:08:33 -> 04:37:22 with mtime anchors and honest null/none LOG rows; page 24 not 23; mutation 1.0 != 9.25 not 0.0; deskflow code-identical from f95cd2313, ec0661d18 postdates it.
- Checks: PENDING.
- Next command: review curated-desk-paper-truth-1-pass2; no merge/push. Worklog at evidence/worklogs/lanes/curated-desk-paper-truth-1-pass2.md.
