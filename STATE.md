# STATE — lane/repo-scaffolding-2-renames-1-pass2

## Done
- Final sha: see `git log -1` (context map and rederive are the last commits).
- Blockers: (1) Makefile warm-compose + residual stale refs point at `app.curated.probes.review` / `probes.real_cache`; `make warm-compose` exit 0, cold 334 s, warm 104 s, `real_day_plans()` 6.6 s warm for 30 days; stale grep 0 outside five dated lane worklogs. (2) Frontend review station/e2e/artifact helper now name `app.curated.probes.review`; `--help` exit 0; artifact helper ran the builder (30 bundles + index, 14 s) but its hardcoded 26/27 is stale vs the current private corpus (pre-existing, followup). (3) `check_comments --changed` is rename-aware (`-M`) with a re-pointed-comment rule; the 33 edited comments resolved (12 re-pointed, 16 vulture `# why:` markers, 5 doc lines restored/one why line); 31 tests pass; `--changed 8b4a44baa` = 0. (4) `make where REL=<absent>` exits 2 `no such path`; walls record corrected (scenarios at 39e094c61, others 16d93e92f).
- Attribution: `probes/rhythm.py` declared as a `test_measure.py` data edge in `harness.toml`; blind pin 14→13; verify-changed selects 622 of 879 python test files (not verify-fast); frontend falls back to `make tests-fe` (vitest 1671 passed, Playwright @smoke 12 passed).
- Suite: static green; suite red only on pre-existing base-red tests reproduced at 8b4a44baa (telemetry_defaults, source_plugin_add_db, curated_desk_flow[a4]/[phone], curated_stories_phase2 live-day); MEM cap bit at 6000 (peak 7551) and 12000 (peak 12994, 3 workers); one lane regression fixed: projection census pinned selftest lines 115/666 after pass1's `where` row moved them to 124/675 — derived by content now, train test green (117.6 s).

## Next command
- Record the verify-changed receipt in `harness-local/agent-workflow/reviews/repo-scaffolding-2-renames-1-pass2.json`; land after review.

## Open question
- Artifact `EXPECTED_BUNDLES=26` / `EXPECTED_FILES=27` vs 30 bundles + index from the current private corpus (room-wire-2026-12-02, live-2026-11-28 added after 28 Nov 2026); the `probes.review` path now runs, the count needs the owner's decision (derive or re-record).

## Last thing that worked
- `check_comments --changed 8b4a44baa` 0; `verify-static-changed BASE=8b4a44baa` green after `context_map --write`.
