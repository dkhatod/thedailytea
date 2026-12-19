# curated-more-source-truth-1-pass3 — work log

## LOG

```jsonl
{"t": "2026-12-19T06:45:15-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/curated-more-source-truth-1-pass3 /tmp/wt-more1p3 lane/curated-more-source-truth-1-pass2", "exit": 0, "why": "worktree /tmp/wt-more1p3; corpus present from pass2 lineage"}
{"t": null, "stamp": "none", "cmd": "cd /tmp/wt-more1p3/backend && /tmp/wt-more1p3/.venv/bin/python /tmp/measure-more1p2.py", "exit": 0, "why": "measured live-2026-11-16 at tip: 19 raw entries / 257 items / 17 merged rows / 10 raw domain rows (138 items) / theverge 18 / AniList 10+7+6 -> 23 / a4 and phone 17 rows"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base b00229375", "exit": 0, "why": "1 changed file, 0 over: test_curated_ledger_source_lines.py 134/134 (same line count)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed b00229375", "exit": 0, "why": "0 unmarked comments added (docstring prose only)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base b00229375", "exit": 0, "why": "PASS: 0 introduced, 0 pre-existing, 0 fixed"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=b00229375", "exit": 0, "why": "green for 1 file; 20 passed; format/ruff/pyrefly clean"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_ledger_source_lines.py -q", "exit": 0, "why": "4 passed in 0.41 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "clean tree after prose commit: report refreshed at 82fa0b16d, scenarios wall stamp refreshed at fef16efe1 (49 cases); second run reported pins matching then. CORRECTED in pass4: the report pin written here carried a spurious `1205 fixed by this tree` static delta row; live static_delta at 82fa0b16d/fd7e4d733 is 0/0/0 and report.py --check exited 1 at fd7e4d733 (see pass4 worklog)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py", "exit": 0, "why": "96/97 checks pass; only suite_green lander receipt red (read at f3dab3b70fdc); 0 of 4 walls stale"}
{"t": null, "stamp": "none", "cmd": "uv run python harness/devx/worklog_lint.py", "exit": 0, "why": "0 red enforced (236 tracked work logs); LOG enforced 238, 0 red"}
```

## Where I started, and why there

Brief `curated-more-source-truth-1-pass3` on `lane/curated-more-source-truth-1-pass2` @ `b00229375`.
Read HEAD, the pass-3 brief, `reviews/curated-more-source-truth-1.json`, and pass2 worklog/STATE.
The one remaining stale figure named by review followup 1 and pass2 was
`backend/tests/test_curated_ledger_source_lines.py:119-120`: "the live day lost four rows that
were the reader's only pointer to 22 items". Pass2 had already corrected the sibling rundown and
landings files and the shared audit note.

## Measured counts at tip (live-2026-11-16, b00229375)

Probe `/tmp/measure-more1p2.py` over `_real_days()` + `book.compose` a4/phone at this tip:
- raw `rundown_more` entries **19**; items **257** (distinct 257); merged rows **17**.
- raw rows whose first known fact has `source_name_kind == "domain"`: **10**; merged domain rows
  **10**; their counts sum to **138** items (arstechnica 21, theankler 20, velvetnoise 20,
  switchedonpop 18, theverge 18, astralcodexten 17, blog.archive.org 13, blackbirdspyplane 5,
  platformer.news 5, ma.substack 1).
- composed a4 and phone `rundown:more:` printed rows: **17** each; `theverge.com, 18 more`
  present; three AniList label feeds 10/7/6 merge to `AniList, 23 more`.

## Fix (prose only; no logic or assertion changed)

- `backend/tests/test_curated_ledger_source_lines.py` docstring
  `test_the_end_panel_prints_a_domain_when_it_is_all_the_source_states`: `four rows` -> **10 host
  rows**; `22 items` -> **138 items**. Same line count (134/134, at budget; no lines added).
