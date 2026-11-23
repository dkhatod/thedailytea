---
id: TASK-DK0465
title: "Your shows and the watch list"
owner: "Dhruv Khatod"
branch: ""
base: "e90f62d0b14bc359e2bc5fb03b3eff6532a75af7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-23"
updated: "2026-11-23"
---

## Goal
The paper knows what the reader watches. Caught-up next episodes lead a Your shows strip near the front, watching has its own guaranteed front with stills, and no single channel floods a desk (ADR-0088 a10 §6b).

## Non-goals
No learned model. No new format beyond the closed five. The Your shows strip is a furniture element on the contents spread, not a sixth format. No scraping of watch history beyond what the plugin's API already returns.

## Definition
- **Assumptions and readings:** The owner decided on 22 Nov: a separate watch budget, and a Your shows strip near the front. The AniList plugin already computes per-show progress (`plugins/anilist/anilist/__init__.py:316-335`, `watching()`) and prints it only as prose (":383").
- **Questions asked:** The watch budget and the strip's place (answered). The visual form of the strip and the watch front goes to the owner as a mockup.
- **Beyond the ask:** It revives two dead selector signals: continuity (`History.series_printed` is never filled) and rarity (`source_cadence` is never filled). It replaces a cadence-blind window with "new since your last paper". It adds a per-source cap on a desk front. Each one is measured by the Judge.
- **Raw material:** `evidence/reader-walk/diagnosis.md`, the live and watching corpus days, the plugin, `facts/adapters/anilist.py`, `editor/signals.py`, `editor/desk_plan.py`, ADR-0096 (memory).
- **Method and tools:** Phases by owner of the files. The plugin and facts first (independent); the editor after Ledger9 and with DK0464's memory; presentation after the owner picks a mockup.
- **Independent proof:** Judge checks per day: caught-up episodes printed / in the pool = 100%; creators with a new item since the last paper printed at least once = 100%; at most 3 per source per desk front. The printed share per plugin is reported against the pool, before and after (live day today: youtube 12/105, anilist 1/49, substack 0/97).
- **Rewritten ask:** Make the paper feel like it knows my shows and my channels.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The facts builder and, through it, the editor: `ItemFacts.watched`
  beside `episode` is what lets a ranker know the reader is one episode behind a show
  (ADR-0088 §6b).
- **Plausible failure:** The adapter could read a sentence as a count it does not hold
  ("You're caught up.") or keep a `watched` above the series' `of` and make the contract
  refuse the item — a whole episode lost to an off-by-one.
- **Falsifier:** A payload with no progress key and no progress sentence must state `None`,
  and a payload with `watched` past `of` must build with the count kept; the OPEN corpus
  must still build every stored AniList version. Both are asserted in
  `backend/tests/test_curated_anilist_facts.py` and in the corpus probe.

## Plan
1. Facts (now): the plugin emits structured `payload.episode`, `of`, `watched` and `aired_at` on episode items (additive; documented in ADR-0045 and docs/plugins.md). The adapter reads them into ItemFacts (episode, of, a new `watched`), never from the prose. Tests use synthetic payloads; the corpus check uses an existing item that carries "You've watched N".
2. Signals (after Ledger9 and DK0464 phase 2): continuity = the next unwatched episode aired since the last watched one; rarity from cadence; the "new since your last paper" window with a per-source cadence lookback.
3. Room: a separate watch budget (the ledger keys `watch.count` and `watch.minutes`); a per-source cap of 3 per desk front.
4. Presentation (after the owner picks a mockup): the Your shows strip on the contents spread, the cover's Inside plate, and stills for every video on the watch front.
5. Judge: the four checks above in `dev/editors_read.py`.

## Progress
- 2026-11-23, phase 1 (plugin + facts): each aired-episode item now carries `payload.media_id`, `episode`, `of`, `watched`, `aired_at` beside unchanged prose, and the coming-up box carries `payload.next` (`{media_id, episode, airs_at}`). `ItemFacts.watched` added (`0 <= watched`, `watched <= of` when the total is known); `Draft.watched` and one line of `facts/build.py` carry it. The adapter reads the keys first and falls back to the address and the sentence (`Episode <n> of <total>`, `You've watched <n>.`) for older versions; `You're caught up.` states no count. A rewatch past the total keeps `watched` and drops `of`, because the contract refuses `watched > of` and the count is the load-bearing fact. `SCHEMA_VERSION` is already "3" in the tree (Ledger9); the field is a shape change and rides that bump — no edit to `contracts/common.py` by this lane. Docs: ADR-0045 amendment 01, docs/plugins.md §3.3.

## Recall
### 2026-11-23T04:31:22+00:00 plugins: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-23T04:31:24+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| An aired episode states the reader's progress as numbers beside its prose. | `uv run pytest backend/tests/test_plugin_anilist.py -q` -> 34 passed (3 new: keys, watched 0, box `next`) | pass | No live AniList fetch; the fixtures are the plugin's own shape, not a captured answer. |
| The adapter reads the keys first and the old address and prose only when they are absent. | `uv run pytest backend/tests/test_curated_anilist_facts.py -q` -> 10 passed (structured, keys beat prose, prose-only "You've watched 6.", no progress, caught up, rewatch past the total) | pass | The fallback is proved on hand-made payloads, not on the plugin's own older fetches. |
| `ItemFacts.watched` is optional and bounded. | `pytest backend/tests/test_curated_anilist_facts.py -k series_total` (watched 12 ok, 13 and -1 refused) | pass | The bound is the contract's own law; no source has yet stated a count above its total in the corpus. |
| Stored AniList versions older than the keys stay readable. | `/tmp/corpus_anilist.py` over `harness-local/corpus/real` (OPEN corpus, unique item ids) | 49 AniList items, 2 episode items, both build; 1 states `watched` (3, from the sentence) | The corpus holds no episode item that carries the keys, so the structured path is proved by tests only. |
| Corpus: how many AniList episode items state `watched`, and how many are next-unwatched. | same script | 1 of 2 state `watched`; 0 are `watched == episode - 1` (Black Clover ep 7 has watched 3; The Apothecary Diaries ep 7 states no progress) | Days `live-2026-11-16` and `heavy-2026-11-14` only; the live day captured 44 trending titles and 1 episode, so the pool is thin. |
| The gates this lane owns are clean. | `ruff check` + `ruff format --check` on the 7 files -> "All checks passed"; `uv run pyrefly check .` -> 0 errors; `uv run lint-imports` -> 13 kept, 0 broken; `uv run python scripts/check_sizes.py` -> 0 problems | pass | `make verify-fast` / `verify-full` were not run (other lanes are in flight). |
| The paper ranks on continuity. | `-` | not built | Phase 2: the signal, the room and the strip are other lanes (`flow/`, `editor/`). |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
