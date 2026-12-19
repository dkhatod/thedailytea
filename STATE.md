# STATE — lane/curated-phone-layout-truth-1-pass2

- Worktree /tmp/wt-phone1p2 from lane/curated-phone-layout-truth-1 @ aa8d97899; base commit for checks aa8d97899.
- DONE: page_hashes re-pin for COLOPHON_FOOT_AIR_PX 26 -> 12 (quiet a4 pages[2] colophon 4->3 + reading_order; watching a4 pages[6] colophon; watching phone pages[8]/[9] colophon + reading_order), design record in docs/decisions.md + test_page_hashes.py docstring; plate_page ownership guard over all 22 real bundles with per-entity addresses, paper-art accounting (95 paper / 446 owned) and bundle->pool match; owned() orientation fixed + w_9999 mutant test; shape corpus stale LEGACY_UNMEASURED_CROP text updated + 95/6/398/42 census assert; _can_dominate narrowed to missing shape/px + guard test.
- MUTATION PROOFS: plate_page reverted to d04faa03d -> ownership test fails at live-2026-11-28-events-desks/a4 p21 (owner 02b3fa69, sibling anime cover); owned() reversed -> w_9999 test fails; both restored.
- TESTS: owning modules 55 passed, 1 xfailed in 534.25 s (warm cache, untimed: --timeout=0 + TDTOBS_TEST_TIMEOUT_SECONDS=0); test_page_hashes 7 passed; new cover admission test passed.
- NEXT: final checks (verify-static-changed BASE=aa8d97899, static_delta --base aa8d97899, seam, context_map --check, rederive, tip_audit --require-tip, worklog_lint, check_comments --changed).
- CHECKS so far: check_sizes --changed 0 over budget (lowered rows renditions 390, shape_corpus 140, real_pictures 192); ruff/ruff format/pyrefly green on changed files; worklog_lint 0 red.
- NOTE: land/land-79 tip 03e32b06a page_hashes == base and our diff keeps its findings digests; on a trial merge quiet a4 agrees, watching a4/phone drift at findings/ledger/pages/score on land-79 alone (pre-existing).
