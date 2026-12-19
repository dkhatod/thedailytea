# curated-order-independence-1 — work log

**Wall clock:** 2026-12-19T04:24:04-05:00 → 2026-12-19T04:45:39-05:00 (-05:00)   **Commands:** 18 logged   **Guarded seconds:** ~1 500 s of corpus compose/probe
**Tip at start:** d04faa03d   **Tip at end:** final sha in report   **Files touched:** 8 tracked

## LOG

```jsonl
{"t": "2026-12-19T04:24:04-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/curated-order-independence-1 /tmp/wt-order1 lane/curated-oracles-repin-1", "exit": 0, "why": "base d04faa03d; corpus present"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_TEST_TIMEOUT_SECONDS=0 uv run pytest backend/tests/test_curated_rhythm_corpus_order.py::test_the_captured_days_compose_to_the_same_plan_in_either_order --timeout=0 -q (pre-patch)", "exit": 1, "why": "red on same corpus: room-wire-2026-12-02 8883c2c5 vs c69930ae, 39 pages/share 0.435897; 504.81 s"}
{"t": null, "stamp": "none", "cmd": "fast probe of real_cache.station_bundles with 2 distinct plans sharing name live-2026-11-28", "exit": 0, "why": "review-bundle collision: 2 input plans -> 1 output key; cached_compose day/variant/source args identical for distinct plans"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_TEST_TIMEOUT_SECONDS=0 uv run python /tmp/probe_order1.py", "exit": 0, "why": "product order-independence: 14 files keyed by path, forward vs reverse plan_mismatches 0, memo_key_mismatches 0; room-wire 4 distinct digests, live-28 two files one digest"}
{"t": null, "stamp": "none", "cmd": "mutate order_keys.day_rows to key by edition name; uv run pytest backend/tests/test_curated_order_keys.py -q", "exit": 1, "why": "guard bites: duplicate-name key fails 1; restored copy passes 1 in 0.09 s"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_TEST_TIMEOUT_SECONDS=0 uv run pytest order test --timeout=0 (post-patch first attempt, probe running in parallel)", "exit": 1, "why": "faulthandler Timeout (0:10:00) under contention; not an assertion; reran with faulthandler disabled"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_TEST_TIMEOUT_SECONDS=0 TDTOBS_FAULTHANDLER_SECONDS=0 uv run pytest backend/tests/test_curated_rhythm_corpus_order.py::test_the_captured_days_compose_to_the_same_plan_in_either_order --timeout=0 -o faulthandler_timeout=0 -q", "exit": 0, "why": "post-patch green on same corpus: 1 passed in 433.72 s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_order_keys.py backend/tests/test_curated_order_independence.py backend/tests/test_curated_cache_isolation.py backend/tests/test_curated_flow_memo.py -q", "exit": 0, "why": "15 passed in 2.74 s: guard + fast order/cache/memo owners"}
{"t": null, "stamp": "none", "cmd": "uv run ruff check ... && uv run ruff format --check ...", "exit": 0, "why": "changed tests clean and formatted"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=d04faa03d", "exit": 0, "why": "green for 3 changed files; context-map green; doc-freshness 1 pre-existing stale review-rubric warning"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base d04faa03d", "exit": 0, "why": "PASS: ruff/format/pyrefly/sizes 0 introduced, 0 pre-existing"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed d04faa03d --base d04faa03d", "exit": 0, "why": "3 changed files, 0 over budget, 0 over ceiling; test 70/70; 2 under-50 exempt"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed d04faa03d", "exit": 0, "why": "0 unmarked comments added"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base d04faa03d", "exit": 0, "why": "no seam touches detected"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py; uv run python scripts/context_map.py --write; --check", "exit": 0, "why": "rederive clean (concepts consumers +1, context map written/green)"}
{"t": null, "stamp": "none", "cmd": "uv run python harness/devx/worklog_lint.py", "exit": 0, "why": "own worklog green after prose and section 10"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "lander receipt only red (same stale suite/land receipt as base lane); checked before final report"}
```

## 1. Where I started, and why there
Worktree /tmp/wt-order1 from lane/curated-oracles-repin-1 @ d04faa03d; read the brief, docs/harness/HEAD.md, audit cluster 18 and the repin review followups. Skipped OptMem per brief. Corpus present.

