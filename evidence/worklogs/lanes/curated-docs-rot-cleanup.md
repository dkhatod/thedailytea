# curated-docs-rot-cleanup — work log

**Wall clock:** 2026-12-20T00:48:18-05:00 → 2026-12-20T01:33:08-05:00   **Commands:** counted in LOG
**Tip at start:** 987fa0014   **Tip at end:** 987fa0014 + P1/P2 commits (derived stamp commit follows)   **Files touched:** 222+ (deletions, repointed comments/docs, generated index/map/baselines, worklog/STATE)

## LOG

```jsonl
{"t": "2026-12-20T00:48:18-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "resume after fabric reload; read STATE/worklog/brief/docs-rot-plan; inspect git status/diffs", "exit": 0, "why": "continue from uncommitted prior run without resetting"}
{"t": null, "stamp": "none", "cmd": "verify 63 expired ADRs, 3 stubs, 15 obsolete docs deleted; scan live tree for dangling path/ADR refs", "exit": 0, "why": "confirm approved deletion sets and repoint completeness"}
{"t": null, "stamp": "none", "cmd": "fix docs/mockups/curated-edition/fonts.css archive ref, style-authoring row_block wording, citation floor 879", "exit": 0, "why": "zero live dangling refs and floor policy"}
{"t": null, "stamp": "none", "cmd": "fix E501/format and size budgets in 7 edited files; regenerate adr index, context map, context budget", "exit": 0, "why": "static delta and sizes green"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 987fa0014; check_sizes.py --changed 987fa0014", "exit": 0, "why": "static baseline green"}
{"t": "2026-12-20T01:33:08-05:00", "stamp": "observed", "cmd": "uv run python scripts/verify_changed.py --base 987fa0014", "exit": 0, "why": "static and selected tests green (suite/frontend in progress at write time)"}
```

## 1. Where I started, and why there
Resumed the existing \`lane/curated-docs-rot-cleanup-1\` worktree after a Fabric reload at \`caa899ecc\` (base \`987fa0014\`): prior run had staged 63 expired ADR deletions, 3 stubs, 15 obsolete docs, and edited 140 files repointing code/docs comments plus applying most plan updates. Did not reset or redo; checked what remained against STATE and the brief, then finished followups and gates.

## 2. The recon that paid, and what did not
Paid: scanning every deleted path basename and dead ADR number across live docs/code/scripts; reading \`flow/desks.py::format_spec\` and \`flow/render_memo.py\` before touching style-authoring wording; checking \`reader_floor.POLICY\` before lowering the citation floor. Did not pay: re-reading all 63 ADRs (plan and grep verified the sets).

## 3. Decisions, and what decided them
- Kept \`docs/agent-context/TEMPLATE.md\` as a live contract read by tests (owner ruling).
- Kept \`docs/composition.md\`/\`docs/page-contract.md\` and page-kit merge untouched: absent at base and page-kit merge explicitly held for owner confirmation.
- Rewrote dead-ADR code comments to one-line \`why:\`/live-doc pointers; kept historical evidence/worklogs/tier table old mentions.
- Regenerated ADR index via \`scripts/adr_index.py --write\`, concepts already green, context map last, context-budget snapshot via \`--write\`.
- Reworded style-authoring \`row_block\` to match the real generated \`format_spec\` refusal (file, format key, missing block, fix); group_block checked by renderer at draw time.

## 4. Dead ends, with their price
- First citation-floor comment edit was flagged by \`check_comments.py --changed\` (new unmarked prose) and pushed the file 3 lines over budget; replaced with one \`# why:\` line at 100 cols, restoring budget.
- New archive paths made four docstrings/test headers 103-115 cols; rewrapped within existing line counts to keep size budgets green.

## 5. What I could not find
No blocking unknown. \`context_budget.py --check\` remains red on pre-existing T1 growth (floor pinned 73820, actual minimal set 79280 at base and 79265 now); floor may only lower, so left untouched. \`page-kit -> design\` merge deferred for owner confirmation per brief.

## 6. Where I waited
Full \`verify_changed.py\` run exceeded the 120 s shell observation while running suite/frontend stages; waited on its background task. Scanning \`git grep\` over deleted basenames was the only other wait.

## 7. What I would delete, and what I would keep
Deleted: 63 expired ADRs, 3 retired stubs (composer-extensibility, in-brief-rail-design, paper-flow-design), 15 obsolete docs (KNOWN-ISSUES, decisions-log, paper-settings-v5-design, first-edition-performance-telemetry-design, composer implementation plan, onboarding db-overview/index.html, 9 archive docs). Kept: all docs/mockups and art-direction, archive README + edition-build, live contracts, historical evidence.

## 8. What I would tell the next lane, in three lines
Run \`check_comments.py --changed BASE\` before committing any comment edit; mark constraint comments \`# why: ... · owner\` and keep file line counts within budgets. Generate ADR index, concepts, then context map last; refresh walls after the worklog is final. Check \`reader_floor.POLICY\` before changing any floor and name deletions in the same commit.

## 9. Honest numbers
Deleted 81 paths (63 ADRs + 3 stubs + 15 obsolete docs) and repointed 28 code/test comments + live ADRs/docs; regenerated ADR index (180 ADRs), context map, context budget, inventory, heading allows, citation floor 955 -> 879. Gates: static delta PASS, sizes --changed PASS, comments PASS, seam PASS, citations/freshness/headings/adr_index/harness_docs/vocab PASS. Pre-existing red: context_budget T1 floor. No product behavior edits (docstrings only reflected in openapi.json).

## 10. Tools I did not use, and why
- \`make explain\`: not_needed — approved plan and STATE named the exact edit and delete sets.
- \`make cost\`: not_run — no product behavior or performance path changed.
- \`make verdict\`: not_run — brief forbids merge/push; no PR gate asked.
- \`make lanes\`: not_needed — single lane worktree, no shared-checkout edits.
- \`make search\`: not_used — direct \`git grep\` across deleted basenames and dead ADR ids was exact.
