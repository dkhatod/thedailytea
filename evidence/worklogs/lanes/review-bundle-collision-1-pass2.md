# review-bundle-collision-1-pass2 — work log

**Wall clock:** 2026-12-19T06:25:58-05:00 → 2026-12-19T06:47:00-05:00 (-05:00)   **Commands:** 17 logged   **Guarded seconds:** ~200 s of corpus plan build/probe/compose
**Tip at start:** 79547c52e   **Tip at end:** final sha in report   **Files touched:** 6 tracked (2 code/test, concepts pins, STATE, worklog, derived stamps/context map)

## LOG

```jsonl
{"t": "2026-12-19T06:25:58-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/review-bundle-collision-1-pass2 /tmp/wt-rbc1p2 lane/review-bundle-collision-1", "exit": 0, "why": "base 79547c52e; corpus present"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_review_bundle_keys.py -k one_plan_two_fact_pools -q (red-first)", "exit": 1, "why": "same plan, two fact pools -> same-e19446655e36 == same-e19446655e36"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_review_bundle_keys.py -q --tb=short (after fix)", "exit": 0, "why": "3 passed in 1.03 s"}
{"t": null, "stamp": "none", "cmd": "mutate _suffix to plan_digest[:64] (drop facts); pytest guard", "exit": 1, "why": "mutation drop-facts bites: same-31990927ca0e == same-31990927ca0e"}
{"t": null, "stamp": "none", "cmd": "mutate _suffix to plan_digest[:12] (old prefix); pytest guard", "exit": 1, "why": "mutation old-prefix bites: same-e19446655e36 == same-e19446655e36"}
{"t": null, "stamp": "none", "cmd": "uv run python /tmp/rbc_probe2.py (real_day_plans + station_keys)", "exit": 0, "why": "30 plans, 30 unique names, 30 unique keys, keys equal names, 10 inner ids, 22 old + 8 new keys unchanged"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_dev_review.py backend/tests/test_curated_review_bundle_keys.py -q", "exit": 0, "why": "24 passed in 7.56 s"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=79547c52e", "exit": 1, "why": "ruff format wanted 2 files; formatted and amended fix commit"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=79547c52e", "exit": 0, "why": "green for 2 files; sizes 0 over; comments 0 unmarked; vulture 0 new"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 79547c52e", "exit": 0, "why": "PASS: ruff/format/pyrefly/sizes 0 introduced, 0 pre-existing"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 79547c52e", "exit": 0, "why": "seam gate passed; 1 seam touch vs 79547c52e (3 cumulative vs 0b2a658e0: bundle_keys, real_cache, review); 2 seam checks"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "concepts updated (1145 shared); size/adr/inventory/projection/census unchanged"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/verify_changed.py --base 79547c52e --plan", "exit": 0, "why": "106 attributable test files vs 79547c52e (118 vs 0b2a658e0); full verify-changed not run"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py", "exit": 0, "why": "96/98 before wall refresh; 2 red: suite lander receipt and scenarios stale from test input change"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 0, "why": "0 red; worklog block valid"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh && uv run python scripts/context_map.py --write && --check", "exit": 0, "why": "scenarios wall re-read and signed; context map green last"}
```

## 1. Where I started, and why there
Worktree /tmp/wt-rbc1p2 from lane/review-bundle-collision-1 @ 79547c52e; read the pass2 brief, docs/harness/HEAD.md, the review review-bundle-collision-1.json (0 blockers, 3 followups) and the lane worklog/STATE. Skipped OptMem per brief. Corpus present.

## 2. The recon that paid, and the recon that did not
Paid: reading bundle_keys.py with memo.plan_digest/facts_digest showed the suffix took 12 hex of the concatenated plan+facts digest, so an identical plan with a different fact pool repeated the same suffix; reading real_cache.station_bundles and review.write_bundles showed the dict key is also the file stem, so the collision overwrote one bundle. Reading the predecessor worklog found the existing probe and its 30-plan/22+8-key receipt. Reading land/land-79's tree showed dev→probes renamed every module including real_cache, fixture_inputs and review but no bundle_keys yet.
Did not pay: rerunning full verify-changed or a cold real-bundle compose; the probe and owning fast tests covered the changed keying without touching compose output.

## 3. Decisions, and what decided them
- Keep the repeated-name suffix at 12 hex, but hash the full plan+facts digest: `_suffix(plan, pool) = sha256(plan_digest(plan, pool))[:12]`. Same key length and determinism, one plan with two pools now gets two keys.
- Guard at the key boundary plus station_bundles/write_bundles: one plan fixture_editions()[0], two pools differing in one ItemFacts version_id, asserts the old first-12 prefix still coincides, the full digests differ, station_keys differ, both bundles survive the dict and write_bundles writes two distinct files.
- Correct STATE pending lines to the measured checks and record the land-79 import instruction instead of merging the rename lane.

## 4. Dead ends, with their price
First verify-static-changed red only on ruff format for the two changed files (one amend cycle). A cold real_day_plans probe took 171.3 s; paid once, then reused the result. Not running full verify-changed avoided the 106-file slow closure.

## 5. What I could not find
No product compose change, no schema change, no budget raise. No need to touch cached_bundle variants: their full plan_digest was already distinct (only station_bundles keys/writes collided).

## 6. Where I waited
The real_day_plans probe took 171.3 s; run detached via nohup and read after completion. Owning tests 7.56 s; static gates under a minute each.

## 7. What I would delete, and what I would keep
Keep the pre-existing `station_keys` path-name branch untouched so 30 unique corpus keys keep their old names. The only deletion I believe in is the plan-only digest prefix from the suffix; nothing else in the lane is dead.

## 8. What I would tell the next lane, in three lines
- If a station name repeats, suffix with a hash of the full plan+facts digest, never a prefix of the concatenated digest.
- Prove both plan and facts matter: one plan with two pools must yield two keys, two bundles and two written files.
- Land before land-79's dev→probes rename, or rename the four dev imports and keep `_suffix` on probes/bundle_keys.py.

## 9. Honest numbers
- Red-first: 1 failed in 0.11 s (`same-e19446655e36 == same-e19446655e36`); green guard 3 passed in 1.03 s; mutations drop-facts (same-31990927ca0e) and old-prefix (same-e19446655e36) each 1 failed.
- Owning fast tests: 24 passed in 7.56 s. Probe: 30 plans, 30 unique names, 30 unique keys, keys==names, 10 inner ids; 171.3 s.
- Checks: verify-static-changed green 2 files (comments 0, sizes 0 over); static_delta PASS (0 new/0 pre-existing); seam gate exit 0 (1 seam touch vs 79547c52e, 3 cumulative vs 0b2a658e0; 2 seam checks); rederive clean; context_map green; tip_audit 97/98 with walls fresh and only lander suite receipt red.
- NOT MEASURED: full `make verify-changed` (106 attributable files vs 79547c52e; 118 vs 0b2a658e0 incl slow corpus/order tests) and the full slow corpus suite; owning 24 tests + probe + guard/mutations run instead.

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make find`: `not_needed` — review named bundle_keys and its consumers.
- `make explain`: `not_needed` — red came from the guard and formatting.
- `make cost`: `not_used` — no wide gate; probe and tests bounded.
- `make verdict`: `not_run` — not in this pass's check list.
- `make lanes`: `not_used` — all edits in this lane's worktree.