## 2. The recon that paid, and the recon that did not
Paid: reading the order test beside review._corpus_plans showed 14 files but only 10 inner edition names: live-2026-11-28 (indices 4,5) and room-wire-2026-12-02 (indices 8,9,10,11). Reading flow/memo.py showed the compose memo is per request and content-keyed (style, facts, cuts, frame, step, settled, cut ends, goodbye, candidate/plan), never keyed by day or edition name. Reading real_cache.cached_bundle showed the review-bundle cache key is day+edition name, not file variant.
Did not pay: trying to redesign _real_days() tuple names (would turn test_curated_dev_review_corpus 22 bundle nodes into 30 and move station keys); kept the loader and keyed the order test by file path.

## 3. Decisions, and what decided them
- Product order-independence first: /tmp/probe_order1.py composed all 14 files in both orders keyed by path and recorded compose_key sequences per file; plan_mismatches 0 and memo_key_mismatches 0. No product compose bug, so no product code changed.
- Fixture fix: added tests/curated_fixture/order_keys.day_rows(paths, days) zipping sorted corpus paths with _real_days() strict=True; order test keys readings by path string, not name. File stays 70/70 lines.
- Determinism guard: fast test_curated_order_keys.py builds two files with the same edition name and asserts two rows and two distinct path keys; mutation to name key fails it.
- Review-bundle collision checked: station_bundles returns dict keyed by edition name (2 duplicate plans collapse to 1 key) and cached_compose receives identical day/variant/source args for distinct duplicate-name plans. Reported as pre-existing review-fixture collision; not fixed here because changing station keys/bundle semantics is outside the order test's class-C fix and would move existing bundle pins.

## 4. Dead ends, with their price
First post-patch untimed run started while the 9-minute probe shared the host and hit pytest faulthandler's default 600 s exit (10:00 wall, exit 1, no assertion). Reran with TDTOBS_FAULTHANDLER_SECONDS=0 and -o faulthandler_timeout=0: 433.72 s green. Rejected renaming _real_days names (would expand dev-review corpus nodeids and station bundles).

## 5. What I could not find
No product compose order-dependence and no memo/cache key collision inside flow.memo; the only duplicate-name collision found is the review-bundle cache/stations mapping, left as a stated finding.

## 6. Where I waited
Two long untimed corpus runs: pre-patch red 504.81 s (under contention) and post-patch green 433.72 s; the independent order probe also ~9 min wall because both passes share one process.

## 7. What I would delete, and what I would keep
Delete the name-keyed readings dict that hid duplicate variants; keep day_rows path key and its fast duplicate-name guard. Keep the probe script in /tmp (not committed, per no work notes in tree).

## 8. What I would tell the next lane, in three lines
Run the order test with TDTOBS_TEST_TIMEOUT_SECONDS=0, TDTOBS_FAULTHANDLER_SECONDS=0 and --timeout=0 -o faulthandler_timeout=0 on a loaded host. Duplicate corpus names are live-2026-11-28 (2 files) and room-wire-2026-12-02 (4 files); key by path, never name. Review bundles/cache still key by edition name and collapse duplicate files; fix that in a review-bundle lane if wanted.

## 9. Honest numbers
- Pre-patch red: 1 failed in 504.81 s (room-wire 8883c2c5... vs c69930ae..., 39 pages, share 0.435897; same audit signature).
- Post-patch green: 1 passed in 433.72 s (same corpus, untimed with faulthandler disabled).
- Order probe: 14 files/10 unique names; plan_mismatches 0, memo_key_mismatches 0; room-wire 4 distinct digests, live-28 2 files one digest; exit 0.
- Guard: mutation exit 1, restored 1 passed in 0.09 s; owning fast tests 15 passed in 2.74 s.
- Review-bundle collision probe: 2 input plans -> 1 output bundle key; cached_compose args identical; exit 0.
- Checks: verify-static-changed green 3 files; static_delta PASS; check_sizes 0 over; check_comments 0; seam 0; context-map green; rederive clean; worklog_lint 0 red; tip_audit expected lander-receipt-only red.
- Wall clock ~21 min per header; compose guarded seconds ~1 000 s (pre + post + probe wall ~25 min under host contention).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find`: `not_needed` — brief and audit named the test and files.
- `make explain`: `not_needed` — red came directly from the owning test assertion.
- `make cost`: `not_used` — no wide gate; long runs were bounded probes/tests only.
- `make verdict`: `not_run` — base red was reproduced and attributed in the audit.
- `make lanes`: `not_used` — all edits are in this lane's own worktree /tmp/wt-order1.
