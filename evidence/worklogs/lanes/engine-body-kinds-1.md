# engine-body-kinds-1 — work log

**Base:** 22e181814985cd221ecd18a78d770003bacc4e04 (origin/land/final5, rebased from reviewed parent 685f8aefd via af43ddb42, 9a86fbee7 and e3301fa31) · **Branch:** lane/engine-body-kinds-1 · **Worktree:** /private/tmp/wt-engine-body-kinds

**Reframe + Ambition.** The engine's material boundary was blind to the stored contract version and kept kind policy in more than one table. This lane lands the reviewed Stages 1–2 slice: project stored `type@version` through SQL, `PoolCandidate`, `StoredVersion` and `facts_key`; give kind→rundown-group one contract owner; and refuse a recognized kind missing its required fact or at an unsupported `schema_version` while unknown plugin types keep the open article envelope. Altitude: a stored row can always name the contract that produced it. Depth: refusal precedes writes and is named by facet, memo identity includes version, and dual tables are gone. Range skipped: no cross-field design needed. Outside judge: focused facts/pairing tests, static gates and an exact-SHA review after the green rebase tip.

**Reviewed parent:** efcc74aa93692356c9d3351d85f6c79e7b11681d (review JSON `harness-local/agent-workflow/reviews/engine-body-kinds-1.json`, verdict trustworthy with stated gap, 0 blockers). Rebase onto `origin/land/final5` `af43ddb42`, then onto `9a86fbee7` after PR #131 moved the tip, preserved the reviewed diff; only derived files conflicted and were dropped for regeneration last.

## What changed

- Review followup 1: `docs/composition-engine.md` §1 now states that any recognized contract kind at an unsupported `schema_version` (e.g. `article@2`) is refused with the `schema_version` facet; `backend/tests/test_curated_facts_kinds.py` parametrizes the unsupported-version test over episode, article and album.
- Review followup 2: moved the kind→rundown-group ownership paragraph from `docs/composition-engine.md` §12 to §2 beside the rundown; trimmed the `docs/decisions.md` row to the decision plus a link to composition-engine §1–2 (one owner per fact).
- Manager protected-fork audit recorded: read-only live `SELECT type, schema_version, count(*) FROM item_versions GROUP BY 1,2` showed `article@1=16477`, `video@1=1666`, no row with `schema_version>1`. Every existing recognized row is an accepted pair, so historical/legacy semantics stand: append-only rows are unchanged, body stays OFF, and no stored recognized-kind row newly refuses. What would change this: a future stored recognized kind at version >1, which extends ACCEPTED policy rather than dropping the refusal.

## Checks

- TDD: this integration lane adds no production behavior; the new unsupported-version cases characterize the existing refusal and would fail if `pair_of` stopped raising for article/album. Original red-first evidence remains the reviewed lane at `efcc74aa` (review JSON).
- Focused: `uv run pytest backend/tests/test_curated_facts_kinds.py backend/tests/test_curated_facts_version.py backend/tests/test_curated_rundown_groups.py backend/tests/test_curated_cover_pairing.py backend/tests/test_curated_facts_generic.py backend/tests/test_curated_facts_memo.py backend/tests/test_curated_contracts_facts.py -q` → exit 0, **62 passed in 3.20s**.
- `make verify-static-changed BASE=9a86fbee7ffd33fcb35d1b7282e080effbe486d5` (after rederive) → green (recorded in final report).
- First fresh `TDTOBS_VERIFY_CACHE=0 make verify-changed BASE=af43ddb42...` exited 2 NOT MEASURED at the manual 600 s memguard cap: selection 4681 nodeids / 459 files, 535/4576 done under host load ~11. On `9a86fbee7` the fresh run is repeated with documented `TDTOBS_OWNER_TESTS_CAP=1200` (verify-changed passes `TIMEOUT=<cap - static - 30 s>`); recorded in final report.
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
{"t": null, "stamp": "none", "cmd": "git rebase 9a86fbee7ffd33fcb35d1b7282e080effbe486d5", "exit": 0, "why": "integration tip moved after PR #131; dropped stale derived commits for regeneration last"}
{"t": null, "stamp": "none", "cmd": "git rebase e3301fa31edc85e69159d8c1e9acde464c333e5e", "exit": 0, "why": "test-corpus-speed-1 landed; rebased and dropped stale derived commits for regeneration last"}
{"t": null, "stamp": "none", "cmd": "git rebase 22e181814985cd221ecd18a78d770003bacc4e04", "exit": 0, "why": "base-reds-fix-1 landed; rebased and dropped stale derived commits for regeneration last"}
```
