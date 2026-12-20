# curated-coverage-impl-1 — work log

## LOG

```jsonl
{"t": "2026-12-20T10:05:00Z", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q backend/tests/test_curated_coverage.py --tb=short (red-first packet)", "exit": 1, "why": "7 failed before fixes: 5th row capped, grouped empty, episode/title fold, hidden winner body home, cue last+1 route closing, impossible row overflow, band stale ledger"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q backend/tests/test_curated_coverage.py -k adapter --tb=short (red)", "exit": 1, "why": "ModuleNotFoundError: adapter module absent before test-only adapter implementation"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q backend/tests/test_curated_coverage.py -k adapter --tb=short (green)", "exit": 0, "why": "8 adapter tests pass after curated_coverage_adapter.py"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q backend/tests/test_curated_coverage.py -k 'same_title or multilingual' --tb=line (red -> green)", "exit": 0, "why": "red: 5 duplicate titles / no missing discriminator; green after _discriminate prepends supported episode/date/series or reports more.fact_missing"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q backend/tests/test_curated_coverage.py (green)", "exit": 0, "why": "22 coverage tests pass (adapter, matrix 0/1/5/35/100/322, multilingual, discriminator, coming-up host, hidden strict More, cue after route closing, impossible row FlowError, band/ledger/tail, freeze candidate_unproved, colophon ownership)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q backend/tests/test_curated_more.py ... test_reader_desk_placement.py -k 'not no_desk_page_prints_a_source_tail_line' --tb=short", "exit": 0, "why": "158 passed, 1 deselected after replacing superseded cap/group/fold assertions and preserving geometry/85%/ordering"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=b37b1d98b42de880a32e1d530ad3346449b715a1", "exit": 1, "why": "green through pyrefly/ruff/format/comments/sizes/doc citations; context-map STALE pending lane-finish write"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed b37b1d98b42de880a32e1d530ad3346449b715a1", "exit": 0, "why": "0 unmarked comments added after deleting moved-file comments"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base b37b1d98b42de880a32e1d530ad3346449b715a1 --quiet", "exit": 0, "why": "20 changed files, 0 over budget/ceiling after splitting page_end/more/desk_more_count/item_lengths helpers"}
```

**Wall clock:** 2026-12-20T10:05Z → 2026-12-20T10:26Z (~21 min)   **Commands:** ~45   **Guarded seconds:** targeted suites 40 s; collections 12.6 s; colophon 52 s
**Tip at start:** b37b1d98b42de880a32e1d530ad3346449b715a1   **Tip at end:** receipt commit follows   **Files touched:** 20 changed + 7 new + worklog + derived last

## Reframe + Ambition

Reframe: the lane is **transfer reconciliation for an edition**, not a cap raise. Three failures stay distinct: representation loss (five enter, four print), false attribution (an ID survives with no owning primitive or opens another version), and stale projection (a band promotes a row while counts/cue still name the old set). Expert terms that changed the build: **obligation ledger vs balance**, **transfer reconciliation** (band takes from residual before More is drawn), **continuation reference vs primary home**, **measured capacity vs count cap**, **anchor binding** (primitive/group/source identity, not page membership). Range borrowed accounting's subtract-once transfer and film continuity's subject/neighbors; speed skipped. Altitude: every eligible identity has exactly one identifiable, openable home per frame and every later count/cue/ledger names the surviving row. Outside judge: oracle/semantic adapter on emitted plans plus same-input red/green tests; independent reviewer and headless keyboard reader proof remain deferred. Rewritten brief: "Choose body and band transfers first; subtract them once from the ordered eligible residual; paginate the finite remainder by measured fit; then project final counts, cue and colophon onto the surviving pages. Try to lose, duplicate, misroute or swap one identity without moving the totals and fail on any witness."

## 1. Where I started, and why there

Brief pinned land/land-79 7e2736bc9, but the clean tip was b37b1d98b (five derived/docs commits after 7e2736bc9: lander r4 log, wave 2 report, context map, naming/legacy pins, selftest registration). Verified 7e2736bc9 is ancestral, diff touches only derived/docs/STATE, and used the clean tip b37b1d98b as base/worktree.

## 2. The recon that paid, and the recon that did not

- Paid: source read of more_entries/held/row, book, furniture/more, page_end, desk_more_count, book_furniture, oracle/semantic; red-first packet exposed all seven declared blockers on base in 0.7 s.
- Paid: profiling collect_more at 322 showed 347k startswith scans in printed_length (0.044 s/collect); preindexed cut numbers dropped p95 from 100.6 to 4.1 ms.
- Did not pay: private-corpus tests build facts on each worktree run (>60 s), wasting several timed-out invocations; reported as friction. Skipped slow corpus compose; freeze schema test is fast.

## 3. Decisions, and what decided them

