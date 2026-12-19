# curated-more-source-truth-1-pass2 — work log

## LOG

```jsonl
{"t": "2026-12-19T06:05:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/curated-more-source-truth-1-pass2 /tmp/wt-more1p2 lane/curated-more-source-truth-1", "exit": 0, "why": "lane worktree from 1e444d6e7; corpus present"}
{"t": null, "stamp": "none", "cmd": "uv run python /tmp/measure-more1p2.py", "exit": 0, "why": "measured live-2026-11-16 at 1e444d6e7: 19 raw entries / 257 items / 17 merged rows / 10 domain rows / theverge 18 / AniList 10+7+6 -> 23 / a4 and phone 17 rows"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base 1e444d6e7", "exit": 0, "why": "2 changed files 0 over: rundown 186/186, landings 210/212"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed 1e444d6e7", "exit": 0, "why": "0 unmarked comments added (landings comment rewritten as three why markers)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 1e444d6e7", "exit": 0, "why": "static_delta PASS: 0 introduced"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=1e444d6e7", "exit": 1, "why": "first run red at context-map stale; re-run after context refresh"}
```

## Where I started, and why there

Brief `curated-more-source-truth-1-pass2` on `lane/curated-more-source-truth-1` @ `1e444d6e7`.
Read HEAD, the pass-2 brief, `reviews/curated-more-source-truth-1.json` (2 followups, 0 blockers),
and lane `STATE.md`/worklog. Review followup 1 named stale prose counts in two touched test files
and the shared audit study cluster 15 row; logic and pinned assertions were already correct.

## Measured counts at tip (live-2026-11-16, 1e444d6e7)

Script `/tmp/measure-more1p2.py` over `_real_days()` + `book.compose` a4/phone:
- raw `rundown_more` entries: **19**; `count`/`item_ids` items: **257** (distinct 257).
- merged rows via `merged_more_entries`: **17** (counts sum 257).
- raw rows whose first known fact has `source_name_kind == "domain"`: **10** (merged domain rows also 10);
  their counts sum to **138** items: arstechnica 21, theankler 20, velvetnoise 20, switchedonpop 18,
  theverge 18, astralcodexten 17, blog.archive.org 13, blackbirdspyplane 5, platformer.news 5,
  ma.substack 1.
- `theverge.com, 18 more`; three AniList label feeds count **10/7/6** and merge to one
  `AniList, 23 more` row; remaining stated-label rows: BBC News 24, NASA/Vox/EthosLab/PewDiePie 15,
  Veritasium 12.
- composed a4 and phone `rundown:more:` printed rows: **17** each; text contains `theverge.com, 18 more`
  and no `AniList, 44 more`.

## Fix (prose only; no logic or assertion changed)

- `backend/tests/test_curated_rundown_source_line.py`: 259 -> **257** items; `four rows` -> **10 raw
  domain rows; 17 merged rows print**; `22 items` -> **138 items** (measured sum of the 10 host rows);
  `Decision 59's 19 rows` -> **19 raw entries print 17 rows**. Same line count (186/186), docstring lines
  re-wrapped under 100 chars.
- `backend/tests/test_curated_short_entry_landings.py`: `theverge.com, 10 more` -> **18**, five groups/
  four companions -> **10 rows / nine companions**, AniList 16/14/14 -> **10/7/6**, `AniList, 44 more` ->
  **23**. Rewrote the 5-line explanation as three `# why: ... · ADR-0101` markers so
  `check_comments --changed` is green; 210/212 lines.
- Shared harness-local study `records/studies/curation-quality-audit-2026-12-19.md`: added a dated
  **Correction (19 December 2026, cluster 15)** note; baseline row kept as historical evidence.
- Out of brief scope, reported not edited: `backend/tests/test_curated_ledger_source_lines.py:120`
  still says `the live day lost four rows ... only pointer to 22 items`; same stale figures at tip.

## Checks and limits

- `check_sizes --changed --base 1e444d6e7`: 2 changed files, 0 over (186/186, 210/212).
- `check_comments --changed 1e444d6e7`: 0 unmarked comments added.
- `static_delta --base 1e444d6e7`: PASS, 0 introduced.
- `make verify-static-changed BASE=1e444d6e7`: green after context-map refresh (2 files; context-map green; vulture/import-contracts skipped as not touched).
- `rederive`: done on clean tree at `f67e9fca0`; `parameter-proofs` green 17/17 (185.3 s), `scenarios` green 49 cases (18.6 s); stamps recorded at `f67e9fca0`.
- `context_map --check`: green after refresh; `tip_audit`: 96/97 (only `suite_green` lander receipt red); `log-lint`: 0 red.
- Tests: own logic unchanged from `1e444d6e7` where base lane recorded owning files 10 passed; prose
  counts were measured independently instead of re-running the 670 s suite.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find`: `not_used` — brief and review named the exact files and counts.
- `make explain`: `not_run` — checks were run directly and green/red read from output.
- `make cost`: `not_needed` — no wide gate started; bounded scripts and rederive only.
- `make verdict`: `not_run` — no reds beyond context-map stale, fixed by `--write`.
- `make lanes`: `not_run` — edits confined to this lane's worktree plus the shared study note.

## Three lines for the next lane

1. Live-day prose counts drift with the corpus; measure with `/tmp/measure-more1p2.py`-style probe before quoting.
2. Changed comment lines count as new to `check_comments --changed`; rewrite touched rationale as `# why: ... · ADR`.
3. Shared harness-local study edits go in the main clone, never the worktree copy.
