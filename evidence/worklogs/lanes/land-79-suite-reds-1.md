# land-79-suite-reds-1 — work log

**Wall clock:** 2026-12-20T01:54:54-05:00 → 2026-12-20T02:05:00-05:00   **Commands:** ~60   **Guarded seconds:** ~290 (tests) + checks
**Tip at start:** 825ef2887 (code tree 9b62c56b7)   **Tip at end:** final lane commit follows this log   **Files touched:** 20 (code/tests/generated/derived/worklog)

## LOG

```jsonl
{"t": "2026-12-20T01:54:54-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git status/log/rev-parse; read brief, docs/harness/HEAD.md, STATE.md, land-79-80-steward-1 worklog, be-ambitious and TDD skills", "exit": 0, "why": "confirmed branch lane/land-79-suite-reds-1 at 825ef2887 and code base 9b62c56b7"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly --timeout=0 7 red files", "exit": 1, "why": "reproduced 8 deterministic reds in worktree (corpus present): tokens CSS:807, desk_rules episode desk.claim vs desk.kind, page.part unasserted, stale fit.more_last_page allowlist, duplicate page_parts stem, 2 page_end_hole AttributeError, corpus_snapshot phone#12/#14 drift; 52 passed 89.20 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/export_tokens.py", "exit": 0, "why": "regenerated tokens.generated.css from tokens.json (section.spine rows, +5 lines, 900 lines)"}
{"t": null, "stamp": "none", "cmd": "git mv backend/app/curated/flow/pages/page_parts.py part_adapter.py + update refs; edit desk_rules/page_parts reason test/allowlist/band_rows/skip guards", "exit": 0, "why": "fix each red at owner: episode rung desk.claim matches facts.episode claim + desk_records oracle; assert page.part; remove stale allowlist; remove duplicate stem; restate_more name fallback; guard 2 corpus truth tests"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_corpus_snapshot.py --snapshot-update", "exit": 0, "why": "deliberate golden update; diff only phone section labels #12/#14/#15; test failed at its own birth commit 3ab5d250a"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly --timeout=0 tokens/desk_rules/reason_coverage/naming/page_end_hole/corpus_snapshot + new page.part test", "exit": 0, "why": "56 passed in 13.54 s"}
{"t": null, "stamp": "none", "cmd": "TDT_CORPUS_DIR=/tmp/no-corpus-xyz ... uv run pytest -q backend/tests/test_curated_desk_paper_truth.py -rs", "exit": 0, "why": "absent-corpus simulation: 1 passed, 4 skipped (private corpus absent: NOT MEASURED) in 0.36 s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q paper_truth + page_parts + 2 blocks_layout + 1 proof_sheet nodes", "exit": 0, "why": "29 passed in 181.56 s (corpus present; includes new test and renamed import sites)"}
{"t": null, "stamp": "none", "cmd": "git bisect 3ab5d250a..0d2fa215b (assumed good boundary) + direct boundary check", "exit": 0, "why": "bisect named ab90501e but direct check showed 3ab5d250a itself fails identically; golden was stale at birth, not product drift"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 9b62c56b7 --base 9b62c56b7", "exit": 0, "why": "13 changed files, 0 over budget, 0 over ceiling"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed 9b62c56b7", "exit": 0, "why": "0 unmarked comments added"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 9b62c56b7", "exit": 0, "why": "PASS: ruff/format/pyrefly/sizes 0 introduced, 0 pre-existing, 0 fixed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (dirty tree)", "exit": 0, "why": "concepts path and size-write pin updated; report/stamps skipped on dirty tree"}
{"t": null, "stamp": "none", "cmd": "TDT_*_CORPUS absent uv run pytest -q 7 red files", "exit": 0, "why": "fresh-clone simulation: 56 passed, 4 skipped in 15.38 s"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=9b62c56b7", "exit": 0, "why": "green for 13 changed python file(s): 20 tests, ruff/format/pyrefly 0, vulture 439 current/0 new, sizes 0 over, import-contracts green, comments 0 unmarked, context-map green"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 0, "why": "enforced 265 tracked logs 0 red; §10 0 unknown values; LOG 0 opening-only"}
```

## 1. Where I started, and why there

Read the brief, HEAD standard, steward r3 STATE/worklog, and the four owners' files. Confirmed the branch was
`lane/land-79-suite-reds-1` at 825ef2887 with the code tree at 9b62c56b7. The first local pytest run reproduced eight
of the ten deterministic reds in 89.20 s (the other two were the fresh-clone-only corpus-absent desk-paper-truth
tests; a no-corpus env simulation reproduced those as skips after the guard, and the isolated pre-fix failure was
already recorded in the steward worklog). I also verified the snapshot golden against its birth commit.

## 2. The recon that paid, and the recon that did not

- Paid: running all seven red files once showed the exact product/test owner of each red, including that the
  `page_end_hole` SimpleNamespace desks were missing only `.name` while `DeskPlan` requires it.
- Paid: reading `desk_records` oracle and the `facts.episode` claim history showed the episode rung is intentionally
  `desk.claim`; the older `desk_rules` row still expected the pre-claim `desk.kind`.
- Paid: direct boundary check of the snapshot golden at 3ab5d250a; it already failed there with the same
  phone#12/#14/#15 section-label diff, proving a stale-at-birth golden rather than product drift.