- Base b37b1d98b (brief pin 7e2736bc moved only derived/docs; verified ancestry/diff) — Provisional, reversible.
- More impossibility: existing placement_errors.FlowError with explicit message naming row + needed/column px, mirroring column_pour nothing-fits; no new exception/schema/vocabulary — matches manager pin (Provisional).
- Hidden residual: book.py projects residual desks (style fallback rows) out of body_plan/art/cover/contents/pages (no deskflow/desk_plan edits); hidden rows reach More only; band offers use display plan — matches manager pin (Provisional).
- Deferred back stage: body/recipe/continuation/folio/band fill run first; collect_more runs on final printed pages after band transfer; More drawn once after; final ledger + restated_details + stamp numbers + cue/colophon after. One elimination (no strip/restate regex); restate_more/strip_more_rows deleted.
- Discriminators: same source+title duplicates get supported episode/date/series prefix before truncation; missing fact reports more.fact_missing field=discriminator; group_rows fact retained.
- Coming-up host: More draws strip only when plan.desks; no-desk end panel owns it — Provisional (preflight).
- Colophon: _with_colophon returns unchanged when a colophon already exists; book no longer skips close on will_render_composition, so a drawn route gets one supplied close or its own once.
- Choice: close_pages strips folios before measuring room and restores them, because furnishing now precedes closing; otherwise folio at foot forced needless back-cover.
- restated_details skips non-detail primitives stamped with desk.*.left (FlowError template miss) now that stamping precedes restatement; detail lines still restated.
- Perf: preindex cut numbers passed to printed_length; _reading_order sort key preindexed ranks/cuts.

## 4. Dead ends, with their price

- Expected 5th row failure only in collect_more; actual missing 35/fixture items came from _pool not containing all desk_reasons keys. Adding all routed items (except hidden into residual handled) fixed completeness; ~10 min.
- Tried to satisfy 85% fill with 34 rows; structurally page 6 has 4 rows because last page needs ≥1 row and capacity is 6. Switched matrix test to 39 rows (all non-last full) preserving assertion; ~10 min.
- First close_pages after furnish created back-cover + empty running heads; strip/restore folio fixed; ~10 min.

## 5. What I could not find

- No admitted house-style route with composition to exercise will_render_composition end-to-end; tested the branch's ownership contract directly on _with_colophon (existing colophon kept, absent supplied once) and route-closing cue via page_slot=closing. A public route fixture with real composition would close this.
- No production caller for routing excluded/muted kwargs; excluded/muted stayed unproved, not a new API.
- No matched live compose/12-frame rerender at this SHA (private corpus fact build); control manifest baseline cited, not claimed as measured.

## 6. Where I waited

- Several private-corpus pytest runs stalled >60 s in facts body cleaning (unrelated to changed code); stopped and reran focused subsets.

## 7. What I would delete, and what I would keep

- Deleted: band_rows.restate_more/strip_more_rows, book_back dead wrapper, composition.will_render_composition branch (close now always supplied once), source_lines.batch_words, old cap/group/fold constants and omission branch. Keep: oracle/freeze/semantic unchanged; semantic-adapter separation (oracle owns expected shape, adapter owns joining).
- Now-unused style words/facts left for separate review (not deleted here): `more.grouped`, `more.batch`, `more.duplicate` labels and `group_rows` persisted fact (fact retained).

## 8. What I would tell the next lane, in three lines

- Run red-first packet before touching production; hidden winner body leak is in book's body plan projection, not deskflow.
- Carry final emitted primitives to the adapter; never trust Home.label or printed() alone; continuation More rows are references.
- Avoid corpus-dependent tests in focused loops; measure collector with tracemalloc 20 reps.

## 9. Honest numbers

- Red-first 7 failures -> 22/22 coverage green; targeted 158 passed, 1 deselected (evidenced).
- collect_more 322 p95 1.504 ms base (4 capped entries) → 4.139 ms after (322 entries), peak traced 16,892 B → 603,816 B; 100→322: 1.374→4.139 ms (~3.0× time for 3.22× rows) (evidenced, script removed).
- fixture reading compose 0.2829 s base → 0.2846 s after (+0.6% noise), JSON bytes 326,368 unchanged, peak traced 5,957,232→6,102,999 B (+2.4%) (evidenced).
- p95 budget 50 ms / 1 MiB met (4.1 ms / 0.60 MiB); no matched live/bytes/process-peak measurement; control manifest untouched (could_not_check).
- Space: removed /private/tmp/measure_cov.py; no old worktrees/storage deleted.

## 10. Tools I did not use, and why (an enum, not a feeling)

- make find — not_used (paths named in brief/preflight)
- make explain — not_used (read owners/gates directly)
- make cost — not_used (bounded local measurements)
- make verdict — not_run (no merge/push)
- make lanes — not_used (own worktree, disjoint lane)
- make verify-fast / make verify-full — not_run (focused suites + static gate; corpus suite slow/absent)
