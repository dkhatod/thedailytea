---
id: TASK-DK0450
title: "Clean source furniture from facts"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0447", "TASK-DK0448"]        # e.g. ["TASK-041"]
created: "2026-11-21"
updated: "2026-11-22"
---

## Goal

No logo alt text, navigation crumbs, footnote back-references, doubled authors, decks that repeat the lede, or inline code split into paragraphs reach a printed plan on any corpus day, and every source prints a publisher name instead of a feed slug; each removal is a recorded `BodyEdit`.

## Non-goals

No rewriting of source sentences. No change to picture refusal (ADR amendments 07–08).

## Definition

- **Assumptions and readings:** The r10 review found these strings on live p05, p07, p11. The scout found `dedeck()` only runs when the first block is a paragraph, and `_source_name()` falls back to the source id.
- **Questions asked:** None needed — removal of source chrome is an accepted rule (ADR amendment 07); this widens its evidence.
- **Beyond the ask:** Build a corpus chrome-string list from all stored versions, not only the strings we happened to see, and keep each rule falsifiable with a preserve case.
- **Raw material:** Stored item versions for every corpus source; `facts/body.py`, `facts/build.py:140–151`, `plugins/blocks.py:213–255`; the judge's chrome check.
- **Method and tools:** For each pattern: a failing producer test from a real stored body, the smallest rule, and a preserve test where the same words are editorial.
- **Independent proof:** The judge's chrome and duplicate-deck checks pass on all corpus days; an independent reviewer samples 20 cleaned bodies for lost editorial text.
- **Rewritten ask:** Remove source furniture from bodies and names with recorded edits, proven on real stored versions, without losing editorial text.

Spec: `docs/adr/0088-amendment-10-the-edited-paper.md`. Plan and order: `harness-local/agent-workflow/r11-edited-paper-plan.md`.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** The facts consumer and every printed piece.
- **Plausible failure:** A rule removes real editorial text that resembles chrome.
- **Falsifier:** Each rule has a preserve test; the reviewer sample finds no lost sentence.

## Plan

1. Mine the corpus for chrome candidates and classify them.
2. Fix deck/lede, backrefs, inline code, doubled author, logo alt and crumbs with tests.
3. Source display names from the source's title or feed title.
4. Narrow the beacon rule so `/tr` inside a YouTube video id no longer refuses the still (found by the Stills lane, `evidence/r11-stills/trace.md`). Add a regression for a video id that starts with `tr`, and a preserve test for a real tracking path.

## Progress

- 2026-11-22: Corpus mined (773 rows), red/preserve tests written, rules ported after DK0448. Round-2 rulings applied: narrow logo evidence, segment beacon paths, channel trim, source_name_kind. Facts+clean subset green; private before/after and 20-body sample complete.
- 2026-11-23 (run 3): found and fixed the last strict deck XFAIL (a lead image hid the repeated paragraph from `dedeck_with_edits`); traced all six baseline shifts to item-level causes in a HEAD vs HEAD+Clean-files pair of worktrees and rebaselined only those expectations. Judge corpus, isolated baselines, lane tests and static checks are recorded in Claims.

## Recall
### 2026-11-23T03:50:13+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

