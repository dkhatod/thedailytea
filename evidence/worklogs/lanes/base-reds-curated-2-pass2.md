# base-reds-curated-2-pass2 — close the fresh_sections / More-page blocker, budgets, D149 record

## 1. Where I started, and why there
- Lane base `lane/base-reds-curated-2` @ `e5d41507d` (integration base `1084f1eaa`), worktree `/tmp/wt-brc2p2` with `harness-local/corpus` present.
- Read first: `harness-local/agent-workflow/briefs/base-reds-curated-2-pass2.md`, `reviews/base-reds-curated-2.json`, pass-1 worklog/STATE, then `form_compose.py`, `route_item_pages.py`, `deskflow.py`, `compose_page.py`, `book.py`, `more_entries.py`, `more_held.py`, `editor/desk_plan.py`, `editor/select.py`, `flow/reading_front.py`, `tests/test_curated_more.py`.
- Reproduced the blocker in 0.88 s: `uv run pytest -q -p no:randomly backend/tests/test_curated_more_title_handles.py` => `1 failed in 0.88s` (`assert handles` -> `[]`).

## 2. Recon that paid, and what did not
- Paid: monkeypatching `form_compose.fresh_sections` to identity vs the reset on `_busy_plan` proved the two states: identity printed 28/42 items with 14 unprinted (all to More, `once.missing` count 14); the reset printed 42/42 with no More and `once` 0. On `live-2026-11-16-desks`: identity `once.missing` count 31; reset `once` 0. So the reset is the correct fix for the desk-flow red and the More page disappears because the paper genuinely prints every item — not because More state is lost.
- Paid: counting the reset paper's pages showed `briefing` p9 91 prims + p10 45 prims = the 36 non-read desk items printed as brief rows; `_busy_plan`'s plan seats 36 full features (`plan.features`), `reading_front` opens 6 reads (shape allowance 6) and demotes 30 to briefs (`news.read_demoted` 30), while the editor's briefing stop (`capped_briefs` + `BRIEFS_PER_DESK=10`, ADR-0100 "BRIEFS_PER_DESK is the ceiling of that count") only counted non-feature `rundown` rows, so the flow printed 30 briefs on a briefing desk.
- Paid: `git show 4701e1e22 -- backend/tests/test_curated_more_title_handles.py` — on 16 Dec the oracle was moved to `_busy_plan()` because "a six-item single-desk paper is More-less since that commit"; the 42-item fixture was validated against the recipe's dropped desk pages (which also broke `once`).
- Did not pay: assuming `spilled_from(built)` or `more_held.committed` lost state through `fresh_sections` (measured: spilled empty, ALSO members empty on this fixture); assuming the recipe body should keep the main pour's pages (the no-recipe paper also prints 42/42, no More).

## 3. Dead ends and their price
- First cut trimmed briefing features in `desk_plan` after pairing: the 20 dropped features came back as pairing partners (`plan.pairings` 6 -> 14, 26 partner ids), so the paper printed all 42 again and the More page still vanished (one debug run). Fixed by excluding the dropped ids from pairing candidates (they are More candidates, never partners).
- A flow-only brief cap was rejected before writing it: the 26 overflow briefs stay in `plan.order` (committed), More prints 20 rows, so 6 required items would be unprinted and `once.missing` would fire; the stop belongs in the plan that commits the print set.

## 4. What I could not find
- No tracked owner text for D149 anywhere in `docs/`, `evidence/` or `harness-local/agent-workflow` (only code comments and lane/review files cite it). The dated `docs/decisions.md` entry quotes those comments verbatim and marks the citation Provisional until the owner wording is archived.
- The review followup about the live-day test's vacuous ledger-key clause is not in this brief's bounded list; left unchanged.

## 5. Where I waited / bounded work
- Desk sitting [a4]+[phone] plus opener fast: 24 passed, 2 deselected in 498.02 s (corpus plans built once per process, ~124 s cold).
- The 3 core nodeids in one process: 3 passed in 207.75 s (plan cache warm after the first).
- `test_curated_edition_shape.py` 7 reds and `test_curated_desk_character.py` 1 red reproduced with changes stashed (8 failed, 9 passed in 10.39 s) — pre-existing, not mine.

## 6. The one deletion I believe in
- Moved `capped_briefs` out of `editor/desk_plan.py` into `editor/brief_stop.py` and `read_allowance` out of `flow/reading_front.py` into `contracts/reads.py`: one owner each, `desk_plan.py` 658 -> 637 lines, `reading_front.py` 140 -> 123, no budget raised.

## 7. Three lines for the next lane
- A recipe must reset `PageFiller` per pour (`fresh_sections`); without it the paper drops desk pages and `once.missing` fires (31 items on live-16).
- A briefing desk's stop (`BRIEFS_PER_DESK`) binds reads-demoted feature briefs as well as rundown rows; `seat_briefing_features` + `capped_briefs(reserved=...)` keep `order`/desk items equal to what prints, and dropped stories are More candidates (`desk.<id>.left`), never pairing partners.
- Reads are chosen by `contracts.reads.choose_reads` for both the editor and the flow, so the plan and the paper cannot disagree on which stories are reads.

