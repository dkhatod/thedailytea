# curated-prune-levers-2-pass2 — work log

**Wall clock:** 2026-12-17T18:00-05:00 → 18:45-05:00   **Commands:** ~30   **Guarded seconds:** ~410
**Tip at start:** `b2e14d5ce` (lane) + `origin/land/final5` `682f0295c`   **Tip at end:** (this commit)   **Files touched:** 19
**Brief:** `harness-local/agent-workflow/briefs/curated-prune-levers-2-pass2.md`   **Review closed:** `harness-local/agent-workflow/reviews/curated-prune-levers-2.json`
**Worktree:** `/tmp/wt-cpl2p2` (branch `lane/curated-prune-levers-2-pass2`)

## LOG

```jsonl
{"t": "2026-12-17T18:01:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~18:03", "stamp": "derived", "cmd": "git fetch origin; git coworktree add -b lane/curated-prune-levers-2-pass2 /tmp/wt-cpl2p2 lane/curated-prune-levers-2; git merge origin/land/final5", "exit": 0, "why": "4 derived conflicts (STATE, docs/adr/README, census.json, tip_stamps) resolved --ours"}
{"t": "~18:05", "stamp": "derived", "cmd": "uv run python scripts/adr_index.py --write; uv run python scripts/rederive.py", "exit": 0, "why": "rederive refused size-pins: arrange.py merged 337 > budget 335 (final5 tightened it)"}
{"t": "~18:12", "stamp": "derived", "cmd": "trim arrange.py -> 334 lines; followups 2-4; edit test_curated_walk_reuse.py fixture", "exit": 0, "why": "moved candidates import to arrangement_offer (alias preserved), declined expression uses len(arrangement_offers)-len(candidates), prose denominators/paths and template docstring fixed"}
{"t": "~18:15", "stamp": "derived", "cmd": "uv run pytest backend/tests/test_curated_walk_reuse.py backend/tests/test_curated_walk_templates.py -q (mutations M1-M5, then baseline)", "exit": 0, "why": "every mutation red (delete declined credit, delete reused credit, step=0.0, step=0.5, restore best_at, candidates returns all offers); baseline 3 passed"}
{"t": "~18:18", "stamp": "derived", "cmd": "uv run pytest test_curated_walk_reuse test_curated_walk_templates test_curated_compose_plans test_curated_book test_curated_compose_db test_curated_cache_isolation test_curated_compose_page -q", "exit": 0, "why": "61 passed, 8 skipped (owning 3 + 5-file neighbour row 58)"}
{"t": "~18:20", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --changed origin/land/final5; static_delta --base origin/land/final5; harness.py check --fail-on-seam --base origin/land/final5", "exit": 0, "why": "6 files 0 over (arrange 334/334, search 359/359); static_delta PASS; seam gate passed (curated)"}
{"t": "~18:25", "stamp": "derived", "cmd": "git commit merge 62f83b718; rederive commit 69501c320", "exit": 0, "why": "merge + followups committed; derived concepts/census/projection quotes committed"}
{"t": "~18:27", "stamp": "derived", "cmd": "createdb -T dailytea_cpl2_1216 dailytea_cpl2p2_after; probe_prune.py 11..15 on final code", "exit": 0, "why": "fresh final-commit paired-after run: 57 composes/issue, 56 edition_items, p50 ~12.7 s; compared to _c_before editions 12..16"}
{"t": "~18:33", "stamp": "derived", "cmd": "tip_stamps.py --refresh (sabotage 211.7 s, parameter-proofs, scenarios 7.8 s, parity 11.8 s)", "exit": 0, "why": "all 4 walls green and recorded at 69501c320"}
{"t": "~18:38", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "every pin matches this tree (0 of 4 walls stale)"}
{"t": "~18:40", "stamp": "derived", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "69/70; the one red is the lander's land-suite receipt"}
{"t": "~18:41", "stamp": "derived", "cmd": "make log-lint", "exit": 2, "why": "own lane green; pre-existing reds are other lanes' tracked logs"}
```

## What changed, per review followup

- **Trim (merge-time drift):** `arrange.py` 337 -> **334 lines** (<= final5 budget 335; budget in
  `size_budgets.json` rederived to 334, never raised): redundant `candidates` alias def replaced by
  the import from `.arrangement_offer` (so `arrange.candidates` still exists, behaviour-identical).
