# engine-body-kinds-1 — work log

**Base:** af43ddb42e999bc4bb30d95282716370a8a91ed6 (origin/land/final5, rebased from reviewed parent 685f8aefd) · **Branch:** lane/engine-body-kinds-1 · **Worktree:** /private/tmp/wt-engine-body-kinds

**Reframe + Ambition.** The engine's material boundary was blind to the stored contract version and kept kind policy in more than one table. This lane lands the reviewed Stages 1–2 slice: project stored `type@version` through SQL, `PoolCandidate`, `StoredVersion` and `facts_key`; give kind→rundown-group one contract owner; and refuse a recognized kind missing its required fact or at an unsupported `schema_version` while unknown plugin types keep the open article envelope. Altitude: a stored row can always name the contract that produced it. Depth: refusal precedes writes and is named by facet, memo identity includes version, and dual tables are gone. Range skipped: no cross-field design needed. Outside judge: focused facts/pairing tests, static gates and an exact-SHA review after the green rebase tip.

**Reviewed parent:** efcc74aa93692356c9d3351d85f6c79e7b11681d (review JSON `harness-local/agent-workflow/reviews/engine-body-kinds-1.json`, verdict trustworthy with stated gap, 0 blockers). Rebase onto `origin/land/final5` preserved the reviewed diff; only `evidence/context-map.json` conflicted and was resolved to base, then regenerated last by lane-finish.

## What changed

- Review followup 1: `docs/composition-engine.md` §1 now states that any recognized contract kind at an unsupported `schema_version` (e.g. `article@2`) is refused with the `schema_version` facet; `backend/tests/test_curated_facts_kinds.py` parametrizes the unsupported-version test over episode, article and album.
- Review followup 2: moved the kind→rundown-group ownership paragraph from `docs/composition-engine.md` §12 to §2 beside the rundown; trimmed the `docs/decisions.md` row to the decision plus a link to composition-engine §1–2 (one owner per fact).
- Manager protected-fork audit recorded: read-only live `SELECT type, schema_version, count(*) FROM item_versions GROUP BY 1,2` showed `article@1=16477`, `video@1=1666`, no row with `schema_version>1`. Every existing recognized row is an accepted pair, so historical/legacy semantics stand: append-only rows are unchanged, body stays OFF, and no stored recognized-kind row newly refuses. What would change this: a future stored recognized kind at version >1, which extends ACCEPTED policy rather than dropping the refusal.

## Checks

- TDD: this integration lane adds no production behavior; the new unsupported-version cases characterize the existing refusal and would fail if `pair_of` stopped raising for article/album. Original red-first evidence remains the reviewed lane at `efcc74aa` (review JSON).
- Focused: `uv run pytest backend/tests/test_curated_facts_kinds.py backend/tests/test_curated_facts_version.py backend/tests/test_curated_rundown_groups.py backend/tests/test_curated_cover_pairing.py backend/tests/test_curated_facts_generic.py backend/tests/test_curated_facts_memo.py backend/tests/test_curated_contracts_facts.py -q` → exit 0, **62 passed in 3.20s**.
- `make verify-static-changed BASE=af43ddb42e999bc4bb30d95282716370a8a91ed6` (after lane-finish) → green (recorded in final report).
- Fresh `TDTOBS_VERIFY_CACHE=0 make verify-changed BASE=af43ddb42e999bc4bb30d95282716370a8a91ed6` → recorded in final report (not run before this worklog).
- Performance: no perf change (no runtime production code added this lane; mechanical rebase + docs/test/worklog).
- Space: only the ignored lane-start sidecar under `harness-local/agent-workflow/scratch/lanes/engine-body-kinds-1/`; no repo scratch artifacts. Derived context-map/pins regenerated last.

## Friction

Brief named `AGENT-SKILLS.md` and `LIVE.md` without paths; neither is tracked in this worktree, so locating them took extra searches → smallest fix: cite `harness-local/agent-workflow/` full paths in briefs (or the owner file that carries them).

## 10. Tools I did not use, and why

- `make explain`: `not_used` — rebase/gate behavior read from the reviewed JSON, Makefile and scripts.
- `make cost`: `not_used` — focused tests are seconds-scale; no long run.
- `make verdict`: `not_used` — own stacked PR only; no main merge.
- `make lanes`: `not_used` — edits stay in this lane's worktree files.

## LOG

```jsonl
{"t": "2026-12-21T05:06:15-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git rebase --onto af43ddb42e999bc4bb30d95282716370a8a91ed6 685f8aefd6a652c5be1bd22eebfbdf2b73d11fea", "exit": 0, "why": "rebased lane onto origin/land/final5; context-map conflict resolved to base for last regeneration"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_facts_kinds.py backend/tests/test_curated_facts_version.py backend/tests/test_curated_rundown_groups.py backend/tests/test_curated_cover_pairing.py backend/tests/test_curated_facts_generic.py backend/tests/test_curated_facts_memo.py backend/tests/test_curated_contracts_facts.py -q", "exit": 0, "why": "62 passed in 3.20s after review followups"}
```