## 8. Tests and proofs (evidenced)
- Target: `uv run pytest -q -p no:randomly backend/tests/test_curated_more_title_handles.py` => 1 passed in 0.50 s (was 1 failed in 0.88 s).
- 3 core nodeids (stories live-day, desk flow once [a4], [phone]): 3 passed in 207.75 s.
- Owning fast group (More, More cuts, More marriage, More live, More title handles, cover pairing, pairing returns, desk forms, critic membership + rundown, book, compose_plans): 142 passed, 2 deselected in 16.46 s.
- Desk sitting [a4]+[phone] + opener (two all-corpus opener tests deselected): 24 passed, 2 deselected in 498.02 s.
- Editor/desk/critic fast batch (dedup, limits, desk contract/handoff/page boundary/records/rules/scale/source, critic readings/length/counts, fair selection, lead override, rundown row/source line): 98 passed, 4 deselected in 2.06 s.
- Earlier mixed batch (more, desk_room, desk_editor, editor, reads_without_a_cut, edition_shape, book, compose_plans, desk_truth, desk_character): 150 passed, 8 pre-existing failures (reproduced at base).
- `_busy_plan` after fix: `once` 0 rows, 16 `more:desk:` title handles, desk reason `brief_cap` cap 10, `desk.news.left` 20 destination More; More page p10 66 prims.
- `check_sizes.py` whole tree: 2241 files, 1556 budgets, 0 over budget, 29 over ceiling (same named debt).

## 9. Estimates
- `evidenced`: the briefing stop is the missing rule (measured feature/read/brief counts and More candidates); the previous pass of the test depended on dropped desk pages (identity `once.missing` 14 on the same fixture).
- `unevidenced`: whether any authoring day outside the captured corpus has a briefing desk with more features than reads + `BRIEFS_PER_DESK` (the corpus once/sitting tests are green).

## 10. Tools I did not use, and why

- `make find`: `not_used` — the brief and the review named every owning file; grep + read directly.
- `make explain`: `not_used` — gate shapes read from Makefile/HEAD; no explain lookup needed.
- `make cost`: `not_used` — owned tests were run directly with bounded timeouts and timed.
- `make verdict`: `not_used` — no merge/landing in this lane.
- `make lanes`: `not_used` — all edits are in this lane's own worktree.


## 11. Checks at the final tree
- `make verify-static-changed BASE=e5d41507d`: green — 4 changed python file(s), ruff check/format clean, pyrefly 0 errors, import-contracts green, comments 0 unmarked added, doc headings/freshness/vocabulary/citations green, context-map green after `scripts/context_map.py --write`.
- `uv run python scripts/check_sizes.py --changed --base e5d41507d`: 4 changed file(s) of mine, 0 over budget, 0 over ceiling; whole tree 2241 files, 1556 budgets, 0 over budget, 29 over ceiling (named debt). `desk_plan.py` 637/658 (97 %).
- `uv run python scripts/static_delta.py --base e5d41507d`: PASS — 0 introduced (8 ruff + 3 format pre-existing). Against `--base 1084f1eaa` it names the same 11 findings in files this pass-2 diff does not touch (`backend/app/services/compose.py`, `backend/app/worker.py`, `scripts/land_train.py`, ...); they predate the lane base `e5d41507d`.
- `uv run harness/bin/harness.py check --fail-on-seam --base 1084f1eaa`: passed — 6 seam checks for api, curated, plugins, schema.
- `make log-lint`: 221 tracked logs enforced, 0 red (this log's `## LOG` opens with the `lane start` row).
- `make verify-changed BASE=e5d41507d`: static stage green in 12.0 s (20 passed in 4.16 s + doc sweeps); suite stage NOT MEASURED — the selection took 260 of 879 test files (import depth from `editor/`), memguard killed it at the 4000 MB cap (peak 4006 MB, 331 s), exit 2. Owning tests were run directly instead (sections 8 above).
- `scripts/rederive.py`: clean tree, every pin matches (`adr index`, `concepts`, `scripts inventory`, `census`, projection quotes, `EXPECTED` 208, reachable counts, report, `walls-refresh` 0 of 4 at the read tree).
- `scripts/tip_audit.py --require-tip`: 91/92 pass, 1 red — `suite green at this tree` (`evidence/suite_green.json` stale, read at 6732fa6101bd): the suite receipt is the lander's, never a lane's; 0 of 4 walls stale.
- Final tree clean; `uv run python scripts/context_map.py --write` ran last and `--check` is green.

## LOG
```jsonl
{"t": "2026-12-19T04:40:00Z", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-19T05:00:00Z", "stamp": "observed", "cmd": "uv run pytest -q -p no:randomly backend/tests/test_curated_more_title_handles.py", "exit": 1, "why": "reproduced blocker: assert handles [] in 0.88s"}
{"t": "2026-12-19T05:00:00Z", "stamp": "observed", "cmd": "uv run pytest -q -p no:randomly backend/tests/test_curated_more_title_handles.py", "exit": 0, "why": "fixed: 1 passed in 0.50s"}
{"t": "2026-12-19T05:00:00Z", "stamp": "observed", "cmd": "uv run pytest -q -p no:randomly stories-live-day desk-flow[a4] desk-flow[phone]", "exit": 0, "why": "3 passed in 207.75s"}
```