- **Followup 1 (reuse-test blindness):** fake `compose_at` returns
  `paper.model_copy(update={"scale_step": step})` (crowned paper for the crown trial); `cost` makes
  the last of 3 steps cheapest so `best_at` picks a non-first step; `CastJudge.cast_pages` names page 1
  until crowned, so `crown_one_page` composes one pinned trial. Asserts the crown step and no repeated
  `(frame, candidate, step)`. 3 steps make allowance `int(22*.10)=2`; deleting either credit gives
  `int(19*.10)=1` (red). Tie test keeps 2 steps (allowance 1) so score-axis turns do not confound it.
- **Followup 2 (hardcoded -1/[:1]):** `arrange.walked` now computes
  `declined = len(arrangement_offers(seed, style)) - len(candidates(seed, style))` and
  `composed_calls += declined * len(steps)`; no behaviour change at the tip.
- **Followup 3 (prose denominators/paths):** 0/12 warm -> **0/10 warm** (0/12 with cold issue 0) in
  `arrangement_offer.py`, `test_curated_walk_reuse.py`, `composition-engine.md`, `decisions.md`;
  25/25 papers -> **50/50** in `decisions.md`;
  `search.arrangement_offers` -> **`arrangement_offer.arrangement_offers`** in the ADR and decisions;
  `flow/arrangement_offer.py` added to ADR Related.
- **Followup 4 (stale template docstring):** `test_curated_walk_templates.py:3` now reads
  **16 template candidates / 80 composes per issue** over five warm issues.

## Mutations (all red before restore)

| mutation | command | result |
|---|---|---|
| delete declined credit | `composed_calls += declined * len(steps)` removed | reuse test red (allowance 1 vs 2) |
| delete reused credit | `budget = int(composed_calls * 0.10)` | reuse test red (allowance 1 vs 2) |
| step = 0.0 in `search.crowns` | `step = 0.0` | reuse test red (`composed.step`) |
| step = 0.5 in `search.crowns` | `step = 0.5` | reuse test red (`composed.step`) |
| restore `best_at` in crowns | `_, step = best_at(...)` | reuse test red (repeats) |
| `candidates` returns all offers | remove `[:1]` | tie test red (`walked_maps`) |

Baseline after restore: `3 passed in 0.26s`.

## Page identity at the final commit

Fresh probe on final code (clone `dailytea_cpl2p2_after` from `dailytea_cpl2_1216`, issues 11..15,
editions 12..16; 57 composes/issue, 56 items) vs `_c_before` and `_c_after`:

- `edition_items` canonical sha `42885b817293...` identical **5/5** editions.
- `layout.candidate_budget` params identical in both frames on **5/5** editions.
- Against `_c_after` (same lane code): after normalising `edition_id`, `cut_id`, `binding` and
  `cut.<hash>` keys, **0 non-date diffs**, 0 tried diffs; the only raw diff left is the closing
  day word ("See you Thursday" vs "Friday") because the fresh probe ran on 17 Dec vs the saved pair's
  16 Dec.
- Against `_c_before` (base code): normalised diff is 2 `tried` per edition plus the day-word
  leaves (29 derived leaves/edition); 0 other plan diffs.

## Checks

- Owning + 5-file neighbour row: **61 passed, 8 skipped in 10.63s** (compose_db skips need
  TEST_DATABASE_URL).
- `check_sizes --changed origin/land/final5`: 6 files, **0 over budget/ceiling** (arrange 334/334,
  search 359/359).
- `static_delta --base origin/land/final5`: **PASS** (ruff/format/pyrefly/sizes 0 introduced).
- `harness.py check --fail-on-seam --base origin/land/final5`: **passed** (curated seam checks
  lint-imports + book/compose_plans tests).
- `rederive.py` clean tree: **every pin matches this tree**, 0 of 4 walls stale (walls green at
  69501c320: sabotage 55/55, parameter-proofs, scenarios 49, parity 76).
- `tip-audit --require-tip`: **69/70**, 0/4 walls stale; the one red is the lander's `suite green at
  this tree` receipt (read at `682f0295c`; the lander runs `make land-suite`).
- `make log-lint`: own lane green; exit 2 from pre-existing reds in other lanes' tracked logs.

## 10. Tools I did not use, and why

| verb | why |
|---|---|
| `make find` | not_needed — brief/review named the files |
| `make explain` | not_needed — brief/HEAD named the gates |
| `make cost` | not_needed — heaviest sabotage 211.7 s; probe issues capped 150 s |
| `make verdict` | not_run — no merge or land in this lane |
| `make lanes` | not_used — own worktree, no shared-file edit |
