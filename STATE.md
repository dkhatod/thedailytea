# STATE — lane/base-reds-curated-2

## Done
- Worktree /tmp/wt-brc2 on lane/base-reds-curated-2 off origin/land/final5 (floor 8b4a44baa), repo context (harness-local/corpus/real present, 14 files).
- Reproduced stories red (warm cache): 23 s wall, 15.86 s pytest, exit 1: live-2026-11-16-desks/a4 printed no ALSO lines.
- Recon: D59 (1 Dec, archive decisions + ADR am.10/29) made a reading page print only its own article;
  969edc8e7 removed the also_items call from feature_sections._stream_of, moved ALSO members to More
  (returned.py return_also + more_entries._pool). 981fb02c1 updated one sibling test to D59 but left
  the live-day test asserting every frame prints also: primitives.
- Desk flow a4/phone reproduction in flight (desk-red bg job).

## Next command
- Inspect /tmp/brc2-desk-{a4,phone}.log for exact once.missing rows; find why required ids are unprinted.

## Open question
- Is once.missing the D59 return-also-to-More path dropping members the back page refuses (product defect)
  or a stale desk-flow expectation? Check which item ids and days fail once the run lands.

## Last thing that worked
- Warm real_day_plans cache means stories red runs in 16 s pytest / 23 s wall from /tmp/wt-brc2.
