# STATE — lane/curated-order-independence-1

- Worktree /tmp/wt-order1 from lane/curated-oracles-repin-1 @ d04faa03d; OptMem skipped.
- DONE: product order-independence probe (14 files keyed by path; forward/reverse plan_mismatches 0, memo_key_mismatches 0); order test keys by file path via tests.curated_fixture.order_keys.day_rows (70/70 lines); fast duplicate-name guard test (mutation 1 failed, restored 1 passed).
- PRE/POST: base red 504.81 s (room-wire 8883c2c5 vs c69930ae, 39 pages, share 0.435897; same audit signature); patched untimed green 433.72 s (TDTOBS_TEST_TIMEOUT_SECONDS=0 TDTOBS_FAULTHANDLER_SECONDS=0 --timeout=0 -o faulthandler_timeout=0).
- REVIEW BUNDLE COLLISION checked: station_bundles 2 duplicate-name plans -> 1 key; cached_compose day/variant/source args identical for distinct plans; reported, not changed here.
- CHECKS: verify-static-changed green 3 files; static_delta PASS; check_sizes 0 over/0 ceiling; check_comments 0; seam 0; context-map green; rederive clean; worklog_lint 0 red; tip_audit suite receipt stale only.
- NEXT: final commit, rederive on clean tree, final context_map --check, report final sha. No merge/push.
