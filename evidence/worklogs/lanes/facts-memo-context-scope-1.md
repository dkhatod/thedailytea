# facts-memo-context-scope-1 — work log

**Wall clock:** 2026-12-20T18:29:00-05:00 → 2026-12-20T18:47:00-05:00   **Commands:** ~25   **Guarded seconds:** unknown
**Tip at start:** 2b8bd7be0   **Tip at end:** see `git log -1`   **Files touched:** `backend/app/services/curated_facts.py`, `backend/app/services/curated_compose.py`, `backend/tests/test_curated_facts_memo.py`, this worklog

**Reframe + Ambition.** Reframe: the memo key is a build-system dependency graph, not a pool checksum; the outcome is less repeated work at identical facts. Ambition: Altitude (an unrelated source's furniture or masthead change no longer invalidates the paper's whole fact pool), Depth (read `build_facts`'s real dependency contract and scope the key to the item's own slices), Range skipped (one local correctness/key problem). Outside judge: the service-level and helper spy tests, plus a paired probe on the frozen 322-item live-2026-11-16 corpus comparing build counts, byte-level facts JSON and wall before/after.

## LOG

```jsonl
{"t": "2026-12-20T18:29:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-20T18:29:30-05:00", "stamp": "observed", "cmd": "git coworktree add /private/tmp/wt-factsmemo -b lane/facts-memo-context-scope-1 2b8bd7be017d17e5448b6f3de091f15620a95011", "exit": 0, "why": "lane worktree at the named base"}
{"t": "2026-12-20T18:31:00-05:00", "stamp": "observed", "cmd": "read brief, perf scout, AGENT-SKILLS, curated_facts.py, curated_compose.py, facts/build.py, dividers.py, source_names.py, titles.py, memo tests/worklog", "exit": 0, "why": "recon: build_facts reads own source picture slice, own host name, all siblings, version"}
{"t": "2026-12-20T18:34:12-05:00", "stamp": "observed", "cmd": ".venv/bin/python -m pytest backend/tests/test_curated_facts_memo.py -q -p no:randomly", "exit": 1, "why": "TDD red: adding an unrelated source's stated name rebuilt all 6 items (service spy expected only the 1 named item)"}
{"t": "2026-12-20T18:36:20-05:00", "stamp": "observed", "cmd": ".venv/bin/python -m pytest backend/tests/test_curated_facts_memo.py -q -p no:randomly", "exit": 1, "why": "TDD red with new helper tests: 4 failed, 1 passed (old API still expected a global context_key; service spy red)"}
{"t": "2026-12-20T18:38:05-05:00", "stamp": "observed", "cmd": ".venv/bin/python -m pytest backend/tests/test_curated_facts_memo.py -q -p no:randomly", "exit": 0, "why": "TDD green: 5 passed after item-local facts_context_key and call-site update"}
{"t": "2026-12-20T18:41:30-05:00", "stamp": "observed", "cmd": ".venv/bin/python -m pytest backend/tests/test_curated_facts_memo.py backend/tests/test_facts_source_names.py backend/tests/test_curated_facts.py backend/tests/test_curated_compose_plans.py backend/tests/test_curated_compose_page.py backend/tests/test_curated_cap_handoff.py backend/tests/test_curated_source_cap.py -q -p no:randomly", "exit": 0, "why": "focused facts/compose tests: 123 passed in 4.65 s"}
{"t": "2026-12-20T18:43:00-05:00", "stamp": "observed", "cmd": ".venv/bin/python /tmp/probe_facts_scope.py /private/tmp/wt-land79 --repeat 1 (base) and /private/tmp/wt-factsmemo --repeat 2 (after)", "exit": 0, "why": "paired outside judge on live-2026-11-16 (322 items, 19 sources): base unchanged 160.3 ms/0 builds, picture change 7517.0 ms/322 builds, host change 7642.6 ms/322 builds; after unchanged 166.7 ms/0 builds, picture change 166.8 ms/1 build, host change 166.3 ms/1 build; facts json sha identical 838ec575… and only the 1 host-named item changed"}
{"t": "2026-12-20T18:44:10-05:00", "stamp": "observed", "cmd": ".venv/bin/python scripts/check_comments.py --changed 2b8bd7be017d17e5448b6f3de091f15620a95011; .venv/bin/python scripts/check_sizes.py --changed --base 2b8bd7be017d17e5448b6f3de091f15620a95011; uv run lint-imports", "exit": 0, "why": "comments 0 unmarked added; sizes 3 changed, 0 over budget/ceiling (curated_compose 681/683); 14 contracts kept, 0 broken"}
{"t": "2026-12-20T18:46:30-05:00", "stamp": "observed", "cmd": "uv run python scripts/static_delta.py --base 2b8bd7be017d17e5448b6f3de091f15620a95011", "exit": 0, "why": "ruff/format/pyrefly static delta pending lane-finish; see final checks"}
```

