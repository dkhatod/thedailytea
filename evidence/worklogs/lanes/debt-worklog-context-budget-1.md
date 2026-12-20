# debt-worklog-context-budget-1 — work log

**Wall clock:** 2026-12-20T12:00:09-05:00 → open   **Commands:** ~20   **Guarded seconds:** focused pytest 8.00 s + 1.16 s; checks < 10 s
**Tip at start:** c95b48ba5   **Tip at end:** receipt commit follows this log   **Files touched:** 4 docs, baseline, context-budget evidence, context-map derived, lander-r4 worklog, this log

## LOG

```jsonl
{"t": "2026-12-20T12:00:09-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add /private/tmp/wt-debt1 -b lane/debt-worklog-context-budget-1 c95b48ba5 (from clean /private/tmp/wt-land79)", "exit": 0, "why": "clean base worktree created"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 1, "why": "red-first proof: enforced log land-79-lander-r4.md has 15 LOG rows and no exact why='lane start' opening row (## LOG and ## 10 blocks existed; brief premise corrected)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_budget.py --check", "exit": 1, "why": "red-first proof: L3 16->17 and T1 73820->79332; always_read 13416 <=13431, T2 44899 <=44961, T3 47340 <=47342 accepted"}
{"t": null, "stamp": "none", "cmd": "make lane-start LANE=debt-worklog-context-budget-1", "exit": 0, "why": "opened own worklog after recon (honest late start note in prose)"}
{"t": null, "stamp": "none", "cmd": "edit land-79-lander-r4 opening row to why='lane start' preserving parenthetical as note", "exit": 0, "why": "exact block rule repaired without rewriting historical narrative"}
{"t": null, "stamp": "none", "cmd": "trim composition-engine.md, composition-engine-operating.md, composition-engine-decisions.md; add WORKLOG TL;DR", "exit": 0, "why": "return T1 inside 73820 B floor, L3 inside 16, and fix harness_docs read-cut finding with facts preserved/pointed to owners"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_budget.py --check", "exit": 0, "why": "green at recorded floor: L3 15, T1 73397, always_read 13416, T2 44899, T3 47340"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_budget.py --write-baseline", "exit": 0, "why": "lowered all five floors via writer only: L3 15, T1 73397, T2 44899, T3 47340, always_read 13416"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_budget.py --write && --check && --check-evidence", "exit": 0, "why": "refreshed evidence/context-budget.json; check and evidence both green"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/harness_docs.py", "exit": 0, "why": "was exit 1 on docs/harness/WORKLOG.md read cut; TL;DR added before first section"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_doc_freshness.py; check_doc_headings.py; check_doc_citations.py; check_comments.py --changed c95b48ba5", "exit": 0, "why": "doc sweeps green; 0 unmarked comments added; no heading removed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_context_budget.py harness/devx/tests scripts/tests/test_check_read_cut.py -q", "exit": 0, "why": "94 passed (80 + 14) in 9.16 s; no assertions weakened"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_read_cut.py --check", "exit": 1, "why": "pre-existing red remains 41 findings (was 43): our two new offenders WORKLOG and composition-engine-decisions are cleared; grown/stale pre-existing rows untouched"}
```

## 1. Where I started, and why there

Started at c95b48ba5 in a clean coworktree from /private/tmp/wt-land79. The brief named two pre-existing debt reds. The first premise was slightly false: `land-79-lander-r4.md` already carried a `## LOG` block with 15 rows and a `## 10` block; the actual `log-lint` red was its first row using `why: "lane start (…)"` instead of the exact `why: "lane start"` required for the opening row. I fixed the data truthfully (moved the parenthetical into a `note` field) rather than adding a fabricated second start.

The second red was exactly as briefed in shape: `context_budget --check` exited 1 on grown L3 16→17 and T1 73,820→79,332 bytes. The growth came from recent composition-engine doc updates after commit 902a1c464 (T1 was 73,822 then, 73,820 after 47753d080): composition-engine.md +3,636 B, decisions +916 B, operating +973 B.

## 2. The recon that paid, and the recon that did not

