---
id: TASK-DK0463
title: "Refuse publisher furniture that reads as a truncated cut"
owner: "Dhruv Khatod"
branch: ""
base: "0a84f9da1978cf56d35cce4b0619ab20b1a916f0"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0450", "TASK-DK0453"]        # e.g. ["TASK-041"]
created: "2026-11-23"
updated: "2026-11-23"
---

## Goal

No body the paper prints carries the publisher's own furniture, and every removal is a
recorded `BodyEdit`: a speaker-bio panel, an app promo before a headline, a `by <name>Close`
byline widget, and a rundown printed one paragraph per line are refused, and a body that is
mostly non-language characters is refused whole with a structured reason. A real sentence is
never removed.

## Non-goals

- No new `BodyEditKind` (contracts are Ledger7's).
- No per-site, per-source or per-domain rule.
- No change to `breaks.py`, `form.py`, `contracts/*`, `flow/*`, `editor/*`, `critic/*`,
  the frontend, or any baseline expectation outside my own test files.
- No rewriting of the source's sentences; only whole-block removal with a record.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Furniture is recognisable by shape and by the source
  repeating it across its own items, never by a site name. A block is furniture when its
  shape is one of four classes (bio panel, app promo, `Close` byline widget, rundown run) or
  when the same non-prose block stands on 3 or more items of one source. "Mostly non-language"
  means the share of letters and spaces in a body is below a stated floor.
- **Questions asked:** Q1 to OakNova: no new `BodyEditKind` is expected (existing `chrome`,
  `promo`, `links`, `source_chrome` fit); Q2: the 81,735-word binary body is refused once at
  the body level with a structured reason instead of per block. Waiting on the swarm; the
  reversible reading is taken meanwhile.
- **Beyond the ask:** Make the *why* of a whole-body refusal a structured reason a reader
  panel can print, and prove the eye test improves rather than only the unit tests.
- **Raw material:** the open corpus (`harness-local/corpus/real/`, `refetched/`), the
  `r11-breaks` finding and its private cuts file, `facts/{body,body_chrome,clean}.py`,
  ADR-0088 amendment 10 §8 ("truthful furniture").
- **Method and tools:** Mine candidates by block shape and cross-item repetition (ids and
  counts only), hand-label at least 40 as furniture or prose, write generic rules with red
  and PRESERVE tests, then rerun the Breaks eye test on the same two seeds.
- **Independent proof:** Hand-labelled gold with precision 1.0, the preserve cases, the
  Breaks cut eye test before and after, and the never-rules of `breaks.py` still holding.
- **Rewritten ask:** Refuse the four furniture classes and a non-language body with generic
  rules that record every removal, prove precision 1.0 on a hand-labelled gold, and show the
  cuts read as chosen more often than before.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** the facts of every printed item, and through them the preview
  cut a reader meets (`facts/body.py` block list, `body_edits`).
- **Plausible failure:** a rule removes the writer's own short line — a poem, a Q&A turn, a
  sign-off, a byline of a writer whose surname is Close.
- **Falsifier:** the hand-labelled gold (73 candidates) must show precision 1.0, the preserve
  tests must pass unchanged at HEAD, and the paired eye test must show fewer cuts that read
  as truncation.

## Plan
1. Mine the open corpus for the four classes and a mostly-non-language body; hand-label the
   gold.
2. Write one generic rule per class in `facts/body_chrome.py`, `facts/clean.py` and
   `facts/body.py`, each recording an existing `BodyEditKind`; join a rundown into a list
   instead of removing its words.
3. Prove it: red cases and preserve cases, precision 1.0 on the gold, and the Breaks eye
   test before and after on two seeds.

## Progress
- 2026-11-23: mined 322 unique items (200 articles). The old rules caught 0 of the best
  cuts' neighbours. Built the five rules; OakNova ruled the rundown becomes one list block,
  approved widening `_byline` for the dateline comma and adding the author box with a
  mid-article preserve guard, and approved the `not_text` reason as a function.
- 2026-11-23: 47 edits added, 0 dropped; gold precision 1.0, recall 92%; paired eye test
  (20 cuts) 4 truncated-reading before, 1 after. One corpus test now fails on the PDF item
  because the refusal empties the body — Q4 asks for two lines in `facts/build.py`.

## Recall
- 2026-11-23: ran `harness recall --domain composition --for TASK-DK0450` before building;
  it recorded the line in TASK-DK0450 and pointed at the r11 lane rules.

## Artifacts
- `backend/app/curated/facts/body_chrome.py` (20+ chars: five rules and `not_text`)
- `backend/app/curated/facts/clean.py` (`install_line`)
- `backend/app/curated/facts/body.py` (`_removal`, `_without_panels`, `_list_item`)
- `backend/tests/test_curated_clean_panels.py` (33 tests)
- `harness-local/agent-workflow/evidence/r11-clean2/` (`mining.md`, `handoff.md`, the miners
  and the private cut text)
- `docs/adr/0088-amendment-10-the-edited-paper.md` §8

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Every named furniture class is refused, with a recorded edit, and its words no longer print. | `memguard.sh 3000 560 pytest tests/test_curated_clean_panels.py -q -n 2` | 33 passed | One item per shape; the corpus is a sample, not a proof |
| Each new rule was red before it existed. | `uv run python evidence/r11-clean2/redcheck.py` from `backend/` (the six predicates neutered = HEAD rules) | 8 failed, 22 passed | The dateline case: `_byline`'s comma is not neutered there — measured separately (0 of 11 caught before, 11 of 11 after) |
| A genuine sentence is never removed: 22 preserve cases. | the same test file (poem, Q&A, recipe, one-line paragraph, `Close` prose, mid-article name+bio, `Download the report`, a 51-word app paragraph, a short symbol line, a CJK body) | all pass | A preserve case is a synthetic sentence; the gold is the corpus evidence |
| The rules remove furniture and no prose on the corpus. | `uv run python evidence/r11-clean2/measure.py` (both rule sets built in one process) | 47 edits added, 0 dropped; precision 1.0 on 73 hand-labelled candidates | The gold is one labeller |
| The cut reads as chosen more often than before. | `cuts2.py 20261123 15` and `cuts2.py 7 15`, paired on the same items | 4 of 20 cuts read as truncation before, 1 after | 20 cuts under two seeds; the judgement is mine |
| The rundown loses no word. | `measure.py` and `test_a_rundown_becomes_one_list_and_loses_no_word` | 81 rows on 20 items become lists; 0 edits | Whether the flow prints the list as a list |
| The never-rules of the break facts still hold. | `pytest tests/test_curated_breaks.py -q -n 2` | 29 passed (in the 141-test run) | The sealed corpus is unopened |
| The old body rules still pass. | `pytest tests/test_curated_clean_{furniture,beacon,names}.py tests/test_facts_lead_frame.py tests/test_facts_subeditor.py -q -n 2` | all passed (in the 141-test run) | Baselines in other lanes' files were not run |
| Static checks pass on the touched files. | `ruff check`, `ruff format --check`, `pyrefly check`, `lint-imports` | clean; 0 errors; 13 kept | Whole-tree gate not run (`make verify-*` forbidden by the brief) |
| File sizes stay under the ceilings. | `python scripts/check_sizes.py` | body.py 666, body_chrome.py 653, clean.py 249, the test 455; 1 problem is `flow/compose_page.py` 706 > 700, another lane's dirty file (700 at HEAD) | Not mine to fix |
| The refusal of a not-text body leaves the item's other facts honest. | `pytest tests/test_curated_facts_corpus.py` | passed after OakNova's 4-line fix in `facts/build.py` (not_text keeps `length_issue="implausible"`; a bytes brief is dropped) | Only the one PDF item in the corpus exercises it |
| The two pinned-plan re-pins have one traced cause. | CleanTrace (`evidence/cleantrace/README`): HEAD passes, HEAD + this lane fails; `person_panel` removes Verge author bios from 13 items, which shortens them | `test_curated_variety.py` and `test_curated_covers.py` re-pinned with the cause in a comment; the full-story day goes from 19 to 16 picture pages. **Owner, 23 Nov: agreed, the bios were padding** | Composition is not fully deterministic across runs in one process (46p vs 47p): filed as the Determinism lane |
| The whole tree passes with this lane and DK0465 phase 1. | `make verify-fast` in /tmp/oak-gate3 at 997361cc plus both lanes' files | backend 3169 passed, 0 failed; ruff, pyrefly 0, import-linter 13 kept, sizes 0 problems. svelte-check fails only in a linked worktree (`$types`); no frontend file changed | Slow suite and e2e not run (no frontend or DB change) |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- None.

## Terminal Status
- **Current state:** done; gated with DK0465 phase 1 and committed together (build.py holds both).
- **Next action:** owner visual review in the r11-w3 contact sheets.
- **PR:** not opened (the manager opens it).
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```
