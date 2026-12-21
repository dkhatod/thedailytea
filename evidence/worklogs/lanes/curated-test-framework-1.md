# curated-test-framework-1 — work log

**Wall clock:** 2026-12-20T07:58:43Z → 2026-12-20T08:05:00Z   **Commands:** ~35   **Guarded seconds:** focused tests 3.6–15 s; static gate 15 s
**Tip at start:** 898b9f10f   **Tip at end:** final lane commit follows this log   **Files touched:** 9 (2 fixture modules + 1 tracked JSON input + 2 new test files + 2 migrated test files + worklog + context map)

## LOG

```jsonl
{"t": "2026-12-20T07:58:43Z", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_desk_paper_truth.py -q --durations=8", "exit": 2, "why": "measured >120 s on corpus-backed station compose; stopped and chose fast corpus-free exact-pin migrations instead"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_pour_rundown.py -q", "exit": 0, "why": "inspected fast exact-pin candidates"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_open_from_the_page.py -q --durations=5", "exit": 0, "why": "baseline 6 tests in 1.22 s before migration"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_semantic_framework.py -q --durations=5", "exit": 0, "why": "10 passed in 13.16 s before synthetic-night cache; 1.74 s after cache"}
{"t": null, "stamp": "none", "cmd": "TDT_CORPUS_DIR=/nonexistent/tdt-corpus TDT_REFETCHED_CORPUS=/nonexistent/tdt-refetched TDT_MEASURED_CORPUS=/nonexistent/tdt-measured uv run pytest <4 focused files> -q", "exit": 0, "why": "17 passed in 3.87 s with private corpus absent"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=898b9f10f", "exit": 0, "why": "6 changed python files green incl sizes 0 over, comments 0 unmarked, context-map green"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=898b9f10f", "exit": 0, "why": "static_delta PASS: 0 introduced/preexisting across ruff, format, pyrefly, sizes"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --write && make log-lint && make verify-static-changed BASE=898b9f10f", "exit": 0, "why": "context map regenerated for new files; log-lint 264 tracked logs 0 red; static gate green 6 python files"}
```

## 1. Reframe + Ambition