- Paid: `git diff 902a1c464..HEAD` on the three composition docs showed the growth was real new #129 contract facts, not accidental duplication; cutting prose that repeated ADR-0101 amendment 01 and script-owned detail returned T1 under floor.
- Paid: checking `scripts/check_read_cut.py --json` and `harness_docs.py` showed `docs/harness/WORKLOG.md` was both a new read-cut offender and the sole `harness_docs` red gate; adding its standard TL;DR fixed that gate and lowered L3 too.
- Paid: trimming `composition-engine-decisions.md` 8,554→8,049 B dropped it out of the L3 offender set; with WORKLOG, L3 fell 17→15.
- Bought nothing: trying to repair the pre-existing 41 `check_read_cut` findings (grown/stale ADR rows and decision-guide/ADR-0101-am01 new rows) is outside this debt lane and would touch gated ADRs; left reported honestly.

## 3. Decisions, and what decided them

- Repair the exact red in `land-79-lander-r4.md` (change `why` to `lane start`, keep explanation in `note`), not rewrite the log or add a false observed row; the rule requires the opening row's marker.
- Trim truthfully inside T1 minimal files: condensed `page_png --fetch-pictures` and `compose_bench` implementation detail with pointers to their code/docstrings; condensed `composition-engine.md` §10/§11 repeated ADR-0101 amendment 01 clauses. What the trim removed, recorded rather than claimed away: cause names `over_source`, `over_sources`, `over_page`, `grouped` from `composition-engine.md` §11; the `budget` ceiling cause and missing-Pillow `invalid-image` detail from `composition-engine-operating.md`. Pass 2 (review corrections) restored the true refusal ordering (non-ASCII host labels and malformed numeric labels return `invalid-url` before IDNA/DNS; redirects revalidated), corrected the bounds owner pointer to `scripts/edition_reel/picture_fetch.py`, aligned `composition-engine.md` §11 with ADR-0101 am01 (`not retained for decoding older editions or reasons`), and corrected this record and numbers.
- Added the missing `**TL;DR:**` to `docs/harness/WORKLOG.md`, fixing the promoted-page read cut and lowering L3.
- Ran `--write-baseline` to lower all five recorded floors to today's actuals; never raised a floor, ceiling or baseline and never weakened a gate. Refreshed `evidence/context-budget.json` with `--write` so `--check-evidence` is green.
- No edits to `scripts/context_budget.py`, `context_budget_floor.py`, `check_read_cut.py`, `harness_docs.py` or any gate.

## 4. Dead ends, with their price

- First assumption from brief: missing blocks. Running `worklog_log.py` showed the block existed with 15 rows; the red was only the opening-row predicate. Cost ~3 min, corrected at source in the report.
- A batched `pi.edit` failed on one old-text mismatch after no changes were applied; retried smaller exact edits, cost ~2 min.

## 5. What I could not find

No missing owner for the remaining read-cut red: 41 pre-existing findings belong to ADRs/decision-guide/other pages outside this lane; touching them would need gated ADR copy review and is larger than the named debt. The brief's "missing required ## LOG/## 10 blocks" premise does not match the tree; the tree rule is the exact opening lane-start row.

## 6. Where I waited

None beyond short command runs (< 10 s each).

## 7. What I would delete, and what I would keep

Delete nothing old in this lane (owner: no old worktrees/storage cleanup). Keep the never-raise floor writers exactly as they are: they forced honest lowering to today's numbers.

## 8. What I would tell the next lane, in three lines

Run `make log-lint` and read the exact defect before trusting a brief's red description. Trim minimal routed docs only against real facts and point repeated contract prose at its ADR owner. Lower floors with `--write-baseline`, then refresh `--write`; expect watchers for untracked in-progress logs.

## 9. Honest numbers

