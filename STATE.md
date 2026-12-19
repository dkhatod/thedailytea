# STATE — lane/base-reds-curated-2

## Done
- Worktree /tmp/wt-brc2 on lane/base-reds-curated-2 off origin/land/final5 (floor 8b4a44baa), repo context (harness-local/corpus/real, 14 days).
- Reproduced all reds with timings:
  - stories phase2 live-day: 1 failed, pytest 15.86 s, wall 23 s (warm cache), AssertionError: live-2026-11-16-desks/a4 printed no ALSO lines.
  - desk flow [a4]: 1 failed, pytest 57.79 s, wall 64 s; [phone]: 1 failed, pytest 78.89 s, wall 86 s.
  - test_each_captured_days_reader_gets_its_own_copy: passed 18.86 s (wall 25 s). The brief's "reader" nodeid is not parametrized; the red desk nodeid is test_a_captured_days_desks_print_in_order_and_every_item_once[a4|phone].
- Root recon:
  - D59 (owner, 1 Dec; archive curated-edition-design-decisions line 316; arch am.10/29; returned.py): a reading page
    prints only its own article; ALSO members go to More (returned.return_also + more_entries._pool).
    969edc8e7 removed the only product call to also_items (feature_sections._stream_of); 981fb02c1 updated one
    sibling test to D59 but not the live-day test. So live-day ALSO expectation is stale vs D59 (no ALSO lines print).
  - desk flow once: compose and compose_plans give identical rows; not a judge/variants difference.
    GAP-01/GAP-71 in docs/composition-engine-gaps.md record this as open pre-existing debt (6 Dec).
    Probes show mismatches between critic/reading.py (printed/edition_pool) and the paper-wide printed-id
    authority (flow/printed.py PrintedIds.of_pages / more_entries._pool): preview:/band:/feature:/notice:
    primitives and page.rids print items the critic does not count; desk.item_ids/More items are outside
    edition_pool, so once reports missing+foreign+twice across desk days.

## Next command
- Read /tmp/brc2-probe3.log: for each once failing item, whether it is in page.rids/feats/primitives groups and plan
  membership; decide the minimal root fix (critic printed()/edition_pool vs composition).

## Open question
- Minimal honest fix for desk flow once: make critic's printed() read the same printed-id authority
  (page.feats + rids + real print groups, excluding cover/contents/note/numbers), and edition_pool include
  desk item_ids / More pool; then check whether any real duplicate/lost item remains (the 2 once.twice on live
  days) and fix composition if so.

## Last thing that worked
- Warm real_day_plans cache: bare compose live-2026-11-16-desks a4 = 3.9 s, compose_plans = 6.3 s.
