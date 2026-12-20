# curated-test-framework-1-pass2 — work log

**Wall clock:** 2026-12-20T08:14:06Z → (open)   **Commands:** ~25   **Guarded seconds:** focused tests 2.99–5.59 s; static delta ~6 s
**Tip at start:** 72062f2d3   **Tip at end:** map commit follows this log   **Files touched:** 5 vs 72062f2d3 (semantic.py, test_curated_semantic_framework.py, curated-test-framework-1.md, this worklog, context map)

## LOG

```jsonl
{"t": "2026-12-20T03:14:06-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=898b9f10f", "exit": 1, "why": "reproduced blocker 1: context-map STALE (orphan_bytes differs from tree)"}
{"t": null, "stamp": "none", "cmd": "uv run python -c 'reason_codes(desk_night().editorial)'", "exit": 0, "why": "reproduced blocker 2: missing route.selected, route.rung, art.form_*, cut.full; confirmed desk_night has route/routes/forms/cut"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_semantic_framework.py -q (new red-first reason tests)", "exit": 1, "why": "red-first: 2 failed, 10 passed in 1.72s on missing nested contract reasons"}
{"t": null, "stamp": "none", "cmd": "uv run python -c 'slack_mismatches per scene'", "exit": 0, "why": "quiet news#2 0 vs 48 px; phone six pages recorded 42 px less than measured (margin_bottom 60 vs body inset bottom 18)"}
{"t": "2026-12-20T08:16:30Z", "stamp": "observed", "cmd": "uv run pytest <4 focused files> -q --durations=5", "exit": 0, "why": "19 passed in 5.59s after nested reason fix and slack guard; cold first run"}
{"t": "2026-12-20T08:16:30Z", "stamp": "observed", "cmd": "TDT_* corpus absent uv run pytest <4 focused files> -q", "exit": 0, "why": "19 passed in 2.44s with private corpus paths absent"}
{"t": "2026-12-20T08:16:30Z", "stamp": "observed", "cmd": "make verify-static-delta BASE=898b9f10f", "exit": 1, "why": "caught introduced ruff I001 import order in new test imports; fixed with ruff check --fix"}
{"t": "2026-12-20T08:17:35Z", "stamp": "observed", "cmd": "uv run pytest <4 focused files> -q", "exit": 0, "why": "19 passed in 3.66s"}
{"t": "2026-12-20T08:17:42Z", "stamp": "observed", "cmd": "TDT_* corpus absent uv run pytest <4 focused files> -q", "exit": 0, "why": "19 passed in 2.99s"}
{"t": "2026-12-20T08:17:48Z", "stamp": "observed", "cmd": "make verify-static-delta BASE=898b9f10f", "exit": 0, "why": "static_delta PASS: 0 introduced/preexisting across ruff, format, pyrefly, sizes"}
{"t": "2026-12-20T08:18:10Z", "stamp": "observed", "cmd": "make check-sizes-changed BASE=898b9f10f", "exit": 0, "why": "6 changed files checked, 0 over budget, 0 over ceiling"}
{"t": "2026-12-20T08:18:12Z", "stamp": "observed", "cmd": "make check-comments ARGS='--changed 898b9f10f'", "exit": 0, "why": "0 unmarked comments added"}
{"t": "2026-12-20T08:18:12Z", "stamp": "observed", "cmd": "uv run ruff check/format --check && uv run pyrefly check <6 python files>", "exit": 0, "why": "ruff and format clean; pyrefly 0 errors"}
```

## 1. Reframe + Ambition

The goal beyond closing two blockers is a plan reader that cannot silently lose a stated reason as contracts grow. Reframe: the blocker was not a missing list of fields but an extraction that mirrored only the plan's top level while reasons live at every contract depth. Depth was used: the outside judges are the contract types themselves (recursive model walk over every `Reason` instance, cross-checked against a runtime contract dump), the red-first pytest failure showing missing codes, and the committed context-map check at the final tip. Altitude/Range were skipped as the scope is bounded close-out; Speed skipped.

## 2. Fixes

- **Stale context map (blocker 1):** `evidence/context-map.json` is regenerated with `scripts/context_map.py --write` after every final tracked worklog/test/source edit, committed as the last commit, and `make verify-static-changed BASE=898b9f10f` rerun at the final tip.
- **Nested contract reasons (blocker 2):** `semantic.structured_reasons` now walks any `CuratedModel` contract depth (models, mappings, lists/tuples) and yields every `Reason` instance, so `Feature.also[].reason`, `Feature.cut.reason`, `Feature.quotes.reason`, `ArtDirection.forms/.route/.routes` reasons, and nested `PagePlan` reasons (`printed_bodies`, `score`, `picture_scale`) are all read. Red-first tests on `desk_night()` assert `route.selected`, `route.rung`, all five `CAPABILITY_CODES` (`art.form_plane/fill/scale/palette/kicker`), `cut.full`, and nested page-plan codes `art.rendition`, `editor.lead_eligible`, `layout.score_order`; a second test adds `AlsoLine`/`QuoteDisplay` reasons and proves exact param filtering plus an unknown-code empty result (no false positives).
- **Slack guard follow-up:** `test_synthetic_nights_compose_all_scenes_without_private_corpus` no longer checks only `isinstance(..., tuple)`; it asserts the exact known `SlackMismatch` tuple per scene (desk/media empty, quiet `news#2` 0 vs 48 px, phone six pages each recorded 42 px less than measured). Root cause is named honestly: phone builders record against frame `margin_bottom_px` 60 while critic `measured_slack` uses the body role inset bottom 18; quiet `news#2` closed end-panel page records 0 against measured 48. No product behavior changed.
- **Worklog drift + caveat:** corrected the prior worklog to 9 files touched, stated that `test_curated_open_from_the_page.py` imports no semantic helper (only `test_curated_page_end_slack.py` and new `test_curated_open_observed_targets.py` consume them), documented the quiet slack mismatch, and added the `page_identities` caveat: an inserted page within one desk renumbers that desk's later ordinals, so desk#ordinal survives shifts outside a desk, not intra-desk insertion.

## 3. Measured effect and limits

- Focused four files: 19 passed in 3.66 s warm (2.99 s corpus-absent; first cold 5.59 s / 2.44 s corpus-absent). `make verify-static-delta BASE=898b9f10f` PASS (0 introduced), `check-sizes-changed` 0 over budget/ceiling, comments 0 unmarked, ruff/format/pyrefly clean, `log-lint` tracked logs 0 red.
- Limits: phone/quiet recorded-slack discrepancies remain product contract findings pinned exactly as known mismatches, not fixed here; corpus-backed station compose (>120 s) still unmigrated; full suite not run.

## 4. Friction

- The context-map gate depends on orphan markdown byte sizes, so any final worklog edit invalidates the committed map; pass2's reorder (all worklog edits -> regenerate map -> commit map last -> rerun gate) is the smallest safe sequence.

## §10 Tools I did not use

- `make verdict` — not_run (no merge/owner lake requirement in this lane)
- `make lanes` — not_used (owned files disjoint)
- `make explain` — not_used (focused fixture/helper tooling only)
- `make cost` — not_used (not needed for this test-only lane)
