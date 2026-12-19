# STATE — lane/curated-order-independence-1

- Worktree /tmp/wt-order1 from lane/curated-oracles-repin-1 @ d04faa03d; OptMem skipped.
- DONE: order test keys corpus days by file path via tests.curated_fixture.order_keys.day_rows (70/70 lines); fast duplicate-name guard test; pre-patch red at 504.81 s (room-wire 8883c2c5 vs c69930ae, 39 pages, 0.4359); probe and post-patch untimed run in flight.
- Review-bundle collision check: station_bundles keyed by edition name collapses duplicate files (2 plans -> 1 key) and cached_compose args identical for distinct plans; reported, not changed here.
- Checks so far: ruff clean/formatted; check_comments 0 unmarked; check_sizes changed 3 files 0 over/0 ceiling; guard mutation fails 1 then restored pass 1.
- NEXT: collect probe result, run post-patch untimed order test, run static_delta/seam/context_map/rederive/tip_audit/worklog_lint/verify-static-changed, finish worklog/STATE, final commit, no merge/push.