- Bought nothing: the git bisect run over 4287 commits (assumed-good boundary 3ab5d250a was never tested before
  being marked good) named ab90501e; testing the boundary immediately refuted that attribution. Cost ~1 min.

## 3. Decisions, and what decided them

- Tokens: regenerate the generated CSS with `scripts/export_tokens.py` (owner), never hand-edit; diff only the five
  `section.spine` rows.
- Episode rung: update `test_curated_desk_rules` episode expectation to `desk.claim`, matching the existing
  `test_curated_desk_records` oracle that pins `("watching", "desk.claim")` for the new `facts.episode` claim.
- `page.part`: add an asserting test in `test_curated_page_parts.py` (code, kind `layout`, params desk/part/item/frame,
  and page.reasons carrier); delete the now-stale `fit.more_last_page` allowlist row.
- Duplicate stem: rename the old flow adapter `flow/pages/page_parts.py` to `part_adapter.py` and update its three
  code import sites, module list, docstrings, and concept path; do not raise the ratchet.
- Band fixture: `restate_more` now falls back to `desk.desk_id` when a partial test desk record has no name; real
  `DeskPlan` records are unchanged.
- Corpus tests: add the file's existing private-corpus guard to the two missing `desk_paper_truth` tests; no blanket
  skip. Snapshot golden updated deliberately with `--snapshot-update` after reviewing the three-line diff (test
  already red at birth; no product behavior change).

## 4. Dead ends, with their price

- Bisect attribution to ab90501e because I marked 3ab5d250a good without first running the test there; direct run
  at 3ab5d250a failed identically. ~1 min, refuted by one command.
- First assumption that the corpus snapshot used the private corpus was wrong: it uses the tracked
  `tests/curated_fixture`, so absence-of-corpus is not its cause; verified by running with no-corpus env.

## 5. What I could not find

No root cause in product code for the snapshot diff; the golden was committed stale at 3ab5d250a (its own commit).
A tool printing the snapshot diff at the commit that introduced it would have stopped the bisect before it started.

## 6. Where I waited

Focused corpus-present test group: 181.56 s (paper_truth + page_parts + 3 selected import-site tests). Fast 7-file
group 15.38 s (no corpus) and 13.54 s (fast subset). Rederive 36 s, static checks under 10 s each.

## 7. What I would delete, and what I would keep

Delete the duplicate-stem workaround temptation (raising the ratchet row); keep the old flow adapter's single
coordinate-conversion owner under its new distinct name. Keep the deliberate `--snapshot-update` proof in history.

## 8. What I would tell the next lane, in three lines

Run the seven red files with `TDT_CORPUS_DIR` pointed at a missing directory to see both fresh-clone guard
behavior and deterministic reds; the snapshot golden is tracked-fixture based, not corpus based. Normalize the
root-owned generated CSS and ratchets via their writers, never by hand. The remaining two flakes are load-only:
plugin_parse_offload event-loop stall and land_precheck clean-tree 300 s timeout.

## 9. Honest numbers

- Original reproduction: 8 failed, 52 passed in 89.20 s (evidenced, worktree with corpus).
- Fast red-file set after fix: 56 passed 13.54 s; no-corpus 56 passed 4 skipped 15.38 s (evidenced).
- Focused owning/import-site group: 29 passed 181.56 s (evidenced).
- Snapshot golden: failed identically at 3ab5d250a and 0d2fa215b; `--snapshot-update` 1 passed 0.27 s (evidenced).
- Checks: check_sizes 13 changed 0 over; check_comments 0 unmarked; static_delta PASS 0/0/0 (evidenced).
- Residual load-only flakes not fixed: plugin_parse_offload 768 ms stall (run2 only; isolated 8.69 s green) and
  land_precheck clean-tree 300 s timeout (run1 only; run2 214.9 s green) — inherited from steward r3, not deterministic.

## 10. Tools I did not use, and why (an enum, not a feeling)

- make find — not_used (brief named every file/symbol; used rg/git directly)
- make explain — not_used (read gates and owner files directly)
- make cost — not_needed (bounded test runs measured directly)
- make verdict — not_run (no merge/push; lander reruns fresh-clone land-suite)
- make lanes — not_used (single lane worktree; no shared file claims)
- make verify-fast / make verify-full — not_run (wide gates belong to the lander; focused owning tests run)

## Ambition and reframe

- **Altitude:** the goal beyond the goal is a fresh-clone `land-suite` receipt that actually predicts CI, not a
  green-looking file: every deterministic red is fixed at its owner (product, fixture, generated CSS, ratchet,
  deliberate golden), with two pre-existing base reds corrected rather than attributed away.
- **Depth:** reproduced every red on the current tree, separated tracked-fixture snapshot drift from private-corpus
  absence, proved the golden was stale at its birth commit instead of accepting a misleading bisect attribution,
  and verified the fresh-clone guard path with `TDT_CORPUS_DIR` absent.
- **Range:** used the repository's own writers for generated outputs and derived pins (export_tokens, snapshot-update,
  rederive, context map) instead of hand edits; preserved the rating ratchets by renaming the duplicate stem.
- **Reframe term:** this was a **fresh-clone determinism and owner-truth repair** lane (fixture vs corpus boundary,
  generated-output drift, and stale ratchet/allowlist/oracle rows), not a test-skipping or budget-raising exercise.
