# review-bundle-collision-1 — work log

**Wall clock:** 2026-12-19T05:20:20-05:00 → 2026-12-19T06:03:00-05:00 (-05:00)   **Commands:** 19 logged   **Guarded seconds:** ~1 100 s of corpus plan build/probe/compose
**Tip at start:** 0b2a658e0   **Tip at end:** final sha in report   **Files touched:** 13 tracked

## LOG

```jsonl
{"t": "2026-12-19T05:20:20-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/review-bundle-collision-1 /tmp/wt-rbc1 lane/curated-order-independence-1", "exit": 0, "why": "base 0b2a658e0; corpus present"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_review_bundle_keys.py -q (red-first)", "exit": 1, "why": "2 plans sharing live-2026-11-28 -> 1 bundle key; only material-morning composed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_review_bundle_keys.py -q (after fix)", "exit": 0, "why": "2 bundle keys, 2 distinct cached_compose variants, 2 cache entries, both edition ids"}
{"t": null, "stamp": "none", "cmd": "mutate bundle_keys.station_keys to key by name; pytest guard", "exit": 1, "why": "mutation 1 bites: len(bundles) 1 != 2"}
{"t": null, "stamp": "none", "cmd": "drop plan_digest from cached_bundle variant; pytest guard", "exit": 1, "why": "mutation 2 bites: second plan reused first bundle; edition ids equal"}
{"t": null, "stamp": "none", "cmd": "uv run python /tmp/rbc_probe.py (real_day_plans)", "exit": 0, "why": "30 plans, 30 unique names, 10 inner edition ids; 22 old keys kept + 8 duplicate-path keys added"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_dev_review.py backend/tests/test_curated_review_bundle_keys.py -q", "exit": 0, "why": "23 passed; tag pin updated to -desks for refetched path stem"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_dev_review_corpus.py::test_no_captured_day_is_dropped_for_a_fixture -q", "exit": 0, "why": "1 passed in 6.12 s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_dev_review_corpus.py::test_a_real_day_is_a_bundle_of_its_own_kind[live-2026-11-28-repaired] -q", "exit": 0, "why": "real duplicate path composes under its own key in 22.37 s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_dev_review_corpus.py --collect-only -q", "exit": 0, "why": "42 nodes: 30 PRIVATE_BUNDLES (was 22), 10 PRIVATE, 2 others"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/verify_changed.py --base 0b2a658e0 --plan", "exit": 0, "why": "117 attributable test files; full verify-changed not run (time/memory gap)"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=0b2a658e0", "exit": 1, "why": "only context-map STALE; context map written then checked green"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 0b2a658e0", "exit": 0, "why": "PASS: ruff/format/pyrefly/sizes 0 introduced"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 0b2a658e0", "exit": 0, "why": "7 changed files, 0 over budget, 0 over ceiling; real_cache 222/222, desk_provenance 45/45"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed 0b2a658e0", "exit": 0, "why": "0 unmarked comments added"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 0b2a658e0", "exit": 0, "why": "gated curated seam gate passed; 2 seam checks executed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "concepts + size pins written; report/stamps green at final code sha"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --write && --check", "exit": 0, "why": "context map written and green"}
```

## 1. Where I started, and why there
Worktree /tmp/wt-rbc1 from lane/curated-order-independence-1 @ 0b2a658e0; read brief, docs/harness/HEAD.md, the prior review followups and worklog. Skipped OptMem per brief. Corpus present: 14 real files/10 inner names plus 2 refetched files.

## 2. The recon that paid, and the recon that did not
Paid: reading real_cache.cached_bundle beside review._edited_day/_corpus_plans showed the station name was edition_id+tag (inner name), so duplicate files collapsed in station_bundles dict and cached_compose variant had no plan/facts digest; reading compose_days._cached_once showed variant only reaches engine_sha, so duplicate names hit one cache entry and the second plan reused the first bundle. Reading desk_provenance.named_source_desks showed name suffixes already strip -desks. Reading context_map/rederive showed generated pins move with consumer counts.
Did not pay: moving the desks wrapper into desk_provenance grew it 45->52 and forced a budget raise; restored desk_provenance and kept real_cache at 222/222 by one top-level bundle_keys import and dropping two old unmarked comments.