- T1 minimal bytes: 79,332 → 73,395 (−5,937 B); decisions file 8,554 → 8,049 B (−505 B); operating 27,669 → 22,805 B (−4,864 B); composition-engine 32,926 → 32,358 B (−568 B); WORKLOG +187 B TL;DR. Evidenced by `stat` and `context_budget --check`.
- L3 without-TL;DR pages: 17 → 15; always-read unchanged 13,416 B ≤ floor. Evidenced by `context_budget --write`.
- Focused tests: 94 passed in 9.16 s (80 context/worklog + 14 read-cut). Evidenced by pytest output.
- Doc sweeps: freshness/headings/citations/comments exit 0; harness_docs 1→0; read-cut findings 43→41 (pre-existing remainder). Evidenced by commands above.
- Review-correction proof (pass 2): the three blocker commands in `harness-local/agent-workflow/reviews/debt-worklog-context-budget-1.json` exited 1 at b7b90d79e and exit 0 at the final tip; `make log-lint` 0 red, `context_budget --check` and `--check-evidence` exit 0, 94 focused tests passed, `verify-static-changed BASE=c95b48ba5` green, `check_comments --changed c95b48ba5` 0 added, doc sweeps green, read-cut 41 unchanged. Evidenced by commands in the final report.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make lanes` — not_used (single worktree; no competing lane)
- `make verdict` — not_run (no merge/push; lane-finish owns checks)
- `make explain` — not_used (read owner files and gates directly)
- `make cost` — not_used (bounded local checks measured directly)
- `make verify-fast` — not_used (targeted tests plus verify-static-changed own this doc/data change)

## Reframe + Ambition

**Reframe:** the task was two "missing-block/grown-budget" reds, but the first is a **log-schema witness mismatch** (a historical block that exists but lacks the exact opening-row marker) and the second is **context-budget floor drift** from real new composition contract prose, not accidental bloat. **Ambition:** Altitude — restore truthful gates without erasing the facts they guard; Depth — cut duplicated ADR/script-owned prose to owners, record honestly what the trim removed (`over_source`, `over_sources`, `over_page`, `grouped` cause names and the `budget` and missing-Pillow `invalid-image` details), correct the bounds pointer to `scripts/edition_reel/picture_fetch.py`, align §11 with ADR-0101 am01, restore the true pre-DNS refusal ordering, and fix the extra promoted-page read-cut gate found by the evidence; Range skipped (narrow doc/data repair with one right answer). Outside judge: the gates themselves (`log-lint`, `context_budget --check`, `harness_docs`, doc sweeps, 94 focused tests). Rewritten brief: repair the exact log-lint witness rule truthfully, trim the T1/L3 context read-set to return inside the recorded floor, lower floors only via the writer, prove by before/after exits, and report remaining pre-existing read-cut debt without touching gated ADRs.

**TDD / mechanical proof:** no production code changed, so red-first was shown with the real failing gates on the same input: `make log-lint` exit 1 (make 2) naming `land-79-lander-r4.md` no lane-start row; `context-budget --check` exit 1 naming L3 16→17 and T1 73,820→79,332. After the data/doc edits the same commands exit 0 (`log-lint` after this log's blocks; `context-budget --check` green at floor; `harness_docs` 1→0). The three review-blocker witness assertions also exited 1 at b7b90d79e before correction and exit 0 after. No comments added; no code comments edited.

**Performance / space:** no product perf change. Context bytes moved T1 −5,937 B and L3 −2 pages; doc sweeps under 10 s. **Cleanup:** removed own `/tmp/cb-debt1.json` and `/tmp/cur.json`; no old worktrees/storage deleted; no scratch left in repo. **Friction:** `make log-lint` enforces every present file under `evidence/worklogs/lanes/`, including a lane's in-progress untracked worklog created by `make lane-start`, so opening a lane makes the shared-tree gate red until the lane finishes (cost: extra red diagnosis and a blocked gate while any lane is active; smallest fix: report untracked worklogs separately or exempt an in-progress single opening-row log until tracked). **Limits:** pre-existing `check_read_cut --check` still exits 1 with 41 findings (grown/stale ADR/page rows and new decision-guide/ADR-0101-am01 offenders); not fixed because they include gated ADR copy and outside-scope docs. Blockers closed: 3/3 review blockers (pre-DNS refusal ordering and `picture_fetch.py` owner pointer; §11 clause aligned with ADR-0101 am01; truthful trim record and numbers). Gated docs copy edits (no design change) for human review: corrected refusal ordering and bounds pointer plus condensed clauses in `docs/composition-engine-operating.md` (`page_png.py`, `compose_bench.py`, speed levers, set-11 readings, "What green means here"), `docs/composition-engine.md` (§10 band promotion sentence, §11 More contract/title cap clarified against ADR-0101 am01), `docs/composition-engine-decisions.md` (ADR-0101 paragraph, item 5 continuation sentence, picture-refusal pointer), and `docs/harness/WORKLOG.md` (new TL;DR only). No merge, no push.
