---
id: TASK-DK0507
title: "Nightly corpus export"
owner: "Dhruv Khatod"
branch: "lane/nightly-export"
base: "7894e1777a19bf5a69cd806c85f74668e3e69d12"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "ingestion"
depends_on: []
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

Export the corpus reader's morning paper input to `harness-local/corpus/nightly/day-<YYYY-MM-DD>.json` at 05:30 America/New_York, backfill missing mornings, and write `corpus/nightly/export-status.json` with ingest-health counts. A launchd job `com.thedailytea.export` runs it daily, warms pictures, then reels the newest three exported days with the engine at a configurable worktree (`../integration` by default). Re-running a day writes identical bytes.

## Non-goals

No product-code change, no database writes, no change to the live ingest worker, no rewrite of existing corpus files, and no visual verdict on the reels.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** A day file is the paper input at one local 05:30 morning, not one UTC fetch day. The corpus reader is `dk0368`; its profile id comes from an existing corpus file (`capture_new_days.py`). The curated pool read has no time predicate, so an as-of capture with no published-time window matches it; `capture_day.py` owns the bundle shape. The manager ruling in `evidence/nightly-export/RULING-KICKOFF.md` binds these readings.
- **Questions asked:** KICKOFF asked for the day boundary, backfill scope, and status format. The manager ruled: local 05:30 morning; backfill nonempty mornings since 2026-11-28 with an as-of `fetched_at` cut; one `export-status.json` object with per-day `fetched_at` counts. The manager also confirmed that this implementer owns the harness task as the named exception.
- **Beyond the ask:** A job that notices a missed morning, never writes a fabricated empty day, and states ingest health without item text. Byte-stable output turns every rerun into a safe retry.
- **Raw material:** `harness-local/freeze/capture_day.py` (SQL and bundle writer), `harness-local/agent-workflow/evidence/source-capture/capture_new_days.py` (reader lookup), `harness-local/corpus/INVENTORY.md`, `backend/app/repositories/editions.py`, `backend/app/services/curated_compose.py`, `backend/app/services/edition_header.py`, `scripts/edition_reel/reel.py`, and `harness-local/agent-workflow/evidence/nightly-export/RULING-KICKOFF.md`.
- **Method and tools:** Reuse `capture_day.py` in memory with an as-of cut; derive the reader and profile from the private corpus and scoped SQL; write one dev script plus a launchd plist; run focused checks and one reel on exported days. Keep the dev DB read-only.
- **Independent proof:** `launchctl list | grep export` shows the job; a fresh export's plugin counts are compared with `live-2026-11-28.json`; a repeat export has the same SHA-256; the reel writes bundles for the newest exported days; `export-status.json` names empty ingest days.
- **Rewritten ask:** Build a read-only nightly export of `dk0368`'s morning paper input into the private corpus, with byte-stable files, missing-day backfill, a loud status object, a loaded 05:30 launchd job, and a reel log on the newest exported days.

## Budget

Focused implementation in one lane. No full gate; the manager runs the canonical gate for the merge batch.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** The reel and `dev/review.py` read new `day-*.json` files; the owner prints three consecutive real days.
- **Plausible failure:** A file with wrong window or bundle shape loads but shows the wrong pool; an empty ingest day is silently skipped; a rerun changes bytes.
- **Falsifier:** Compare exported plugin counts with the provenance file, hash a second export, inspect the status object, and run the reel with `--days` naming only exported days.

## Plan
1. Write `DESIGN.md` with the window citation and the rival design; record a hostile pass in `SELF-REVIEW.md`.
2. Build the dev export script, a focused test, and the launchd plist; load the job.
3. Backfill nonempty mornings, write the status object, prove idempotence, run the reel, and fill this task's evidence fields.

## Progress
- 2026-11-29: KICKOFF exit; manager corrected the 507-item falsifier and ruled the day boundary.
- 2026-11-30: Worktree created at 7894e177; task opened; recall recorded for tooling, ingestion, composition and deployment.
- 2026-11-30: Design packet and hostile pass written; exporter, tests and launchd plist built.
- 2026-11-30: Manager ruled that generated files leave `corpus/real`; all three outputs moved to `corpus/nightly`.
- 2026-11-30: Two real mornings exported; forced recapture matched byte for byte; reel composed and shot both days; task evidence filled.
- 2026-11-30: Manager accepted the export and rejected the pictureless reel. Exporter stayed unchanged; reel step warms pictures and imports the engine's reel from `../integration`, logging its HEAD sha.
- 2026-11-30: Manual run under the heavy lock warmed 14 URLs and printed pictures on both A4 frames with engine sha `06006cfb…57d2`.

