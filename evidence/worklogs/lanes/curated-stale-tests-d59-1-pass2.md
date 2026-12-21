# curated-stale-tests-d59-1-pass2 — work log

## LOG

```jsonl
{"t": "2026-12-19T05:20:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-19T05:25:00-05:00", "stamp": "observed", "cmd": "git grep D173/D174/D172/D183/D221 and read band.py, row.py, page_end.py, page_end_hole.py, composition-engine.md:252-253", "exit": 0, "why": "verified every citation and the full primitive owner set before editing"}
{"t": "2026-12-19T05:26:00-05:00", "stamp": "observed", "cmd": "probe group_stories on corpus for room-wire counts", "exit": 0, "why": "429 total: 109+107+107+106"}
{"t": "2026-12-19T05:28:00-05:00", "stamp": "observed", "cmd": "TDTOBS_TEST_TIMEOUT_SECONDS=0 uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_stories.py backend/tests/test_curated_drawing_second_consumer.py", "exit": 0, "why": "11 passed in 18.02 s"}
{"t": "2026-12-19T05:31:00-05:00", "stamp": "observed", "cmd": "TDTOBS_TEST_TIMEOUT_SECONDS=0 uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_pairing_reading_page.py::test_a_reading_page_prints_no_other_story", "exit": 0, "why": "1 passed in 160.37 s after owner tightened to page.desk"}
{"t": "2026-12-19T05:34:00-05:00", "stamp": "observed", "cmd": "mutant page_end_hole.py owner -> next other real desk; pairing reading-page node", "exit": 1, "why": "48 misowned, FAILED in 150.26 s; restored"}
{"t": "2026-12-19T05:35:00-05:00", "stamp": "observed", "cmd": "mutant curated_story_labels.py drop room-wire-quiet; stories node", "exit": 1, "why": "named 322 != 429, FAILED in 2.92 s; restored"}
{"t": "2026-12-19T05:37:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py && uv run python scripts/context_map.py --write", "exit": 0, "why": "size budget 110 -> 109; context-map written"}
{"t": "2026-12-19T05:38:00-05:00", "stamp": "observed", "cmd": "make verify-static-changed BASE=71547a82aa9d1dc9f88e8a85d9a578c5850137f9", "exit": 0, "why": "CODE 0; only pre-existing doc-freshness review-rubric note"}
{"t": "2026-12-19T05:39:00-05:00", "stamp": "observed", "cmd": "static_delta --base 71547a82; check_sizes --changed; check_comments --changed; harness check --fail-on-seam --base 71547a82", "exit": 0, "why": "PASS 0 introduced; 0 over; 0 unmarked comments; no seam touches"}
{"t": "2026-12-19T05:52:00-05:00", "stamp": "observed", "cmd": "make verify-changed BASE=71547a82aa9d1dc9f88e8a85d9a578c5850137f9", "exit": 0, "why": "green: 14 passed, 0 failed, 0 skipped; static 18.9 s + tests 435.6 s = 457.8 s; 3 changed test files"}
{"t": "2026-12-19T05:53:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 0, "why": "96/97; only lander suite_green receipt stale at f3dab3b70fdc"}
```

**Wall clock:** 2026-12-19T05:20:00-05:00 → 2026-12-19T05:54:00-05:00 (34 min)   **Commands:** 12   **Guarded seconds:** unknown
**Tip at start:** 71547a82a   **Tip at end:** f4dd6a0ff   **Files touched:** 10

## 1. Where I started, and why there
Read the pass2 brief, `docs/harness/HEAD.md` and `harness-local/agent-workflow/reviews/curated-stale-tests-d59-1.json` on base `71547a82`; created `/tmp/wt-stale1p2` with `git coworktree add` (corpus present, skip OptMem). The three blockers were all real on the base: the note said band primitives sit only in `preview:band:<story>` / `tape:<item>`, cited D173 (absent from the tree and history) and misread D221, and the pairing test accepted any real desk in the edition.

## 2. The recon that paid, and the recon that did not
Paid: reading `flow/band.py` (`_rendered_uncached` line 247, `_spotlight` lines 303/340), `flow/row.py` `preview_grid` line 173, `flow/page_end.py` `fill_last_page` line 382 and `flow/page_end_hole.py` `page_hole_entries` line 204 proved the two owner shapes (cut story id or `desk:{page.desk}`) and the three group prefixes; `git grep` proved D172 is tracked at band label/pool, D183 at `band_max_per_edition`, D221 at offer order/own picture, and D173 has no carrier. A corpus probe gave the named room-wire count 429 (109+107+107+106). Did not pay: a threshold sweep 0.30–0.40 (0.33 gave named 433 but also 3 stray and 1 gold negative, not an isolated count mutation).

## 3. Decisions, and what decided them
- `docs/decisions.md` note: made Provisional and linked to `composition-engine.md §10` lines 252-253; named every product group `band:<owner>`, `preview:band:<owner>`, `preview:band-rows:<owner>` with owner = cut story (page feats) or `desk:{page.desk}`, plus `tape:<item>` picture; cited D172/D183/D221/D128/D130 only at their tracked code/doc carriers; dropped D173 and the stale GAP-01 path/line. Reversal cost: docs-only.
- `backend/tests/test_curated_pairing_reading_page.py`: removed the edition-desk set and asserted `owner == f"desk:{page.desk}"`. The worklog p28 note (substack feature, band owner `desk:news`) holds because that page's own desk is `news`; the corpus node is green. Reversal cost: one assertion + one line.
- `backend/tests/test_curated_stories.py`: pinned named room-wire pairs at 429 in the existing three-line assertion slot (file stays at its 253-line budget); module docstring notes the pin. Reversal cost: one line.
- `backend/tests/test_curated_drawing_second_consumer.py`: docstring line 159 now says two news articles on the news desk's reading form (matches file docstring lines 6-7).
- `docs/composition-engine-gaps.md` GAP-01: replaced drifted line references (`membership.py:39`, `more_entries.py:105/240`, `page_end.py:241`, `book.py:531`) with symbols (`once`, `collect_more`, `printed_ids`, `flow/band.py` + `fill_last_page`, `_cover_claim`); docs-only, removes the stale path the note quoted.