## 3. Decisions, and what decided them
- Station plan names now come from the file path (`review._edited_day(..., key=p.stem)`), keeping plan.edition_id the day's inner name so product/compose content is unchanged; refetched uses tag `-desks` so existing keys stay identical.
- `cached_bundle` derives day by stripping `-desks` only and includes `plan_digest(plan, pool)` in the station variant; source lookup matches the path stem, fixing repaired/refetched source resolution.
- `station_bundles` names unique paths unchanged and suffixes only repeated names with `plan_digest[:12]`; cached_bundle still receives the base name so source lookup works. Distinct plans sharing a name yield two keys, two variants, two cache entries.
- Guard tests: station keys/cached_compose count/variant/cache dirs/edition ids plus `_unclashing` preservation; `_corpus_plans` passes path stems not inner names. Red-first failed 1==2, both mutations fail.
- `cached_plans` day namespace bumped to `__real_day_plans_by_path__` so an old plan pickle keyed by name cannot answer.

## 4. Dead ends, with their price
Moving `_named_source_desks` to desk_provenance cost one rederive cycle and a budget raise; reverted. Trying to run full `verify-changed` would select 117 test files (corpus/slow included); stopped at `--plan`.

## 5. What I could not find
No product compose order or content change: flow.memo.compose_key is content-keyed and review output keys only moved for duplicate corpus paths. No tracked review evidence file needed hand editing; writer outputs were regenerated by rederive/context_map.

## 6. Where I waited
The real_day_plans probe took 178.9 s (cold plan layer) before returning 30 plans/30 names/10 inner ids; the repaired-day real bundle node took 22.37 s.

## 7. What I would delete, and what I would keep
Deleted the two old explanatory comments in real_cache and the `-refetched-desks` special-case suffix. Keep `bundle_keys.py` small (24 lines) as the single owner of station key/digest identity; keep `plan_digest` on flow.memo.MeasureMemo so plan and facts share the product's canonical digest.

## 8. What I would tell the next lane, in three lines
- Station bundle keys must be file-path based; never key by inner edition name.
- Put plan/facts digest in the compose variant; cache hit on two plans is an overwrite.
- Budgets are at the ceiling: new helper modules under 50 lines avoid moving recorded budgets.

## 9. Honest numbers
- Red-first: 1 failed in 1.27 s (len(bundles) 1 == 2, only material-morning).
- Green guard: 2 passed in 1.25 s; mutations: key-by-name 1 failed in 1.25 s, drop-digest 1 failed in 1.30 s.
- Owning fast tests: 23 passed in 10.91 s; corpus no-drop node 1 passed in 6.12 s; repaired-day bundle node 1 passed in 22.37 s; corpus collection 42 tests in 4.40 s.
- Real probe: 30 plans, 30 unique names, 10 unique plan edition ids; 8 new distinct keys for live-2026-11-28-repaired and room-wire-mid/one/quiet (+/-desks).
- Checks: static_delta PASS; check_sizes 0 over/0 ceiling; check_comments 0; seam gate exit 0; rederive clean; context_map green; tip_audit run separately.
- NOT MEASURED: full `make verify-changed` (117 attributable test files incl slow corpus/order tests) and full slow corpus suite (30 bundle nodes cold compose); one repaired duplicate node + fast review tests run instead.

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make find`: `not_needed` — brief and review named the files.
- `make explain`: `not_needed` — red came from the guard assertion.
- `make cost`: `not_used` — no wide gate; long runs were bounded probes and single nodes.
- `make verdict`: `not_run` — not in this lane's check list.
- `make lanes`: `not_used` — all edits are in this lane's own worktree.