- Grep over tracked files for the same stale patterns (`four rows`, `22 items`, `14 more`,
  `theverge.com, 10 more`, `19 rows`, `the live day lost`): no other stale count prose in
  tests/docs. Remaining matches are unrelated row counts (layout/mockup/ADR/archive history) or
  already-corrected pass2 prose; the shared audit study cluster 15 already carries the dated 19 Dec
  correction and does not cite the ledger test, so no study edit was needed.
- No assertions or logic touched; `check_comments --changed` stays green (docstring prose only).

## Checks and limits

- `check_sizes --changed --base b00229375`: 1 changed file, 0 over (134/134).
- `check_comments --changed b00229375`: 0 unmarked comments added.
- `static_delta --base b00229375`: PASS, 0 introduced / 0 pre-existing / 0 fixed.
- `make verify-static-changed BASE=b00229375`: green for 1 file (20 passed; ruff/format/pyrefly
  clean; import-contracts skipped as not touched).
- Owning test: `backend/tests/test_curated_ledger_source_lines.py` 4 passed in 0.41 s.
- `rederive.py`: exit 0 on clean tree; report page refreshed at `82fa0b16d`, scenarios wall stamp
  refreshed at `fef16efe1` (49 cases, 13.9 s). **Correction (pass4):** this did not leave a
  reproducible page — the report it wrote pinned `1205 fixed by this tree` while live
  `static_delta --base origin/main` at 82fa0b16d/fd7e4d733 is 0/0/0, so `report.py --check`
  exited 1 at fd7e4d733. Fixed in pass4 by rederive on the clean final tip; see
  `curated-more-source-truth-1-pass4.md`.
- `tip_audit.py`: 96/97 (only `suite_green` lander receipt red); `worklog_lint.py`: 0 red.
- `context_map.py --write` then `--check` run last; green (see final commit).
- Wide gates (`verify-fast`/`verify-full`) not run per lane rule; the change is docstring prose.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find`: `not_used` — brief and review named the exact file and counts.
- `make explain`: `not_run` — checks run directly and green/red read from output.
- `make cost`: `not_needed` — no wide gate started; bounded scripts and rederive only.
- `make verdict`: `not_run` — no reds beyond stale context map, fixed by `--write`.
- `make lanes`: `not_run` — edit confined to this lane's worktree.

## Three lines for the next lane

1. Measure live-day counts with the probe at the tip before editing prose; pass2's figures held.
2. `test_curated_ledger_source_lines.py` is 134/134 lines (budget equals size); a prose fix must
   keep the line count or the size check reddens.
3. Rederive on a clean tree refreshes report + wall stamps; commit those derived pins, then run
   `context_map --write` last. A clean rederive can still freeze a live value that later measures
   differently (pass4's report pin bug): re-run `report.py --check` on the committed tree.

## Correction (pass4, 19 Dec)

- The report pin written by this lane at `fef16efe1` (`harness/report/report.{md,html}`,
  measured at `82fa0b16d`) claimed `static delta | 0 introduced (...) · 1205 fixed by this tree`.
  At clean tip `fd7e4d733` live `uv run python scripts/static_delta.py --base origin/main`
  measures **0 introduced / 0 pre-existing / 0 fixed** for ruff, format, pyrefly and sizes (run
  three times: twice by the pass3 review, once by pass4 on a fresh worktree), so
  `uv run python scripts/report.py --check` exited 1 (`1205 fixed` committed vs `0 fixed` live).
- Truthful history: this lane did run `rederive.py` on a clean tree at `82fa0b16d`; the live
  static-delta measurement reported by that run carried the spurious `1205 fixed` base-side
  count, the writer quoted it, and the second clean rederive run (committed as `d61ffc7d4`)
  found `report.py --check` green, so no report rewrite happened then. The same source files
  measure 0/0/0 later with no source change, so the `1205` was a transient base-side static_delta
  measurement, not a property of the tree. Its stdout was never saved, so the exact base-side
  anomaly is not reconstructible from commits or logs (see pass4 worklog).
- Fix (pass4): rederived on the clean final tip, committed the refreshed
  `harness/report/report.{md,html}` (static delta row 0 fixed) and the refreshed derived stamps,
  and verified `report.py --check` exits 0. No product/test logic changed in pass4.