## Recall
### 2026-11-30T02:28:57+00:00 tooling: RULE-016, RULE-013, RULE-011
### 2026-11-30T02:28:57+00:00 ingestion: none
### 2026-11-30T02:28:57+00:00 composition: RULE-006
### 2026-11-30T02:28:58+00:00 deployment: none

## Artifacts

- `scripts/nightly_export.py` (dev script)
- `~/Library/LaunchAgents/com.thedailytea.export.plist`
- `harness-local/corpus/nightly/day-*.json`, `harness-local/corpus/nightly/export-status.json`
- `harness-local/agent-workflow/evidence/nightly-export/`

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| The 05:30 export job is loaded. | `launchctl list \| grep export` and `launchctl print gui/$(id -u)/com.thedailytea.export` | `- 0 com.thedailytea.export`; descriptor Minute 30, Hour 5; never exited | No observed 05:30 firing yet. |
| Two real morning bundles exist in the pinned-safe path. | `harness-local/corpus/nightly/day-2026-11-28.json` and `day-2026-11-29.json` counts | 494 and 552 items; plugin counts match the evidence table | Capture tool omits engine event-time, paywall and cap filters. |
| The 507-item difference is explained by the as-of cut. | Read-only SQL for versions fetched after 28 Nov 05:30 local | anilist 12, web_recipe 1, all_events 83; day 28 has 12 fewer anilist and one fewer web_recipe than `live-2026-11-28.json` | Exact provenance capture time is not in its JSON. |
| Re-export is byte-identical. | Forced recapture plus `shasum -a 256` before and after | both day SHAs equal; status SHA `e6394895…936` stable across no-op runs | Unchanged DB state only. |
| The reel warms pictures and loads the new files. | `reel-run.log`, `provenance.json` | rc 0; 14 URLs fetched, 0 failures; corpus hashes equal exported file hashes | Only the two pinned days were warmed. |
| A4 frames print pictures. | `shoot-manifest.json` | 4 pictures on 29 Nov and 9 on 28 Nov A4; 0 broken | No visual quality verdict; PNGs were not opened. |
| The reel uses the configured engine and logs its sha. | `reel-run.log`, `provenance.json` | engine sha `06006cfb…57d2` equals integration HEAD | The launchd job has not fired with this revision. |
| Ingest health is visible. | `harness-local/corpus/nightly/export-status.json` | fetched counts 0/96/131 for 27/28/29 Nov; `alerts: []`; no item text | A real zero-ingest night was not observed. |

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW (focused checks only; `--skip-verify`)
- **Next action:** manager reviews `evidence/nightly-export/EVIDENCE.md`; run the canonical full gate in the merge batch.
- **PR:** none
- **Merge commit:** none

## Verification

Focused checks on the final revision (no `make verify-fast` or `make verify-full`):

``` bash
uv run ruff check --output-format concise scripts/nightly_export.py scripts/tests/test_nightly_export.py  # all checks passed
uv run ruff format --check scripts/nightly_export.py scripts/tests/test_nightly_export.py  # 2 files already formatted
uv run pyrefly check scripts/nightly_export.py scripts/tests/test_nightly_export.py  # 0 errors, 1 suppressed
uv run python -m unittest discover -s scripts/tests -p test_nightly_export.py  # Ran 10 tests, OK
```

Manual proof: `memguard.sh 3000 900 uv run python scripts/nightly_export.py` under `/tmp/tdt-heavy.lock` -> rc 0, peak 675 MB, 2 days, 14 URLs warmed, 4/9 A4 pictures, engine sha logged. `harness check --task TASK-DK0507 --fail-on-seam` -> rc 0.

Gate: `harness task update TASK-DK0507 --status READY_FOR_REVIEW --skip-verify`.
