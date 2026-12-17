# STATE — lane compose-prefix-cache-1

Base = `origin/land/final5` @ `34d5c55b4`; stacked `lane/compose-walk-speed-1-pass2` @ `9de37df36`
merged (census_classes rows combined, pins re-derived: census 97/89/39, EXPECTED 174,
reachable 312, §6 re-quoted; parity green re-read at 1ad949854). Worktree `/tmp/wt-cpc1`;
branch `lane/compose-prefix-cache-1`. No merge, no push.

## Implemented (working tree, to be committed)

- A1 block/page prefix cache: render memo key now uses the block's own slots (`_slot_names`),
  `TypeScale` content and `ItemFacts` content (equal copies hit; changed read misses);
  `pour_cached.py` content-addressed pour results for pinnable sections (offset/reserve/bound/
  style/frame/cuts/edition/sections keys; fresh `Poured` lists), counters `hits["pour"]`;
  part copy helper `part_ops.with_part` replaces hot `dataclasses.replace` calls (same frozen
  value); `number_stamp.py` substring pre-check for `_appears`; inline atom count in
  `printed_words_by_item`; true-LRU `MeasureMemo._bounded` with `move_to_end` on hits.
- A2 witness matrix in `test_curated_flow_memo.py` (style copy, facts, cuts non-empty/ids/Cut
  frozen, frame, step, settled, cut_ends, goodbye, candidate plan/arrangements/templates/
  crowns/cover/treatments/reasons, cover finding, plan/no-candidate, blurb threshold).
- A3 width invariance test in `test_curated_flow_fanout.py` (widths 1/2/4/8 identical bytes).
- A4 `flow/budget.py` outer guard (deadline at walk step, settle pass, fill-window start,
  section-ends head; `layout.budget_expired {stage, steps}`; R10 respected); `book.compose`
  takes internal `deadline_s`; tests in `test_curated_budget.py`.
- C4 true LRU + test; C5 RSS measured (parent 428-469 MB, child 297-302 MB at widths 2/4/8)
  and documented in `fanout.py`; C3/C6 probe recorded (35 passes, tails-only 0, before==after 9,
  cross-issue compose_key hits 0/128); docs `composition-engine-operating.md` updated.

## Next command

Paired `make bench` n=5 (base worktree `/private/tmp/wt-cpc1-base` @ 92bc9d187 vs tip, load
recorded, no --record), identity check (edition_items sha, normalised page_plan bytes),
verify-changed BASE=34d5c55b4, sizes/static/seam, rederive at FINAL commit, tip-audit
--require-tip, log-lint, shared study/data + worklog, final STATE.

## Open question

Bench delta vs the −0.45 s p50 gate at comparable load; report honestly if below.