## 4. Dead ends, with their price
- A wrong-desk mutant hardcoded to `desk:news` would not bite pages whose `page.desk` is `news`; used `next(d.desk_id for d in plan.desks if d.desk_id != page.desk and d.item_ids)` so every desk hole gets a different real desk (~1 min to choose).
- The lowered-threshold probe was not an isolated room-wire mutation: it also broke gold-negative/stray assertions. Used the named-capture drop mutation, which the count line catches first at 322 != 429 (~1 min).
- The first `verify-static-changed` run exited 1 on the stale derived context map before `rederive`/`context_map --write`; re-ran after writing it, exit 0.

## 5. What I could not find
No tracked owner record for the 2 December "From More" band acceptance (archived GAP-09 itself says the ruling that accepts it is not in `docs/`), so the note is Provisional and cites GAP-01/GAP-09 plus code carriers. The AniList label file remains absent (unrelated skip). No isolated product mutation changes only the named room-wire pair count; the 429 pin is proved by the capture-drop mutation.

## 6. Where I waited
The pairing reading-page node took 160.37 s green and 150.26 s as the wrong-desk mutant; the fast batch took 18.02 s; static gates ~1 min; scoped verify-changed took 457.8 s (static 18.9 s + 3 test files 435.6 s).

## 7. What I would delete, and what I would keep
Deleted in this lane: the stale line references in GAP-01 and the false band-owner sentence in the decisions note. Keep: the 429 named-capture pin and the exact `desk:{page.desk}` equality — both are cheap and stop the two scope leaks the review named.

## 8. What I would tell the next lane, in three lines
The band has two owner shapes, not one: `band:<owner>`, `preview:band:<owner>`, `preview:band-rows:<owner>` with owner a cut story id or `desk:{page.desk}`, plus the picture `tape:<item>`. Never accept "any real desk"; `page.desk` is the contract and p28 is `desk:news` not the feature's desk. Check the tracked carrier before writing a D-number: D173 does not exist, D183 is the ration, D221 is the offer order.

## 9. Honest numbers
Evidenced: 160.37 s green pairing node, 150.26 s wrong-desk mutant red, 2.92 s room-wire mutant red, 18.02 s fast batch, 110→109 line budget lowered, 457.8 s scoped verify-changed green (14 passed, 0 skipped; static 18.9 s + tests 435.6 s). Unevidenced: about 10 min saved by not re-running the unchanged phase2/kicker/drawing mutation nodes (their code paths are untouched); not counted in any total.

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make find`: `not_used` — the review named exact files and symbols; read them directly.
- `make explain`: `not_run` — the red mutation output and gate logs named the fixes.
- `make cost`: `not_needed` — no wide gate; bounded node runs only.
- `make verdict`: `not_run` — the lane reports its nodes; the lander owns the merge question.
- `make lanes`: `not_run` — all edits live in this lane's own worktree.

## Lander instructions — land-79 (do not merge here)
1. Train order: **land/land-79 first**, then this lane (`lane/curated-stale-tests-d59-1-pass2`), then desk/phone/more/order, then debloat A/B; rederive/`context_map --write` and stamp refresh last.
2. Rename imports on the merged tree: land-79 deleted `backend/app/curated/dev` and renamed it to `probes`. Rename `app.curated.dev.review` → `app.curated.probes.review` in `backend/tests/curated_real_nights.py:7`, `backend/tests/test_curated_route_desk_form.py:9`, `backend/tests/test_curated_story_dupes.py:13`, and every inner import in `backend/tests/test_curated_stories_phase2.py`; `test_curated_pairing_reading_page.py` imports `curated_real_nights`, so it fails until that rename lands.
3. Conflict `backend/tests/test_curated_pairing_reading_page.py`: keep the `probes` import rename and this lane's `owner == f"desk:{page.desk}"` invariant; re-run the six rewritten nodes on land-79's product (where `flow/page_end.py` moved to `flow/pages/page_end.py`; group ids unchanged).
4. Conflict `backend/tests/test_curated_stories_phase2.py`: land-79 rewrote the D59 live-day test to require every member prints once in More while this lane accepts printed-once-or-refused; land-79 also carries `more_entries._committed` and the `flow/pages/` move. Land-79's product is the stronger contract: resolve to land-79's once-printed assertion, re-run the phase2 node on the merged tree, and do not keep the weaker refusal branch unless the merged product still refuses members.
5. `docs/decisions.md`: both append at end; concatenate chronologically and keep this pass2 note (which replaces the old lane's faulty note) once.
6. Derived conflicts (`STATE.md`, `evidence/context-map.json`, `scripts/concepts.json`, `scripts/size_budgets.json`, `scripts/tests/test_check_sizes_write_tree.py`, `scripts/tip_stamps.json`): resolve by re-running `uv run python scripts/rederive.py && uv run python scripts/context_map.py --write` and a final stamp refresh; never raise a size budget. Re-run the six nodes after each product lane and on the final tree.