The goal beyond the request is not a bigger test library: it is tests that name the product promise (home, reference, slack, structured reason) and stay true when an unrelated page is inserted. Reframe correction from Astra: expected eligibility/destination data belongs to curated-eligibility-freeze-1; this lane owns tiny tracked inputs plus OBSERVED home/reference extraction, with no second winner algorithm. Depth and Range were used (contract rows and the critic's own printed/slack authorities as outside judges); Speed was skipped. Outside judge: focused pytest probes that stay green under page-number shifting and red on four named mutations, plus the static delta gate.

## 2. Helper API / usage

- `tests/curated_fixture/synthetic.py`: `synthetic_night(scene)` with `SCENES = ("desk","media","quiet","phone")`, plus `desk_night/media_night/quiet_night/phone_night`. Inputs are the tiny tracked `synthetic_nights.json`; each night returns a deep copy (cache hit ~11 ms/copy; cold desk compose 569 ms). No private corpus import.
- `tests/curated_fixture/semantic.py`: `page_identities(plan)` / `pages_of_desk` (desk#ordinal, fallback role#ordinal; an inserted page within one desk renumbers that desk's later pages, so identities are for shifts outside a desk, not intra-desk insertion), `observe(plan, facts)` returning `Observation(homes, references, targets, decorative)`, plus `observed_homes/references/targets/decorative`, `duplicate_primary_homes`, `observed_scopes`, `observation_opens`, `reference_problems`, `open_target_problems`, `slack_mismatches` (reuses critic `measured_slack` and its tolerance), and reason helpers `structured_reasons`, `reasons_matching`, `has_reason`, `reason_codes`.
- Observed identity fields: Home(item_id, version_id, kind body/band/more, primary, page identity, page_n, desk, section, print_class, label); Reference(target_item, target_version_id, source_page, kind refs/page_ref/open, open_target, target_page, page_ref, label, url); Target(item_id, version_id, opening_target, opening_kind, page_ref, target_page, url, source_item_id, source_page, label); Decorative(item_id, version_id, page, group, primitive_type). Raw item_id+version_id are kept so coverage joins via `opaque_item_key`.
- Usage example: `night = quiet_night(); obs = observe(night.page_plan, night.facts); assert not duplicate_primary_homes(obs); assert not reference_problems(night.page_plan, night.facts)`.
- Migrated sample (fast exact-pin tests): `test_curated_page_end_slack.py` uses `page_identities` + `slack_mismatches`; new `test_curated_open_observed_targets.py` uses observed targets/page identities for the head and title-card tests, and is the second helper consumer. `test_curated_open_from_the_page.py` lost those tests to the new file and keeps its contents/feature pointer tests unchanged, importing no semantic helper. The corpus-backed desk_paper_truth test was left untouched (measured >120 s; not worth the lane cost).

## 3. Red-first probes (all in `test_curated_semantic_framework.py`)

- Pure page-number shift: insert a leadin page, renumber every page and refs/page_ref; semantic home identities, scopes, reference checks and slack stay green while the old page-number pin would change.
- Real behavior change: moving `desk-a6` from More to a body band changes observed scope more→body under the same helpers.
- Duplicate masked by deskless home: copying a row primitive onto a deskless page yields two primary homes and `duplicate_primary_homes == ("desk-a1",)`.
- Decorative-only ID: removing the print and adding a note-bearing primitive leaves no home, records a Decorative, and reference_problems names the dangling refs.
- Swapped same-URL targets: two distinct items sharing `https://example.test/shared-target`; swapping their open targets keeps URLs equal but flips target identities and makes `open_target_problems` red.
- Hidden band leak: hidden item's allowed {"more"} vs observed {"body"} (band increments body scope) is rejected.

## 4. Measured effect and missing coverage

- Before/after test time: helper+probe suite 13.16 s → 1.74 s after caching synthetic nights; 4 focused files 17 passed in 3.67 s (3.87 s corpus-absent). Original open-from-page 6 tests 1.22 s; migrated split 6 tests 1.47 s. Synthetic desk cold compose 569 ms vs cached copy 11.37 ms.
- Missing: recorded slack disagrees with critic measured_slack on two synthetic scenes (existing contract discrepancies exposed, not hidden): quiet `news#2` records 0 vs measured 48 px on the closed end-panel page, and six phone pages record exactly 42 px less than measured because their builders use frame margin_bottom 60 where measured_slack uses the body inset bottom 18; the synthetic guard now asserts that exact expected mismatch set per scene. Real-corpus station compose / 12-frame oracle join not run here (>120 s); actual Svelte reader keyboard flow is eligibility lane's target proof; observed extraction uses critic printed_policy (no parallel policy) so a same-class duplicate inside one feature stream is treated as continuation except for our primary-home rule and probes.

## 5. Decisions / dead ends

- Kept `keyed_pages`/baseline untouched (DX P0 lane owns it); implemented page identities in the fixture helper so tests can consume them without a corpus import.
- Chose fast non-corpus exact-pin tests after stopping the >120 s station test; no page-pin file was force-repinned or weakened.
- Split migrated open-target tests into their own file to stay under the existing file's size budget (108 lines vs 176 budget) rather than raising or compressing the budget.
- Naming lane tip 7160cb444 checked: all imported module paths remain valid; no files it touched were edited.

## §10 Tools I did not use

- `make verdict` — not_run (no merge/owner lake requirement in this lane)
- `make lanes` — not_used (owned files disjoint; coordinated directly with naming and eligibility lanes)
- `make explain` — not_used (focused test tooling only)
- `make cost` — not_used (not needed for this test-only lane)