- `docs/adr/0088-amendment-10-the-edited-paper.md`
- `harness-local/agent-workflow/r11-edited-paper-plan.md`
- `backend/app/curated/facts/{body,body_chrome,body_summary,build}.py`
- `backend/app/curated/contracts/facts.py`
- `backend/tests/test_curated_clean_{furniture,beacon,names}.py`
- `harness-local/agent-workflow/evidence/r11-clean/{mining,diff,handoff,deck-miss}.md`
- `backend/tests/{test_curated_crown,test_curated_covers,test_curated_furniture,test_curated_variety}.py` (expectation lines only, with causes in `diff.md`)
- `harness-local/corpus/clean-review/` (private snapshots and samples)

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| Facts and clean tests pass | `uv run pytest -q backend/tests/test_curated_clean_*.py backend/tests/test_curated_facts*.py backend/tests/test_facts_*.py backend/tests/test_curated_contracts_facts.py backend/tests/test_edition_source_name.py` | 303 passed, 4 skipped | Other curated suites while Ledger is mid-edit |
| Static checks pass for owned files | `uv run ruff check`, `uv run pyrefly check` (targeted), `uv run lint-imports` | all pass | Whole-tree gate not run |
| Every changed plan traces to an edit | private `diff_labels.py before clean-only` | 30 changed plans, 30 with a new BodyEdit | Does not cover concurrent Ledger changes |
| No owner slug printed in facts | private `names_probe.py` | 773 rows: 522 domain, 251 stated, 0 owner slugs | 9 printed credit lines still use plan-label slugs in flow/desks.py (out of scope) |
| No new editorial loss in 20 bodies | private `sample20.py` at HEAD and after | 1 flagged token at both, 0 new | Sample, not all bodies |
| The judge's last strict deck fault is gone | `memguard.sh 3000 600 uv run pytest -q -p no:randomly -rxX backend/tests/test_curated_editors_read_corpus.py` | `text.chrome/deck_repeats_body` reported `[XPASS(strict)]`; 4 other strict XPASSes belong to other lanes, 4 xfails remain | Other decks not named by the judge; four xfails are not mine |
| The picture-before-deck rule is red before green | `uv run pytest -q -p no:randomly backend/tests/test_facts_subeditor.py` before and after the fix, plus `memguard.sh 3000 600 ...` after | before: 2 failed / 1 passed; after: 28 passed (builder-level case included) | Only the pictured-lead and existing text-block shapes were exercised |
| Each baseline shift has one recorded cause and passes in isolation | HEAD and HEAD+Clean-files worktrees, same private corpus; `memguard.sh 3000 900 uv run pytest -q -p no:randomly <the 4 baseline files>` after rebaselining | HEAD 5/5 passed before; clean-only all failed before; after rebaselining: crown 1/1, cover fold 1/1, rundown 1/1, variety 11/11 passed | The dirty shared tree still fails 4 of those tests because of Ledger's layout and number edits |
| Lane-owned tests pass in the shared tree | `memguard.sh 3000 600 uv run pytest -q -n 4 -p no:randomly backend/tests/test_curated_clean_{furniture,beacon,names}.py backend/tests/test_facts_subeditor.py backend/tests/test_curated_facts.py backend/tests/test_curated_editors_read.py` | 167 passed | Other curated suites were not finished in this run |
| Static checks pass on touched files | `uv run ruff check <13 files>` and `uv run pyrefly check <13 files>` under memguard | `All checks passed!`; `0 errors (11 suppressed, 2 warnings)` | Whole-tree gates not run (`make verify-*` forbidden by brief) |
| Full curated subset is unfinished here | `memguard.sh 3000 900 uv run pytest -q -n 4 -p no:randomly backend/tests -k "curated or facts or contract or critic" -m "not slow"` | killed by memguard at 900 s, peak 1712 MB; 93% of tests had run, only bare `F` marks with no summary | Cannot attribute those partial failures; no limit was raised. Dirty-tree baseline run: 4 failures, all with layout/number causes outside my files (cast pages 7/9/11, five cover hashes, variety 0.405) |
| Whole-tree fast gate is green on the exact commit (manager) | Detached worktree `/tmp/oak-gate` at ef9690c7 plus exactly the 18 committed paths (cmp-checked against the index); `make verify-fast` with TEST_DATABASE_URL | ruff pass; pyrefly 0 errors; 13 import contracts kept; sizes 0 problems; **3060 passed, 9 skipped, 11 xfailed**. The svelte-check step there fails only on the worktree's missing `$types`; main-tree `npm run check` reports 0 errors, 0 warnings | — |
| Slow suite on Clean's paths (manager) | the same worktree, `pytest -m slow -n 3 --dist loadfile -p no:randomly` | 576 passed, 8 xfailed, 1 failed: `test_generate_now_db` still expects legacy display units, the same failure as at HEAD; filed as a follow-up | That test's own fix |
| The judge's chrome faults are now guarded (manager) | `test_curated_editors_read_corpus.py` with the `marks=` removed for logo_alt, backref and deck_repeats_body | 3 passed, 8 xfailed | The judge's slug recall was 0 at this commit; that fix lands next |
| The rundown source-line test is moved, not weakened (manager) | moved for the size budget into `test_curated_rundown_source_line.py`; `git diff` on `test_curated_furniture.py` shows only deletions | 1 passed | It checks the group id only when the printed name equals the plan label; Ledger makes it unconditional after its source-id fix |
| The crown test no longer guards a real-day crown | read the live phone day | no cast of equals remains on that day | A real-day crown regression would pass unseen |

## Blockers
- none

## Terminal Status
READY_FOR_REVIEW (manager gate, 22 Nov 2026). The source's own furniture (logos, back-links,
repeated decks) is refused with a recorded BodyEdit, and the source line prints the stated
name or the literal domain, never the owner's label (ADR-0088 a10 §8). Owner review: the
r11-w3 contact sheets. Follow-ups: `test_generate_now_db`; feed and channel titles stored at
fetch plus the account-wide alias (settings-v5 source panel); 9 credit lines in
flow/desks.py still print plan labels (Ledger and DK0454).

## Verification

``` bash
make verify-fast
```
