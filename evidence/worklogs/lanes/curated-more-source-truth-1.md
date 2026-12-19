# curated-more-source-truth-1 — work log

## LOG

```jsonl
{"t": "2026-12-19T04:57:50-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/curated-more-source-truth-1 /tmp/wt-more1 lane/curated-oracles-repin-1", "exit": 0, "why": "lane worktree from d04faa03d; corpus present"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_TEST_TIMEOUT_SECONDS=0 uv run pytest backend/tests/test_curated_rundown_source_line.py backend/tests/test_curated_short_entry_landings.py -q --timeout=0 -p no:randomly", "exit": 1, "why": "baseline red capture: 5 failed, 5 passed"}
{"t": null, "stamp": "none", "cmd": "uv run python - (plan.rundown_more live-2026-11-16, merged rows 17)", "exit": 0, "why": "recon: plan has 19 entries/257 items, merged 17, theverge.com count 18"}
{"t": null, "stamp": "none", "cmd": "uv run python - (book.compose live a4/phone after restoring closing)", "exit": 0, "why": "recon: legacy a4 17 rows, text has BBC News, 24 more and theverge.com, 18 more; phone 17 rows/head gap 32/no folio overlap"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_rundown_source_line.py backend/tests/test_curated_short_entry_landings.py -q --timeout=0 -p no:randomly", "exit": 0, "why": "post-fix owning files untimed: 10 passed in 670.47 s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest (mutation: _rundown_more count+1 and groups[1:]) node2 + node4", "exit": 1, "why": "mutation proof: changed 18 pin and new 17-row phone pin both fail (16 == 17)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_page_compositions.py backend/tests/test_page_hashes.py", "exit": 1, "why": "unconditional close_pages changed desk-day oracles; scoped fix to legacy path"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_page_hashes.py backend/tests/test_curated_book.py backend/tests/test_curated_more_title_handles.py", "exit": 0, "why": "35 passed after legacy-scoped closing"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_page_compositions.py", "exit": 0, "why": "6 passed in 171.56 s; desk pages unchanged"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base d04faa03d", "exit": 0, "why": "2 changed files 0 over budget"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed d04faa03d", "exit": 0, "why": "0 unmarked comments added"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base d04faa03d", "exit": 0, "why": "static_delta PASS: 0 introduced"}
```

## 1. Where I started, and why there
Brief `curated-more-source-truth-1` at `d04faa03d`; read HEAD, study cluster 15, GAP-09, ADR-0101
decision 59 context, and the two owning test files. The five nodeids already assert the restored
rows and phone geometry; they are not stale C tests.

## 2. The recon that paid, and the recon that did not
Paid: printing the live plan's `rundown_more` (19 entries, 17 merged rows, `theverge.com` count 18)
and grepping `book.py` history: `9820078f76` moved `close_pages` into the `else:` of More pages,
so every day with More lost the end panel and its `rundown:more:` rows. Also paid: the
`test_curated_page_compositions`/page-hashes run, which showed unconditional restore also changed
desk days (out of scope, desk lane); scoping the closing restore to the legacy (`not plan.desks`)
path keeps desk oracles untouched.
Did not pay: initially wondering whether row geometry needed new pagination code; the restored
closing source-row block already fits the phone back-cover page with head gap 32 px and no folio
overlap (measured).

## 3. Decisions, and what decided them
- Restore `close_pages` before More only for the legacy paper (no desks), and let `move_close` carry
  the mark/goodbye to More's last page; desk papers keep their existing `more_ending` path because
  desk items are named inside each desk and desk oracles/lane are out of scope.
- Re-pin the Verge row count 14 -> 18: the live plan's accepted cut (`9820078f76`, feature priced by
  its printed cut) leaves 4 more Verge stories in More; decision 59 still requires the host row and
  all hosts are asserted in the composed paper.
- Keep the test file within its 186-line budget by deleting stale historical docstring lines and
  combining the two phone row pins into one chained assertion; book.py stays 651/651.

## 4. Dead ends, with their price
Unconditional `close_pages` for all papers: 2 failed oracle tests in 166 s
(`test_only_the_composed_desk_s_pages_move` x2, page hashes 3 cheap days); reverted and narrowed to
the legacy path in a few minutes. First phone pin draft added 8 lines and pushed the test file to
192/186; fixed by trimming stale docstring text and combining asserts.

## 5. What I could not find
Owner decision 59's original inbox row is not in this worktree; its contract is stated in
`contracts/facts.py`, `flow/source_lines.py`, ADR-0101 and the owning tests, which are sufficient.

## 6. Where I waited
Owning tests are slow: baseline 5 failing nodes 791 s (13:11); post-fix full owning files 670 s
(11:10); mutation proof 245 s; page-compositions oracle 171.56 s; page hashes + fast book tests 5.31 s.

## 7. What I would delete, and what I would keep
Delete `more_ending` eventually if desk papers move to the same closing path; kept now because the
legacy-scoped fix must not disturb desk paper pages. Keep `move_close` as the one ending carrier.

## 8. What I would tell the next lane, in three lines
If the desk lane restores the end panel on desk papers, re-pin the two refetched composition nights
and the cheap page hashes together with evidence. Run the owning files with `--timeout=0` and
`TDTOBS_TEST_TIMEOUT_SECONDS=0` (11 min). The plan's Verge count is 18 on this tree; don't drop rows
to satisfy an old 14 pin.

## 9. Honest numbers
- 5 B-class nodes red -> green on the same corpus (5 failed in 791.21 s baseline; 10 passed in
  670.47 s final owning files).
- 17 merged source rows on live legacy a4 and phone; phone head-to-first-row gap 32 px (>=24),
  no row/folio overlap (evidenced: compose probe + node 4 pin).
- 1 mutation run (2 nodes) failed both changed/new assertions (evidenced: 16 == 17, missing row count).
- Static delta PASS, 0 over budget, 0 unmarked comments, 35 fast tests + 6 composition oracle tests
  green (evidenced command rows above).
- Estimate of lane wall time ~70 min (unevidenced rough clock).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find`: `not_used` — brief and audit named the exact nodes and files.
- `make explain`: `not_run` — reds read directly from pytest output.
- `make cost`: `not_needed` — no wide gate started; bounded owning runs only.
- `make verdict`: `not_run` — baseline reds were reproduced directly on this corpus.
- `make lanes`: `not_run` — all edits are in this lane's own worktree; no shared claim.