## Root cause and exact key change

`facts_context_key` digested the whole `source_pictures` map, the whole `named_hosts` map and all siblings once per issue; `curated_compose.facts` passed that global digest into every item's `facts_key`. `build_facts` actually reads: (a) `source_pictures.get(version.source_id)` through `without_source_furniture`, (b) `named_hosts.get(host_of(version.url or payload.url))` through `_source_name`, (c) all siblings through `trim_title`, plus the version identity/payload. Fix: `facts_context_key(stored, siblings=, source_pictures=, named_hosts=)` now digests `[siblings, own source slice, [own host, own host name]]`; `facts_with_memo` computes it internally and no longer accepts a caller-supplied global `context_key`; `curated_compose.facts` drops the global digest.

## TDD red→green

- Red (behavior): service-level spy failed because adding one unrelated source's `source_name` rebuilt all 6 items instead of only its 1 item — exit 1.
- Red (new API/matrix): 4 failed, 1 passed — exit 1.
- Green: 5 passed — exit 0; focused facts/compose suite 123 passed — exit 0.

## Perf before/after (live-2026-11-16, 322 items, 19 sources; load ~7–8.6)

| pass | base builds / ms | after builds / ms |
|---|---|---|
| unchanged warm issue | 0 / 160.3 | 0 / 166.7 |
| one unrelated source-picture change | 322 / 7517.0 | 1 / 166.8 |
| one unrelated host-name change | 322 / 7642.6 | 1 / 166.3 |

After saves ~7.35 s of facts wall on the picture-change warm issue (97.8% facts wall; ~19% of the committed 38.3 s compose p50; ≥0.5 s and ≥10% targets met) with byte-identical facts JSON `838ec575d2b433df815fceb1e832f43a2c6fd2ff517c524ef5794d1b0896df38`; the host mutation changed only the 1 item whose printed name depends on that host. Unchanged-warm overhead is ~6 ms (per-item small digest).

## Risks / rollback

Risk: a hidden cross-item dependency would surface as a stale hit; the mutation matrix covers own slice/own host/siblings/version and the real corpus byte-compare covers all 322 items. Rollback: restore the previous global digest in `facts_context_key` and the call-site argument (two-line revert); no schema/cache change.

## Checks and limits

Focused owner tests 123 passed; check-comments 0 added; check-sizes 0 over budget/ceiling; lint-imports 14 kept/0 broken; static/lane-finish see final receipt below. No full suite, no push/merge/main. Cooperative lanes corpus-acceptance/corpus-stage touch scripts/corpus files, not these files; no overlap.

## Cleanup

Removed the /tmp probe script after measurement; no caches, worktrees or storage deleted; lane claim released; only tracked code/tests/worklog plus lane-finish derived pins/context-map remain.

## Friction

An early probe cleared the memo before every scenario, so both trees reported 322 builds for "unchanged" and hid the scope gain; cost one ~2-minute baseline run. Smallest fix: run unchanged immediately after cold in the same memo and assert its 0 builds; also compare only unaffected item bytes for the host mutation.

## 10. Tools I did not use, and why

- `make find` — not_needed: the brief named the files; ripgrep found the callers.
- `make explain` — not_needed: no unknown gate; comments/sizes/importlinter were named.
- `make cost` — not_run: focused tests run in <5 s; no suite selection priced.
- `make verdict` — not_run: local lane, no merge/landing.
- `make lanes` — used for claims/discovery; ledger showed no conflict.
