# STATE — lane/backend-reds-at-land77-1

## Done (in progress)
- Floor 8b4a44baa; fresh clone /tmp/fresh-br77 at 8b4a44baa with migrated dailytea_br77_test
  (fast) and dailytea_br77_slow (slow) baselines running detached to /tmp/br77-fast-before.log
  and /tmp/br77-slow-before.log.
- Fixed so far in /tmp/wt-br77 (owning tests green except new full-suite findings):
  stale `UPDATE profiles SET composer` in test_edition_read_path; stale
  `pin_legacy_composer` + covers + outlet-on-item in source_plugin DB tests; stale
  `pay_owed_for_paper` patch -> `pay_background`; `owed_rows` now walks every slot via
  `owed_addresses`; weak ETag/304 restored on list/detail/cuts via `http_caching.etag_body`;
  plan routes guard `readable_edition`; `ComposeService.compose` checks `request_key`
  before plan/hook; `_whole_from` split to `picture_whole.py` with `ResponseTooLargeError`
  -> `Decoded(refused=True)`; fake compose signatures accept `after_plan`;
  `test_picture_page_need` uses `CURRENT_VERSION`. Sizes 0 over (splits: compose_key,
  edition_readable, picture_whole).

## Next command
- Read baseline logs, finish any remaining reds, then clone final commit to /tmp/fresh-br77-after
  with fresh DB and run fast + slow suites; run verify-changed, sizes, static delta, seam,
  rederive, tip-audit, log-lint; write worklog + review.

## Last thing that worked
- Worktree targeted suite (9 files incl. slow) 58 passed in 14.7s; source_plugin 2 passed 38s.
