# curated-oracles-repin-1 — work log

## LOG

```jsonl
{"t": "2026-12-19T01:13:00-05:00", "stamp": "observed", "why": "lane start (worktree /tmp/wt-cor1 from lane/curated-template-wins-fix-1 @ 29943ebb6)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/page_hashes.py --check", "exit": 1, "why": "6/6 moved at findings only, 3.9 s; pre-d8a 1b1fd36b5 composed to baseline hashes 6/6 and differed from HEAD at exactly one leaf per plan (findings[i].params.tried)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_page_hashes.py -q --tb=line", "exit": 1, "why": "1 failed, 6 passed in 1.08 s (golden hash node, findings-only)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_variety.py -q --tb=short", "exit": 1, "why": "6 failed, 5 passed in 222.36 s"}
```

**Wall clock:** in progress   **Commands:** 4   **Guarded seconds:** n/a
**Tip at start:** 29943ebb6d4a3a0bf91088785b0f0ea9ba6443e0   **Tip at end:** in progress   **Files touched:** in progress

## 1. Where I started, and why there
Lane worktree /tmp/wt-cor1 (git coworktree add) from lane/curated-template-wins-fix-1 @ 29943ebb6; pre-d8a
comparison worktree /tmp/wt-pred8a at 1b1fd36b5 (d8aec9326^); corpus present; OptMem skipped.

## 2. The recon that paid, and the recon that did not
- Cheap-day plan comparison pre-d8a vs HEAD: pages/ledger/reading_order/score equal 6/6, only findings[3].params.tried
  (quiet), findings[14]/[17] (watching), findings[23] (nopictures) moved by one declined-offer string.
- Brief premise correction: 4da91b33b does not add declined offers to tried; it removes the declined offer name from
  tried because search.arrangements now composes only the default map (ADR-0088 amendment 39,
  arrangement_offer.py::declined_offers keeps them in the allowance denominator). Page output unchanged.

## 3. Decisions, and what decided them
- Re-pin page_hashes.json only after proving pre-d8a page equality at leaf level (not merely field digest).
- Re-baseline page_compositions_baseline.json for both refetched nights from current accepted paper.
- Variety: re-pin the six nodes named by brief item 3, recording that two of them are audit class C
  (room-wire corpus drift) explicitly assigned here by brief item 3 / audit recommended lane 2.
- Leave every other B/C cluster red and untouched.

## 4. Dead ends, with their price
- Pruning every `tried` key from the HEAD dump and comparing to baseline did not match because baseline itself carries
  the unchanged int `tried=2` leaf; direct pre-d8a vs HEAD leaf diff instead proved exactly one changed leaf per plan.
- /tmp script shadowed stdlib `struct` (sys.path[0]); scripts live in /tmp/cor1.

## 5. What I could not find
(to fill)

## 6. Where I waited
- test_curated_variety.py compose ~222 s; page-composition nights ~60 s each.

## 7. What I would delete, and what I would keep
(to fill)

## 8. What I would tell the next lane, in three lines
(to fill)

## 9. Honest numbers
(to fill)

## 10. Tools I did not use, and why (an enum, not a feeling)
`make cost` — not_needed (no expensive gate started); `make verdict` — not_run (B/C reds enumerated from audit);
`make reds` — not_used (anchored on audit cluster table); `make find` — wrong_shape (known file paths from brief);
`make explain` — not_run; OptMem — not_used (brief says skip).
